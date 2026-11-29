# One entry point for every command. `make help` lists them.
SHELL := /bin/bash
.SHELLFLAGS := -euo pipefail -c
.DEFAULT_GOAL := help

API := apps/api
WEB := apps/web
COMPOSE := docker compose -f testing/docker-compose.yml
LOCAL := ./testing/with-env.sh
PHOTO := $(LOCAL) uv --directory $(API) run photo
# From inside the app folder: only there does corepack pick the pnpm version the app declares.
PNPM := cd $(WEB) && pnpm
# Generated OpenAPI schema; the folder is git-ignored.
SCHEMA := $(CURDIR)/testing/data/openapi.json

HAS_API := $(wildcard $(API)/pyproject.toml)
HAS_WEB := $(wildcard $(WEB)/package.json)

define need_api
@test -f $(API)/pyproject.toml || { echo "make $@: $(API) is not there yet (no pyproject.toml)."; exit 1; }
endef

define need_web
@test -f $(WEB)/package.json || { echo "make $@: $(WEB) is not there yet (no package.json)."; exit 1; }
endef

.PHONY: help setup setup-api setup-web up down logs reset migrate seed smoke api worker zip-worker web \
	doctor ingest api-types check check-api check-web docs-check check-infra check-stack \
	rehearse-up rehearse rehearse-down

help: ## List the targets
	@grep -hE '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-13s %s\n", $$1, $$2}'

setup: setup-api setup-web ## Install API and web dependencies

ifneq ($(HAS_API),)
setup-api:
	uv --directory $(API) sync
else
setup-api:
	@echo "setup-api: skipped, $(API) is not there yet"
endif

ifneq ($(HAS_WEB),)
setup-web:
	$(PNPM) install --frozen-lockfile
else
setup-web:
	@echo "setup-web: skipped, $(WEB) is not there yet"
endif

up: ## Start local Postgres and object storage, and set up the bucket
	$(COMPOSE) up -d --wait
	$(LOCAL) uv run --script testing/bucket_setup.py

down: ## Stop the local services (data is kept)
	$(COMPOSE) down

logs: ## Follow the local service logs
	$(COMPOSE) logs --follow --tail=100

reset: ## Delete local data and start the services again, empty
	./testing/reset.sh

migrate: ## Apply SQL migrations
	$(need_api)
	$(PHOTO) migrate up

seed: ## Sample photographer, event, folders, photos and guests (needs api and worker)
	$(need_api)
	$(LOCAL) uv run --script testing/seed.py

smoke: ## End-to-end check over HTTP, fake face engine (needs api, worker, zip-worker)
	$(need_api)
	$(LOCAL) uv run --script testing/smoke.py

api: ## Run the API with reload on port 8000
	$(need_api)
	$(LOCAL) uv --directory $(API) run uvicorn photo_api.main:create_app --factory --reload --host 127.0.0.1 --port 8000 --no-access-log

worker: ## Run the photo processing worker
	$(need_api)
	$(PHOTO) worker --kinds process_photo

zip-worker: ## Run the worker that builds ZIP downloads
	$(need_api)
	$(PHOTO) worker --kinds build_zip

web: ## Run the web dev server on port 3000
	$(need_web)
	$(LOCAL) bash -c 'cd $(WEB) && exec pnpm run dev'

doctor: ## Check database, bucket, presigned URLs and face model
	$(need_api)
	$(PHOTO) doctor

ingest: ## Bulk upload: make ingest EVENT=<slug> FOLDER=<name> DIR=testing/photos
	$(need_api)
	@test -n "$(EVENT)" -a -n "$(FOLDER)" -a -d "$(DIR)" || { echo "usage: make ingest EVENT=<slug> FOLDER=<name> DIR=<directory>"; exit 1; }
	@$(PHOTO) ingest --event "$(EVENT)" --folder "$(FOLDER)" "$$(realpath "$(DIR)")"

api-types: ## Regenerate the web API types from the OpenAPI schema
	$(need_api)
	$(need_web)
	@mkdir -p $(dir $(SCHEMA))
	$(PHOTO) openapi --out $(SCHEMA)
	API_OPENAPI_URL=$(SCHEMA) $(LOCAL) bash -c 'cd $(WEB) && exec pnpm run api-types'

check: check-api check-web docs-check ## Lint, types, tests, build and docs links

ifneq ($(HAS_API),)
# The tests start their own throwaway Postgres: they need Docker, not 'make up'.
check-api:
	uv --directory $(API) run ruff check .
	uv --directory $(API) run ruff format --check .
	uv --directory $(API) run pyright
	uv --directory $(API) run pytest
else
check-api:
	@echo "check-api: skipped, $(API) is not there yet"
endif

ifneq ($(HAS_WEB),)
check-web:
	$(PNPM) run lint
	$(PNPM) run typecheck
	$(PNPM) run test
	$(PNPM) run build
else
check-web:
	@echo "check-web: skipped, $(WEB) is not there yet"
endif

docs-check: ## Doc links work and every doc is indexed
	python3 .claude/scripts/check_docs.py

check-infra: ## Compose, Caddyfile, shell scripts, deploy script and seed images (needs Docker)
	./infra/tests/check.sh

REHEARSAL := ./testing/rehearsal.sh

rehearse-up: ## Production containers and limits on this machine (FACE_ENGINE=insightface for the model)
	$(REHEARSAL) up

rehearse: ## Run one against them: make rehearse SCRIPT=smoke|load|selfie_burst
	@test -f "testing/$(SCRIPT).py" || { echo "usage: make rehearse SCRIPT=smoke|load|selfie_burst"; exit 1; }
	$(REHEARSAL) run uv run --script testing/$(SCRIPT).py

rehearse-down: ## Remove the rehearsal containers and their data
	$(REHEARSAL) down

check-stack: ## Storage behaviour and backup and restore, against the running stack
	$(LOCAL) uv run --script testing/check_storage.py
	./infra/tests/backup_restore_test.sh
