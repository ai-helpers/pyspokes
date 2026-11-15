clean-docs: ## Clean the documentation build.
	rm -rf docs/_build/

clean-caches: ## Clean the project caches.
	rm -f .coverage*
	rm -rf .ruff_cache/
	rm -rf .pytest_cache/

clean-python: ## Clean the Python caches.
	find . -type f -name '*.py[co]' -delete
	find . -type d -name __pycache__ -delete

clean-packages: ## Clean the project packages.
	rm -rf dist/

cleaners: clean-docs clean-caches clean-python clean-packages ## Run all the cleaners.
