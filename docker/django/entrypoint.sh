#!/bin/sh
set -e

PROJECT_NAME=${DJANGO_PROJECT_NAME:-core}

# Create project if missing
if [ ! -f "/app/manage.py" ]; then
    echo "Creating Django project..."
    django-admin startproject $PROJECT_NAME /app

    SETTINGS_FILE="/app/$PROJECT_NAME/settings.py"

    sed -i "s/ALLOWED_HOSTS = .*/ALLOWED_HOSTS = ['*']/" $SETTINGS_FILE

    cat <<EOF >> $SETTINGS_FILE

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': '${MYSQL_DATABASE}',
        'USER': '${MYSQL_USER}',
        'PASSWORD': '${MYSQL_PASSWORD}',
        'HOST': '${MYSQL_HOST}',
        'PORT': '${MYSQL_PORT}',
    }
}

STATIC_URL = '/static/'
STATICFILES_DIRS = ["/app/static_build"]
EOF
fi

echo "Waiting for MySQL..."

# Wait for port
until nc -z $MYSQL_HOST $MYSQL_PORT; do
  sleep 2
done

echo "MySQL reachable. Waiting for full readiness..."

# Retry migrations until DB is actually ready
until python manage.py migrate; do
  echo "DB not ready yet..."
  sleep 3
done

echo "Starting Django..."

if [ "$DEBUG" = "1" ]; then
    python manage.py runserver 0.0.0.0:8000
else
    gunicorn ${PROJECT_NAME}.wsgi:application --bind 0.0.0.0:8000
fi
