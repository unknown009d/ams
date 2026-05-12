#!/bin/sh
set -e

PROJECT_NAME=${DJANGO_PROJECT_NAME:-config}
SETTINGS_FILE="/app/$PROJECT_NAME/settings.py"
MYSQL_PORT=${MYSQL_PORT:-3306}
DEBUG=${DEBUG:-1}

# Create project if missing
if [ ! -f "/app/manage.py" ]; then
    echo "Creating Django project..."
    django-admin startproject "$PROJECT_NAME" /app
fi

# Ensure base env-driven settings exist
if ! grep -q "^import os$" "$SETTINGS_FILE"; then
    sed -i '/^from pathlib import Path/a import os' "$SETTINGS_FILE"
fi

sed -i "s/^SECRET_KEY = .*/SECRET_KEY = os.getenv('SECRET_KEY', 'django-insecure-dev-key')/" "$SETTINGS_FILE"
sed -i "s/^DEBUG = .*/DEBUG = os.getenv('DEBUG', '1') == '1'/" "$SETTINGS_FILE"
sed -i "s/^ALLOWED_HOSTS = .*/ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', '*').split(',')/" "$SETTINGS_FILE"

# Switch to MySQL only if full DB config is present
if [ -n "$MYSQL_PASSWORD" ] && [ -n "$MYSQL_DATABASE" ] && [ -n "$MYSQL_USER" ] && [ -n "$MYSQL_HOST" ]; then
    echo "MySQL env detected. Updating Django settings for MySQL..."

    DJANGO_PROJECT_NAME="$PROJECT_NAME" python - <<'PY'
from pathlib import Path
import os
import re

project_name = os.environ.get("DJANGO_PROJECT_NAME", "config")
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
echo "Creating superuser (if not exists)..."

# python manage.py shell <<EOF
# from django.contrib.auth import get_user_model
# import os

# User = get_user_model()

# username = os.environ.get("DJANGO_SUPERUSER_USERNAME")
# email = os.environ.get("DJANGO_SUPERUSER_EMAIL")
# password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")

# if username and password:
#     if not User.objects.filter(username=username).exists():
#         print("Creating superuser...")
#         User.objects.create_superuser(username=username, email=email, password=password)
#     else:
#         print("Superuser already exists.")
# else:
#     print("Superuser environment variables not set.")
# EOF
# python manage.py shell <<EOF
# from django.contrib.auth import get_user_model
# import os

# User = get_user_model()

# email = os.environ.get("DJANGO_SUPERUSER_EMAIL")
# password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")
# full_name = os.environ.get("DJANGO_SUPERUSER_FULL_NAME", "Admin")

# if email and password:
#     if not User.objects.filter(email=email).exists():
#         print("Creating superuser...")
#         User.objects.create_superuser(
#             email=email,
#             password=password,
#             full_name=full_name,
#         )
#     else:
#         print("Superuser already exists.")
# else:
#     print("Superuser environment variables not set.")
# EOF

if [ -n "$DJANGO_SUPERUSER_EMAIL" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ] && [ -n "$DJANGO_SUPERUSER_FULL_NAME" ]; then
    python manage.py createsuperuser --no-input || echo "Superuser creation failed"
else
    echo "Please consider creating superuser as it's not being created."
fi

echo "Starting Django..."

if [ "$DEBUG" = "1" ]; then
    python manage.py runserver 0.0.0.0:8000
else
    gunicorn ${PROJECT_NAME}.wsgi:application --bind 0.0.0.0:8000
fi
