# Project Overview

This project is a Python-based backend server that provides a conversational AI interface for interacting with a DuckDB database. It uses FastAPI for the web server, Pydantic for data validation, and the OpenAI API for language model integration.

The core functionality allows users to have a conversation with an AI assistant that can query a DuckDB database using a set of predefined tools. The database is populated with data from CSV files located in the `data/` directory.

## Key Technologies

*   **Backend:** Python, FastAPI
*   **Database:** DuckDB
*   **AI:** OpenAI
*   **Data Validation:** Pydantic
*   **Build & Dependency Management:** uv

# Building and Running

## Installation

To install the required dependencies, run the following command:

```bash
uv pip install -r requirements.txt
```

## Running the Server

To run the FastAPI server, use the following command:

```bash
kaelio-server
```

The server will be available at `http://localhost:8000`.

You will also need to set the `OPENAI_API_KEY` environment variable to your OpenAI API key.

```bash
export OPENAI_API_KEY="your-api-key"
```

## Running Tests

To run the test suite, use the following command:

```bash
pytest
```

# Development Conventions

## Code Style

This project uses `ruff` for linting and code formatting. The configuration can be found in the `pyproject.toml` file.

## Type Checking

This project uses `mypy` for static type checking. The configuration can be found in the `pyproject.toml` file.

## Testing

Tests are located in the `tests/` directory and are written using `pytest`.
