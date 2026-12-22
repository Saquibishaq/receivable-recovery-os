.PHONY: api-dev web-dev api-test api-lint web-check check

api-dev:
	cd apps/api && uv run uvicorn src.main:app --reload --port 8000

web-dev:
	cd apps/web && pnpm dev

api-test:
	cd apps/api && uv run pytest -v

api-lint:
	cd apps/api && uv run ruff check src tests

web-check:
	cd apps/web && pnpm typecheck && pnpm build

check: api-test api-lint web-check
