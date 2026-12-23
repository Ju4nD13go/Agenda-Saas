# Agenda SaaS

Plataforma de reservas online para pequeños negocios de servicios en Colombia
(barberías, peluquerías, spas, uñas, consultorios).

Stack: Django + Django REST Framework + PostgreSQL (backend) · React 19 + Vite (frontend).

## Requisitos

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (abierto y corriendo)
- [uv](https://docs.astral.sh/uv/getting-started/installation/) (instala Python 3.13 solo, si hace falta)
- Node.js 24
- Git

## Levantar el proyecto (menos de 10 minutos)

### 1. Clonar y levantar la base de datos

```bash
git clone https://github.com/Ju4nD13go/Agenda-Saas.git
cd Agenda-Saas
docker compose up -d
```

PostgreSQL queda en `localhost:5433`. Si tenías el contenedor `agenda_redis` de versiones anteriores, ya no se usa: `docker compose up -d --remove-orphans` lo quita.

### 2. Backend

```bash
cd backend
uv sync                                  # crea .venv e instala todo
cp .env.example .env                     # en PowerShell: Copy-Item .env.example .env
uv run python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"
```

Pega la clave que imprime el último comando en `SECRET_KEY` dentro de `backend/.env`.
El resto de valores de `.env.example` ya coinciden con `docker-compose.yml`.

```bash
uv run python manage.py migrate          # también crea la tabla de los límites de intentos
uv run pytest                            # todo debe salir en verde
uv run python manage.py createsuperuser  # opcional, para entrar a /admin
uv run python manage.py runserver        # http://localhost:8000
```

En otra terminal, el worker que envía los correos en segundo plano (se muestran en esa consola mientras no haya `RESEND_API_KEY`):

```bash
cd backend
uv run python manage.py db_worker
```

### 3. Frontend

En otra terminal:

```bash
cd frontend
npm install
npm run dev                              # http://localhost:5173
```

### 4. Hooks de pre-commit (una sola vez)

```bash
cd backend
uv run pre-commit install
```

Antes de cada commit se corren ruff, limpieza de espacios y un bloqueo que impide subir archivos `.env`.

## Comandos útiles

| Comando | Para qué |
| --- | --- |
| `docker compose up -d` / `docker compose down` | Encender / apagar PostgreSQL |
| `uv run python manage.py db_worker` | Ejecutar las tareas en segundo plano: correos de citas, recuperar la contraseña y confirmar el correo |
| `uv run python manage.py send_reminders` | Enviar los recordatorios de 24 h y 1 h (en producción, cada 15 minutos con cron) |
| `uv run python manage.py prune_invitations` | Borrar invitaciones vencidas, aceptadas o canceladas hace más de 30 días (en producción, una vez al día con cron) |
| `uv run pytest` | Pruebas del backend |
| `uv run ruff check . && uv run ruff format .` | Lint y formato del backend |
| `uv run python manage.py makemigrations` | Crear migraciones |
| `npm run lint && npm run build` | Lint y build del frontend |

## Variables de entorno

Todas están documentadas en [`backend/.env.example`](backend/.env.example).
**Nunca subas `backend/.env`**: está en `.gitignore`, pre-commit lo bloquea y la CI falla si aparece.

## Ramas

```
main        ← se actualiza al cierre de cada semana (checkpoint aprobado)
develop     ← integración
feature/*   ← una rama por funcionalidad, PR a develop
```

La CI (GitHub Actions) corre lint, pruebas y build en cada PR y en cada push a `main` y `develop`.
