# Development helpers: run the dashboard and ingest from THIS checkout (any
# branch), without touching the installed copy that `claude-usage` runs.
# `make help` lists the targets; `make info` shows which venv and database
# they use.

SHELL := /bin/bash

PORT ?= 8501
SIDE_PORT ?= 8502
INSTALL_DIR ?= $(HOME)/.local/share/claude-usage
PLIST := $(HOME)/Library/LaunchAgents/com.robindebled.claude-usage-ingest.plist

# The checkout's own venv, separate from the installed app's
# ($(INSTALL_DIR)/venv), so dependency changes on a branch never affect the
# installed dashboard. Created and synced from requirements-dev.txt by `make venv`.
VENV ?= $(CURDIR)/.venv
STREAMLIT := $(VENV)/bin/streamlit
# Rerun the dashboard when a source file is saved.
DEV_FLAGS := --server.runOnSave true

# The database the scheduled ingest writes to: CLAUDE_USAGE_DATA_DIR if set,
# else the value in the launchd job, else the ingest default.
LIVE_DATA_DIR ?= $(or $(CLAUDE_USAGE_DATA_DIR),$(shell /usr/libexec/PlistBuddy -c "Print :EnvironmentVariables:CLAUDE_USAGE_DATA_DIR" "$(PLIST)" 2>/dev/null),$(HOME)/.local/state/claude-usage)
LIVE_DB := $(LIVE_DATA_DIR:/=)/usage.db
# Throwaway copy of the live database for branches that change the schema.
SNAPSHOT_DIR ?= $(CURDIR)/.dev-data

.PHONY: help info venv venv-clean dev dev-side snapshot dev-snapshot ingest-snapshot install lint check-schema

help:  ## List targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-16s %s\n", $$1, $$2}'

info:  ## Show the venv, databases and schema versions in use
	@echo "branch:            $$(git rev-parse --abbrev-ref HEAD)"
	@echo "dev venv:          $(VENV) $$([ -x $(VENV)/bin/python ] && $(VENV)/bin/python --version || echo '(missing: run make venv)')"
	@echo "active venv:       $${VIRTUAL_ENV:-(none activated in this shell)}"
	@echo "installed venv:    $(INSTALL_DIR)/venv (used by claude-usage; not touched here)"
	@echo "live data dir:     $(LIVE_DATA_DIR)"
	@echo "live DB schema:    $$(sqlite3 "$(LIVE_DB)" 'PRAGMA user_version' 2>/dev/null || echo '(no database)')"
	@echo "branch schema:     $$(python3 -c 'import ingest; print(ingest.SCHEMA_VERSION)')"
	@echo "snapshot dir:      $(SNAPSHOT_DIR) $$([ -f $(SNAPSHOT_DIR)/usage.db ] || echo '(none yet)')"
	@echo "installed server:  $$($(INSTALL_DIR)/bin/claude-usage --status 2>/dev/null | head -1)"

venv:  ## Create or sync the checkout's venv from requirements-dev.txt
	@[ -x $(VENV)/bin/pip ] || python3 -m venv $(VENV)
	@$(VENV)/bin/pip install --quiet --upgrade pip
	@$(VENV)/bin/pip install --quiet -r requirements-dev.txt
	@echo "venv ready: $(VENV) ($$($(VENV)/bin/python --version))"
	@echo "To add or remove a dependency: edit requirements.txt, then run 'make venv-clean venv'."

venv-clean:  ## Delete the checkout's venv
	rm -rf $(VENV)

$(STREAMLIT):
	@$(MAKE) --no-print-directory venv

# The dashboard reads the database without migrating it, so a branch whose
# schema is ahead of the live database would query columns that don't exist.
check-schema:
	@branch=$$(python3 -c 'import ingest; print(ingest.SCHEMA_VERSION)'); \
	live=$$(sqlite3 "$(LIVE_DB)" 'PRAGMA user_version' 2>/dev/null || echo 0); \
	if [ "$$branch" -gt "$$live" ]; then \
		echo "This branch is at schema v$$branch; the live database is at v$$live."; \
		echo "Use 'make dev-snapshot' so the branch migrates a copy, not the live database."; \
		exit 1; \
	fi

dev: $(STREAMLIT) check-schema  ## Stop the installed dashboard and run this checkout's on PORT
	@$(INSTALL_DIR)/bin/claude-usage --stop >/dev/null 2>&1 || true
	@echo "venv: $(VENV)  data: $(LIVE_DATA_DIR)  url: http://localhost:$(PORT)"
	@echo "Ctrl+C to stop; run 'claude-usage' to bring back the installed dashboard."
	CLAUDE_USAGE_DATA_DIR=$(LIVE_DATA_DIR) $(STREAMLIT) run dashboard.py --server.port $(PORT) $(DEV_FLAGS)

dev-side: $(STREAMLIT) check-schema  ## Run this checkout's dashboard on SIDE_PORT, next to the installed one
	@echo "venv: $(VENV)  data: $(LIVE_DATA_DIR)  url: http://localhost:$(SIDE_PORT)"
	CLAUDE_USAGE_DATA_DIR=$(LIVE_DATA_DIR) $(STREAMLIT) run dashboard.py --server.port $(SIDE_PORT) $(DEV_FLAGS)

snapshot:  ## Copy the live database into SNAPSHOT_DIR
	@mkdir -p $(SNAPSHOT_DIR)
	sqlite3 "$(LIVE_DB)" ".backup '$(SNAPSHOT_DIR)/usage.db'"

ingest-snapshot: snapshot  ## Run this checkout's ingest (and migrations) against the snapshot
	CLAUDE_USAGE_DATA_DIR=$(SNAPSHOT_DIR) python3 ingest.py

dev-snapshot: $(STREAMLIT) ingest-snapshot  ## Snapshot, migrate it with this checkout's ingest, and run the dashboard on SIDE_PORT
	@echo "venv: $(VENV)  data: $(SNAPSHOT_DIR) (copy)  url: http://localhost:$(SIDE_PORT)"
	CLAUDE_USAGE_DATA_DIR=$(SNAPSHOT_DIR) $(STREAMLIT) run dashboard.py --server.port $(SIDE_PORT) $(DEV_FLAGS)

install:  ## Install this checkout as the claude-usage app (no git pull), keeping the live data dir
	CLAUDE_USAGE_DATA_DIR=$(LIVE_DATA_DIR) ./install.sh

lint:  ## ruff check the Python files
	uvx ruff check *.py
