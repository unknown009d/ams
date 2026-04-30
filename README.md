# Attendance Management System

Attendance Management System built with **Django**, **MySQL**, **Tailwind CSS**, and **DaisyUI**, fully containerized with **Docker Compose** for development and deployment.

---

## Tech Stack

### Backend

* Django
* Python
* MySQL

### Frontend / UI

* Tailwind CSS
* DaisyUI
* Node.js
* npm

### DevOps / Deployment

* Docker
* Docker Compose
* Nginx (production setup)

---

## Project Structure

```text
.
├── README.md
├── app/
│   ├── core/
│   ├── manage.py
│   ├── static/
│   └── static_build/
├── docker/
│   ├── django/
│   │   ├── Dockerfile
│   │   ├── entrypoint.sh
│   │   └── requirements.txt
│   ├── nginx/
│   └── node/
│       └── Dockerfile
├── docker-compose.yml
├── docker-compose.prod.yml
├── package.json
├── package-lock.json
├── static/
│   └── input.css
└── static_build/
    └── output.css
```

---

## Services

This project is designed to run using multiple Docker containers.

Typical development services:

* **django** → Django application container
* **node** → Node container for Tailwind / DaisyUI frontend workflow
* **mysql** → MySQL database container

Production may additionally use:

* **nginx** → reverse proxy / static serving

---

## Prerequisites

Make sure the following are installed on the system:

