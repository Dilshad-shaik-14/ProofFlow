.PHONY: doctor up down reset seed check e2e openapi

PROFILE ?= demo

doctor:
	python scripts/doctor.py

up:
	docker compose up -d --build
	docker compose exec api alembic upgrade head

down:
	docker compose down

reset:
	docker compose down -v
	docker compose up -d --build
	docker compose exec api alembic upgrade head
	docker compose exec api python ../seeds/seed.py --profile $(PROFILE)

seed:
	cd backend && python ../seeds/seed.py --profile $(PROFILE)

openapi:
	cd backend && python scripts/export_openapi.py

check:
	cd backend && ruff check . && pytest -q
	cd backend && python scripts/check_openapi_drift.py
	cd web && npm run typecheck && npm run lint && npm run build

e2e:
	cd web && npx playwright test
