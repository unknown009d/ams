# Production Setup Guide (Django + Docker + Nginx + MySQL)

This document explains how to run the project in **production mode** using Docker.

---

## Prerequisites

- Docker installed
- Docker Compose installed
- `.env` file configured properly

---

## Environment Configuration

Create or update your `.env` file:

```env
UID=1000
GID=1000

DJANGO_PROJECT_NAME=config
DJANGO_SUPERUSER_USERNAME=admin
DJANGO_SUPERUSER_EMAIL=admin@example.com
DJANGO_SUPERUSER_PASSWORD=StrongPasswordHere
DJANGO_SUPERUSER_FULL_NAME=Admin

MYSQL_DATABASE=app_db
MYSQL_USER=app
MYSQL_PASSWORD=StrongDBPassword
MYSQL_ROOT_PASSWORD=StrongRootPassword
MYSQL_HOST=db
MYSQL_PORT=3306

DEBUG=0
SECRET_KEY=your-very-long-random-secret-key
ALLOWED_HOSTS=127.0.0.1,localhost,your-server-ip,your-domain.com # Change with your IP and Domain
CSRF_TRUSTED_ORIGINS=https://*.trycloudflare.com # remove if not needed

EMAIL_HOST_USER=noreply.company@example.com
EMAIL_HOST_PASSWORD="secret code here"
```

>NOTE: Make sure to remove the UID and GID for deafult root (only in production)

---

## Build & Start Production
Create static_build folder:

```bash
mkdir static_build
```

Run from project root:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d
```

---

## Required Django Commands

### 1. Apply Migrations

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec django python manage.py migrate
```

---

### 2. Collect Static Files

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec django python manage.py collectstatic --noinput
```

---

### 3. Create Superuser (Optional)

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec django python manage.py createsuperuser
```

---

### 4. Check Deployment Issues (Recommended)

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec django python manage.py check --deploy
```

---

## When to Run Commands

| Scenario                | Command                 |
| ----------------------- | ----------------------- |
| First deployment        | migrate + collectstatic |
| Model changes           | migrate                 |
| Static changes (CSS/JS) | collectstatic           |
| Admin access needed     | createsuperuser         |

---

## Logs

View logs:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml logs -f
```

---

## Stop Application

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml down
```

---

## Important Notes

### ❌ Do NOT use in production:

```bash
python manage.py runserver
npm run dev
```

---

### ✅ Production Stack

* **Nginx** → serves static + reverse proxy
* **Gunicorn** → runs Django app
* **MySQL** → database
* **Node** → builds Tailwind CSS (one-time)

---

## Security Checklist

* `DEBUG=0` ✅
* Strong `SECRET_KEY` ✅
* Strong DB passwords ✅
* Proper `ALLOWED_HOSTS` ✅

---

## Final Summary

To run production:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d --scale django=4
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec django python manage.py migrate
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec django python manage.py collectstatic --noinput
```
>Replace docker with podman (if in oracle system)

You can also attach this to ~/.bashrc
```bash
deploy() {
    ENGINE=podman SCALE="${1:-4}" /root/podman/projects/ams/deploy.sh
}

deploy_bundle() {
    ENGINE=podman SCALE="${2:-4}" BUNDLE="$1" /root/podman/projects/ams/deploy.sh
}
```
