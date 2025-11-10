# Repository Guidelines

## Project Structure & Module Organization
Core services live in `src/kaelio`, with `server.py` hosting the FastAPI surface, `conversation_*` handling chat state, `openai_adapter.py` wrapping LLM calls, and `duckdb.py` exposing analytics tools. Reusable datasets stay in `data/`, while executable examples (such as the CLI entry in `__init__.py`) expect an `OPENAI_API_KEY`. All automated checks and fixtures sit in `tests/`, mirroring the module layout; add new suites beside the feature under test to keep coverage discoverable.

## Build, Test, and Development Commands
- `uv sync`: install runtime and `[dev]` dependencies defined in `pyproject.toml`.
- `uv run kaelio`: launch the CLI scenario defined in `src/kaelio/__init__.py`; requires DuckDB files under `data/` and the OpenAI key.
- `uv run python -m pytest`: run the default suite (slow/paid cases are already deselected via `pytest.ini`).
- `uv run ruff check src tests`: lint for style, imports, and common bugs.
- `uv run mypy src`: enforce typing guarantees for all public modules.

## Coding Style & Naming Conventions
Use Black-compatible 4-space indentation and explicit type hints for every public function and dataclass. Keep modules and functions snake_case, classes PascalCase, and constants SCREAMING_SNAKE_CASE. Favor pure functions or slender async services; when mutating shared state (e.g., repositories), hide it behind clearly named unit-of-work objects. Let Ruff and Mypy be the source of truth—run both locally before pushing.

## Testing Guidelines
Author new tests in `tests/` using pytest and pytest-asyncio; async helpers should mirror the coroutine names they cover (`test_server_complete_async`). Mark resource-heavy tests with `@pytest.mark.slow` or `@pytest.mark.paid` so the default `-k "not paid and not slow"` behaviour stays green. Maintain fixtures in `tests/conftest.py` and prefer factory helpers over inline literals. Aim for meaningful assertions on both LLM orchestration and DuckDB plans, not just status codes.

## Commit & Pull Request Guidelines
Commits follow the existing short, imperative format (`add fastapi server`, `fix mypy`). Keep related work atomic and include a one-line summary plus necessary context in the body when touching multiple modules. Pull requests should: describe the change and rationale, list validation steps (`uv run pytest`, `uv run ruff check`), reference tracked issues, and attach screenshots or sample payloads when API responses change. Never commit credentials or local DuckDB artifacts outside `data/`.

## Security & Configuration Tips
Secrets belong in your shell environment or `.env` files ignored by git; at minimum set `OPENAI_API_KEY` before invoking the CLI or wiring `build_app`. Treat `data/` as non-production input—scrub PII before uploading fixtures. When extending FastAPI endpoints, validate every request with Pydantic models to avoid runtime injection or schema drift.
