format-sources: ## Format the project with ruff (sources, tests and scripts).
	uv run ruff format .

format-imports: ## Fix the project import order with ruff.
	uv run ruff check --select I --fix .

formatters: format-imports format-sources ## Run all the formatters.
