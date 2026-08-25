# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Enterprise RAG — a Python backend service using FastAPI with uv for dependency management.

## Common Commands

```bash
uv sync                      # Install all dependencies
uv run uvicorn enterprise_rag.main:app --reload  # Dev server (port 8000)
uv run pytest                # Run tests
uv run ruff check .          # Lint
uv run ruff format --check . # Check formatting
uv run mypy src/             # Type check
uv run pre-commit run --all-files  # Run all pre-commit hooks
```

## Architecture

- **src layout**: All source code under `src/enterprise_rag/`, installed as editable package by hatchling
- **Config**: `src/enterprise_rag/core/config.py` — Pydantic Settings, env vars prefixed with `APP_` (e.g. `APP_DEBUG=true`), supports `.env` file
- **API versioning**: Routers under `src/enterprise_rag/api/v1/`, mounted at `/api/v1`
- **Entry point**: `enterprise_rag.main:app` — the FastAPI application instance

## Key Conventions

- Python 3.11+ (`requires-python = ">=3.11"`)
- `uv` for all dependency management — do not use pip directly
- Ruff for linting + formatting (replaces black, isort, flake8)
- Mypy in strict mode
- pytest-asyncio with `asyncio_mode = "auto"`
