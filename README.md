# Enterprise RAG

Enterprise Retrieval-Augmented Generation backend service.

## Quick Start

```bash
# Install dependencies
uv sync

# Run dev server
uv run uvicorn enterprise_rag.main:app --reload

# Run tests
uv run pytest

# Lint
uv run ruff check .
uv run ruff format --check .
uv run mypy src/
```
