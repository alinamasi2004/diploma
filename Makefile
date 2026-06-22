# HomeService — convenience targets
.PHONY: help env build up down logs migrate makemigrations seed test shell createsuperuser psql restart ps

help:
	@echo "Targets:"
	@echo "  make env              Copy .env.example to .env if missing"
	@echo "  make build            Build all docker images"
	@echo "  make up               Start db, redis, backend, celery"
	@echo "  make down             Stop and remove containers"
	@echo "  make logs             Tail backend logs"
	@echo "  make migrate          Run migrations inside backend"
	@echo "  make makemigrations   Generate migrations (rarely needed)"
	@echo "  make seed             Run seed_demo_data"
	@echo "  make test             Run pytest"
	@echo "  make shell            Django shell inside backend"
	@echo "  make psql             Open psql in db container"
	@echo "  make createsuperuser  Create a Django superuser"

env:
	@if [ ! -f .env ]; then cp .env.example .env; echo "Created .env"; fi

build:
	docker compose build

up: env
	docker compose up -d
	@echo "API:      http://localhost:8000/api/"
	@echo "Docs:     http://localhost:8000/api/docs/"
	@echo "Admin:    http://localhost:8000/admin/"
	@echo "Frontend: http://localhost:5173/"

down:
	docker compose down

restart:
	docker compose restart backend celery-worker celery-beat

logs:
	docker compose logs -f backend

ps:
	docker compose ps

migrate:
	docker compose exec backend python manage.py migrate

makemigrations:
	docker compose exec backend python manage.py makemigrations

seed:
	docker compose exec backend python manage.py seed_demo_data --reset

test:
	docker compose exec backend pytest -x

shell:
	docker compose exec backend python manage.py shell

psql:
	docker compose exec db psql -U $${POSTGRES_USER:-homeservice} -d $${POSTGRES_DB:-homeservice}

createsuperuser:
	docker compose exec backend python manage.py createsuperuser
