.PHONY: install doctor test status

PYTHON ?= $(shell command -v python3 || echo python3)
PIP ?= $(PYTHON) -m pip
UNIFORGE_BIN ?= $(shell dirname $(PYTHON))/uniforge

install:
	$(PIP) install -e .
	mkdir -p $(HOME)/.local/bin
	ln -sf $(UNIFORGE_BIN) $(HOME)/.local/bin/uniforge

doctor:
	$(PYTHON) -m uniforge.cli doctor

test:
	$(PYTHON) -m uniforge.cli test

status:
	$(PYTHON) -m uniforge.cli status
