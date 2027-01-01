# Developer-facing targets for compute-ops.
.DEFAULT_GOAL := help
ANSIBLE_DATA := src/compute_ops/ansible/data

# Keep checks in prerequisite order even when invoked with -j.
.NOTPARALLEL:

.PHONY: help format-check format ruff ruff-fix mypy pytest ansible-lint yamllint
.PHONY: structure imports boundaries lint test check
.PHONY: check-persistent test-persistent pytest-persistent pytest-xfs-contracts pytest-xfs-parallel
.PHONY: check-xfs-hybrid check-model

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
	@echo '  ruff-fix          Apply available Ruff lint fixes in place'
	@echo '  structure         Check source limits and test substitutions'
	@echo '  imports           Check import cycles and dependencies on test code'
	@echo '  boundaries        Check provider and optional-extra import boundaries'
	@echo '  mypy              Type-check Python in strict mode'
	@echo '  pytest            Run only the offline test suite'
	@echo '  pytest-persistent Run only the offline suite on local disk'
	@echo '  pytest-xfs-contracts  Run the focused XFS diagnostic (not acceptance)'
	@echo '  pytest-xfs-parallel   Run all offline tests on XFS (diagnostic only)'
	@echo '  check-xfs-hybrid  Run lint, then all offline tests on tmpfs and a subset on XFS (diagnostic only)'
	@echo '  check-model       Run only the random lifecycle sequences (opt-in, prefer tmpfs)'
	@echo '  ansible-lint      Lint the packaged Ansible content'
	@echo '  yamllint          Lint the packaged Ansible YAML files'
	@echo 'Optional absolute temporary parents (never cleared):'
	@echo '  COMPUTE_OPS_TEST_TMPDIR         Routine tests'
	@echo '  COMPUTE_OPS_PERSISTENT_TMPDIR  Persistent tests (disk required)'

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
	uv run python tests/quality/run_tests.py routine

pytest-persistent:
	uv run python tests/quality/run_tests.py persistent

pytest-xfs-contracts:
	uv run python tests/quality/run_xfs_contracts.py

pytest-xfs-parallel:
	uv run python tests/quality/run_xfs_parallel.py

check-model:
	uv run python tests/quality/run_tests.py model

check-xfs-hybrid: lint
	uv run python tests/quality/run_xfs_hybrid.py

ansible-lint:
	ANSIBLE_CONFIG=$(ANSIBLE_DATA)/ansible.cfg uv run ansible-lint $(ANSIBLE_DATA)

yamllint:
	uv run yamllint $(ANSIBLE_DATA)

structure:
	uv run python tests/quality/check_project.py structure

imports:
	uv run python tests/quality/check_project.py imports

boundaries:
	uv run lint-imports --no-cache

lint: format-check ruff mypy structure imports boundaries ansible-lint yamllint

test: format-check ruff mypy pytest

test-persistent: format-check ruff mypy pytest-persistent

check: lint test

check-persistent: lint test-persistent