* WSL 2.0 (Only for macos/windows devs)
```powershell
wsl --install Ubuntu
```
* Docker Desktop [Download Link](https://www.docker.com/products/docker-desktop/)
* Enable WSL in Docker > Settings > Resources > WSL Integrations > Enable Ubuntu & Apply.

>NOTE: Please install the WSL and then Docker Desktop for smoother workflow

>NOTE: You do **not** need to install Python, Django, Node.js, MySQL, or npm directly on the host machine if you are using the Docker workflow properly.

---

## Initial Setup

### 1. Clone the repository

```bash
git clone http://192.168.50.100:3000/druba/AMS
cd AMS
```

### 2. Create environment file

Create a `.env` file if your `docker-compose.yml` expects one.
Typical values may include:

```bash
cp .env.example .env
```
> Make sure to change the credentails from the example.

Adjust these values according to your actual compose and Django settings.

### 3. Build and start containers

```bash
docker compose up --build
```

To run in detached mode:

```bash
docker compose up --build -d
```

---

## Common Development Workflow

### Start the project

```bash
docker compose up
```

### Stop the project

```bash
docker compose down
```

### Stop and remove volumes

```bash
docker compose down -v
```

### Rebuild containers

```bash
docker compose up --build
```

---

## Django Commands

All Django management commands should be run **inside the Django container**.

### Open Django interactive shell inside container

```bash
docker compose exec django bash
```

Once inside the container, you can run commands such as:

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
python manage.py collectstatic --noinput
python manage.py shell
```

### Run a Django command directly from host

Instead of entering the shell first, you can also run:

```bash
docker compose exec django python manage.py makemigrations
docker compose exec django python manage.py migrate
docker compose exec django python manage.py createsuperuser
```

### Using django-admin commands

If you want to use `django-admin` or create new apps, first enter the Django container:

```bash
docker compose exec django bash
```

Then run:

```bash
django-admin startapp students
```

Or:

```bash
python manage.py startapp students
```

Recommended: prefer `python manage.py startapp <appname>` inside the project, because it works with the current Django project context.

---

## Frontend / Tailwind / DaisyUI Commands

Frontend-related commands should be run **inside the Node container**.

### Open Node interactive shell inside container

```bash
docker compose exec node bash
```

Once inside the container, you can run npm commands such as:

```bash
npm install
npm run dev
npm run build
npm run watch
```

Use the exact scripts that exist in your `package.json`.

### Run npm command directly from host

```bash
docker compose exec node npm run dev
docker compose exec node npm run build
```

### Typical usage

If a developer wants to work on UI styles:

```bash
docker compose exec node bash
npm run dev
```

This opens the interactive shell in the Node container and lets the developer run any npm command needed.

---

## Database Commands

If you need access to the MySQL container shell:

```bash
docker compose exec mysql bash
```

If MySQL client is available inside the container, then:

```bash
mysql -u root -p
```

Or use your configured database user:

```bash
mysql -u attendance_user -p attendance_db
```

---

## First-Time Project Setup for Developers

When a new developer starts working on this project, the usual steps are:

### 1. Start containers

```bash
docker compose up --build -d
```

### 2. Run database migrations

```bash
docker compose exec django python manage.py migrate
```

### 3. Create superuser

```bash
docker compose exec django python manage.py createsuperuser
```

### 4. Start frontend development watcher if needed

```bash
docker compose exec node npm run dev
```

### 5. Open the application

* Django app: according to mapped port in `docker-compose.yml`
* MySQL: according to mapped port in `docker-compose.yml`

Typical examples might be:

* `http://localhost:8000`
* `http://127.0.0.1:8000`

---

## Static Files

This project includes:

* `static/input.css`
* `static_build/output.css`
* `app/static/`
* `app/static_build/`

This indicates that Tailwind/DaisyUI assets are compiled and then used by Django.

Typical static file workflow:

### During frontend development

```bash
docker compose exec node npm run dev
```

### For production build

```bash
docker compose exec node npm run build
docker compose exec django python manage.py collectstatic --noinput
```

---

## Production Setup

A separate production compose file exists:

```bash
docker-compose.prod.yml
```

To start production services:

```bash
docker compose -f docker-compose.prod.yml up --build -d
```

To stop production services:

```bash
docker compose -f docker-compose.prod.yml down
```

If Nginx is configured in production, it should handle:

* reverse proxying to Django
* serving static files
* production traffic routing

---

## Useful Commands Reference

### Docker

```bash
docker compose up
docker compose up --build
docker compose down
docker compose down -v
docker compose ps
docker compose logs
docker compose logs -f django
docker compose logs -f node
docker compose logs -f mysql
```

### Django

```bash
docker compose exec django bash
docker compose exec django python manage.py makemigrations
docker compose exec django python manage.py migrate
docker compose exec django python manage.py createsuperuser
docker compose exec django python manage.py shell
docker compose exec django python manage.py collectstatic --noinput
```

### Node

```bash
docker compose exec node bash
docker compose exec node npm install
docker compose exec node npm run dev
docker compose exec node npm run build
```

### MySQL

```bash
docker compose exec mysql bash
```

---

## Developer Notes

* Run all backend commands inside the **django** container.
* Run all frontend commands inside the **node** container.
* Run database-related commands inside the **mysql** container when needed.
* Do not depend on host machine Python or Node versions.
* Keep all dependencies and workflows container-based for consistency across developers and servers.

---

## Recommended Team Workflow

For daily development:

1. Start containers with Docker Compose.
2. Use the Django container for backend work.
3. Use the Node container for Tailwind/DaisyUI work.
4. Apply migrations whenever models change.
5. Rebuild frontend assets when UI styles change.
6. Use the production compose file for deployment.

---

## Git Workflow (Mandatory)

Direct pushes to the **main** branch are restricted. All development must happen through feature branches.

### Standard Workflow

```bash
# make sure you're up to date
git checkout main
git pull origin main

# create a new branch
git checkout -b feature/sample-test

# add and commit your changes
git add .
git commit -m "Add sample.txt for testing"

# push branch to remote
git push origin feature/sample-test
```

### Important Rules

* Never push directly to `main`.
* Always create a new branch for every feature, bugfix, or change.
* Use meaningful branch names:

  * `feature/<feature-name>`
  * `bugfix/<issue-name>`
  * `hotfix/<urgent-fix>`
* After pushing your branch, create a **Pull Request (PR)** to merge into `main`.
* Ensure your branch is updated with latest `main` before raising PR:

```bash
git checkout main
git pull origin main
git checkout feature/sample-test
git merge main
```

---

## Troubleshooting

### Container not starting

```bash
docker compose logs -f
```

### Django command not working

Make sure the Django container is running:

```bash
docker compose ps
```

Then run:

```bash
docker compose exec django bash
```

### npm command not working

Make sure the Node container is running:

```bash
docker compose ps
```

Then run:

```bash
docker compose exec node bash
```

### Database connection issue

Check whether:

* the MySQL container is running
* `.env` values match Django database settings
* database host is set to the Docker service name, usually `mysql`

---

## Summary

This project uses Docker-based development so every developer follows the same workflow.

* Use **Django container** for backend commands
* Use **Node container** for frontend commands
* Use **MySQL container** for database access
* Use **Docker Compose** for both development and production orchestration

This keeps the project reproducible, consistent, and easier to deploy.
