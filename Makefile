# Developer-facing targets for compute-ops.
.DEFAULT_GOAL := help

# Keep checks in prerequisite order even when invoked with -j.
.NOTPARALLEL:

.PHONY: help format-check format ruff ruff-fix mypy pytest ansible-lint yamllint
.PHONY: structure imports lint test check audit-type-imports
.PHONY: check-persistent test-persistent pytest-persistent

help:
	@echo 'compute-ops --- available targets:'
	@echo '  help              List these targets (default)'
	@echo '  check             Run all checks and offline tests (prefer tmpfs)'
	@echo '  check-persistent  Run all checks and offline tests on local disk'
	@echo '  lint              Run all static checks'
	@echo '  test              Run Python checks and offline tests'
	@echo '  test-persistent   Run Python checks and offline tests on local disk'
	@echo '  format-check      Check Python formatting without rewriting files'
	@echo '  format            Reformat Python files in place'
	@echo '  ruff              Lint Python with Ruff'
	@echo '  audit-type-imports  Report advisory type-only imports without edits'
	@echo '  ruff-fix          Apply available Ruff lint fixes in place'
	@echo '  structure         Check source limits and test substitutions'
	@echo '  imports           Check import cycles and dependencies on test code'
	@echo '  mypy              Type-check Python in strict mode'
	@echo '  pytest            Run only the offline test suite'
	@echo '  pytest-persistent Run only the offline suite on local disk'
	@echo '  ansible-lint      Lint Ansible content in generic/ansible/'
	@echo '  yamllint          Lint the generic Ansible YAML files'
	@echo 'Optional absolute temporary parents (never cleared):'
	@echo '  COMPUTE_OPS_TEST_TMPDIR         Routine tests'
	@echo '  COMPUTE_OPS_PERSISTENT_TMPDIR  Persistent tests (disk required)'

format-check:
	uv run ruff format --check src tests

format:
	uv run ruff format src tests

ruff:
	uv run ruff check src tests

audit-type-imports:
	uv run --no-sync ruff check --no-cache --no-fix --select TC001,TC002,TC003 --exit-zero src tests

ruff-fix:
	uv run ruff check --fix src tests

mypy:
	uv run mypy

pytest:
	uv run python tests/quality/run_tests.py routine

pytest-persistent:
	uv run python tests/quality/run_tests.py persistent

ansible-lint:
	uv run ansible-lint generic/ansible

yamllint:
	uv run yamllint generic/ansible

structure:
	uv run python tests/quality/check_project.py structure

imports:
	uv run python tests/quality/check_project.py imports

lint: format-check ruff mypy structure imports ansible-lint yamllint

test: format-check ruff mypy pytest

test-persistent: format-check ruff mypy pytest-persistent

check: lint test

check-persistent: lint test-persistent
