# Developer workflow. Recipes are plain uv commands so they work with GNU Make on Linux, macOS and
# Windows (cmd.exe or Git Bash).

.DEFAULT_GOAL := help

# Keep Git Bash from rewriting the container paths passed to docker.
export MSYS_NO_PATHCONV := 1

ACTIONLINT_IMAGE := rhysd/actionlint:1.7.7

.PHONY: help install format format-check lint typecheck test coverage qa audit actionlint clean

help:
	@echo Targets:
	@echo   install       Sync the development environment with uv
	@echo   format        Format the code with ruff
	@echo   format-check  Check formatting without changing files
	@echo   lint          Run ruff check
	@echo   typecheck     Run mypy
	@echo   test          Run pytest with the coverage gate
	@echo   coverage      Write an HTML coverage report to htmlcov
	@echo   qa            format-check, lint, typecheck and test: run before pushing
	@echo   audit         Check the locked dependencies for known vulnerabilities, online only
	@echo   actionlint    Lint the workflows in docker, as CI does
	@echo   clean         Remove caches and coverage artifacts

install:
	uv sync --frozen

format:
	uv run ruff format src tests

format-check:
	uv run ruff format --check src tests

lint:
	uv run ruff check src tests

typecheck:
	uv run mypy src tests

test:
	uv run pytest --cov --cov-report=term-missing

coverage:
	uv run pytest --cov --cov-report=html

# audit stays out of qa because it queries the OSV service, and qa must also work offline
qa: format-check lint typecheck test

audit:
	uv audit --frozen --preview-features audit-command

actionlint:
	docker run --rm -v "$(CURDIR):/repo" -w /repo $(ACTIONLINT_IMAGE) -color

clean:
	uv run --no-project python -c "import pathlib, shutil; root = pathlib.Path('.'); caches = [p for p in root.rglob('__pycache__') if '.venv' not in p.parts]; [shutil.rmtree(p, ignore_errors=True) for p in [*caches, root / '.pytest_cache', root / '.mypy_cache', root / '.ruff_cache', root / 'htmlcov']]; (root / '.coverage').unlink(missing_ok=True)"
