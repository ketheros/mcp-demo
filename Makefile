SHELL := /usr/bin/env bash
.SHELLFLAGS := -eu -o pipefail -c

.PHONY: help install start-local test check deploy logs stop
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' Makefile | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-14s %s\n", $$1, $$2}'

install: ## Install dependencies
	uv sync

start-local: ## Run locally on http://localhost:8000 (no Docker)
	PUBLIC_URL=http://localhost:8000 ALLOWED_HOSTS=localhost:8000,127.0.0.1:8000 DATA_DIR=.data uv run python -m ketheros_demo

test: ## Run the end-to-end tests
	uv run pytest -q

check: ## Formatting and lint
	uvx black --check -l 120 src tests
	uvx flake8 --max-line-length 125 src tests

deploy: ## Build and (re)start the container on this host
	docker compose up -d --build

logs: ## Follow the container logs
	docker compose logs -f --tail 100

stop: ## Stop the container
	docker compose down
