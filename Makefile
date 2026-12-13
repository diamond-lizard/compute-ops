# Developer-facing targets for compute-ops.
.DEFAULT_GOAL := help

# Keep checks in prerequisite order even when invoked with -j.
.NOTPARALLEL:

.PHONY: help format-check format ruff ruff-fix mypy pytest ansible-lint yamllint
.PHONY: lint test check

help:
	@echo 'compute-ops --- available targets:'
	@echo '  help          List these targets (default)'
	@echo '  check         Run all static checks and the offline test suite'
	@echo '  lint          Run all static checks'
	@echo '  test          Check Python formatting, lint and types, then run offline tests'
	@echo '  format-check  Check Python formatting without rewriting files'
	@echo '  format        Reformat Python files in place'
	@echo '  ruff          Lint Python with Ruff'
	@echo '  ruff-fix      Apply available Ruff lint fixes in place'
	@echo '  mypy          Type-check Python in strict mode'
	@echo '  pytest        Run only the offline test suite'
	@echo '  ansible-lint  Lint Ansible content in generic/ansible/'
	@echo '  yamllint      Lint the generic Ansible YAML files'

format-check:
	uv run ruff format --check src tests

format:
	uv run ruff format src tests

ruff:
	uv run ruff check src tests

ruff-fix:
	uv run ruff check --fix src tests

mypy:
	uv run mypy

pytest:
	uv run pytest tests -m 'not live'

ansible-lint:
	uv run ansible-lint generic/ansible

yamllint:
	uv run yamllint generic/ansible

lint: format-check ruff mypy ansible-lint yamllint

test: format-check ruff mypy pytest

check: lint test
