document-%: ## Document the project in format %.
	uv run --group docs sphinx-build -W -b $* docs docs/_build/$*

documenters: clean-docs document-html ## Run all the documenters.

BADGES_DIR := docs/_static/badges

badges: ## Regenerate the test and coverage badges shown in the README.
	mkdir -p $(BADGES_DIR)
	if uv run --group test coverage run --source=pyspokes -m pytest -q; then status=passing; else status=failing; fi; \
	uv run --group test anybadge --label=tests --value=$$status --overwrite --file=$(BADGES_DIR)/test-badge.svg passing=green failing=red
	uv run --group test anybadge --label=coverage --value=$$(uv run --group test coverage report --format=total) --suffix='%' --overwrite --use-max \
		--file=$(BADGES_DIR)/coverage-badge.svg 50=red 70=orange 85=yellow 100=green
