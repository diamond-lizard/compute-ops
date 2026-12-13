# Developer-facing targets for compute-ops.
#
# Running `make` with no target name lists what is available rather than doing
# anything. Every target runs its tool through `uv run`, so the project's own
# virtual environment and pinned versions are always the ones used.

.DEFAULT_GOAL := help

# Guarantee that the prerequisites of `test` run in the order written --- ruff
# first, then mypy --- rather than in whatever order a parallel make chooses.
.NOTPARALLEL:

.PHONY: help ruff ruff-fix mypy ansible-lint yamllint lint test

help:
	@echo 'compute-ops --- available targets:'
	@echo
	@echo '  ruff          Lint Python with ruff'
	@echo '  ruff-fix      Lint Python with ruff, applying the fixes it can'
	@echo '  mypy          Type-check Python with mypy, in strict mode'
	@echo '  ansible-lint  Lint Ansible content in generic/ansible/'
	@echo '  yamllint      Lint the generic Ansible YAML files'
	@echo '  lint          Run all four linters above'
	@echo '  test          Run ruff, then mypy, then the test suite'
	@echo

ruff:
	uv run ruff check src tests

ruff-fix:
	uv run ruff check --fix src tests

mypy:
	uv run mypy

ansible-lint:
	uv run ansible-lint generic/ansible

yamllint:
	uv run yamllint generic/ansible

lint: ruff mypy ansible-lint yamllint

test: ruff mypy
	uv run pytest tests/generic
