PACKAGES := packages/fastapi-cbv-router packages/fastmcp-cbv-router

.PHONY: lint format test build

lint:
	@set -e; for package in $(PACKAGES); do \
		(cd "$$package" && uv run --locked ruff check src tests && \
		 uv run --locked ruff format --check src tests && uv run --locked mypy src); \
	done

format:
	@set -e; for package in $(PACKAGES); do \
		(cd "$$package" && uv run --locked ruff check --fix-only src tests && uv run --locked ruff format src tests); \
	done

test:
	@set -e; for package in $(PACKAGES); do (cd "$$package" && uv run --locked pytest); done

build:
	@set -e; for package in $(PACKAGES); do (cd "$$package" && uv build); done
