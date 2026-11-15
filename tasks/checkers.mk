check-format: ## Check the project format with ruff (sources, tests and scripts).
	uv run ruff format --check .

check-quality: ## Check the project code quality with ruff (sources, tests and scripts).
	uv run ruff check .

check-types: ## Check the project type annotations with mypy.
	uv run --group test mypy

check-lock: ## Check the uv lock file is up to date with pyproject.toml.
	uv lock --check

check-tests: ## Check the project unit tests with pytest.
	uv run --group test pytest

check-coverage: ## Check the project test coverage with coverage.
	uv run --group test coverage run --source=pyspokes -m pytest
	uv run --group test coverage report --fail-under=80

checkers: check-lock check-format check-quality check-types check-coverage ## Run all the checkers.
