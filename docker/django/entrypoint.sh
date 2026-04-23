#!/bin/sh
set -e

PROJECT_NAME=${DJANGO_PROJECT_NAME:-core}
SETTINGS_FILE="/app/$PROJECT_NAME/settings.py"

# Create project if missing
if [ ! -f "/app/manage.py" ]; then
    echo "Creating Django project..."
    django-admin startproject "$PROJECT_NAME" /app
fi

# Ensure base env-driven settings exist
if ! grep -q "import os" "$SETTINGS_FILE"; then
    sed -i '1a import os' "$SETTINGS_FILE"
fi

sed -i "s/^SECRET_KEY = .*/SECRET_KEY = os.getenv('SECRET_KEY', 'django-insecure-dev-key')/" "$SETTINGS_FILE"
sed -i "s/^DEBUG = .*/DEBUG = os.getenv('DEBUG', '1') == '1'/" "$SETTINGS_FILE"
sed -i "s/^ALLOWED_HOSTS = .*/ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', '*').split(',')/" "$SETTINGS_FILE"

# Switch to MySQL only if full DB config is present
if [ -n "$MYSQL_PASSWORD" ] && [ -n "$MYSQL_DATABASE" ] && [ -n "$MYSQL_USER" ] && [ -n "$MYSQL_HOST" ] && [ -n "$MYSQL_PORT" ]; then
    echo "MySQL env detected. Updating Django settings for MySQL..."

    DJANGO_PROJECT_NAME="$PROJECT_NAME" python - <<'PY'
from pathlib import Path
import os
import re

project_name = os.environ.get("DJANGO_PROJECT_NAME", "core")
settings_file = Path(f"/app/{project_name}/settings.py")
text = settings_file.read_text()

mysql_db_block = """DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': os.getenv('MYSQL_DATABASE'),
        'USER': os.getenv('MYSQL_USER'),
        'PASSWORD': os.getenv('MYSQL_PASSWORD'),
        'HOST': os.getenv('MYSQL_HOST'),
        'PORT': os.getenv('MYSQL_PORT', '3306'),
    }
}"""

text = re.sub(
    r"DATABASES\s*=\s*\{.*?\n\}",
    mysql_db_block,
    text,
    flags=re.S
)

settings_file.write_text(text)
PY

    echo "Waiting for MySQL..."
    until nc -z "$MYSQL_HOST" "$MYSQL_PORT"; do
      sleep 2
    done

    echo "MySQL reachable. Waiting for full readiness..."
    until python manage.py migrate; do
      echo "DB not ready yet..."
      sleep 3
    done
else
    echo "MySQL env not fully provided. Using default SQLite..."
    python manage.py migrate
fi

# Create Django superuser if env vars are provided
if [ -n "$DJANGO_SUPERUSER_USERNAME" ] && [ -n "$DJANGO_SUPERUSER_EMAIL" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
    echo "Ensuring Django superuser exists..."

    python manage.py shell <<'PY'
import os
from django.contrib.auth import get_user_model

User = get_user_model()
username = os.environ["DJANGO_SUPERUSER_USERNAME"]
email = os.environ["DJANGO_SUPERUSER_EMAIL"]
password = os.environ["DJANGO_SUPERUSER_PASSWORD"]

user, created = User.objects.get_or_create(
    username=username,
    defaults={
        "email": email,
        "is_staff": True,
        "is_superuser": True,
    },
)

if created:
    user.set_password(password)
    user.save()
    print(f"Superuser '{username}' created.")
else:
    changed = False

    if user.email != email:
        user.email = email
        changed = True

    if not user.is_staff:
        user.is_staff = True
        changed = True

    if not user.is_superuser:
        user.is_superuser = True
        changed = True

    # Optional: keep password synced with env on every startup
    user.set_password(password)
    changed = True

    if changed:
        user.save()
        print(f"Superuser '{username}' updated.")
    else:
        print(f"Superuser '{username}' already exists.")
PY
else
    echo "Superuser env vars not fully provided. Skipping superuser creation."
fi

echo "Starting Django..."

if [ "$DEBUG" = "1" ]; then
    python manage.py runserver 0.0.0.0:8000
else
    gunicorn ${PROJECT_NAME}.wsgi:application --bind 0.0.0.0:8000
fi
