PY ?= python
NPROC ?= 2

.PHONY: install test test-all smoke study analyze paper all clean-smoke

install:
	$(PY) -m pip install -e ".[dev]"

test:
	$(PY) -m pytest -q

test-all:
	$(PY) -m pytest -q -m "radiance or not radiance"

smoke:
	$(PY) -m udisplit --smoke simulate --nproc $(NPROC)
	$(PY) -m udisplit --smoke analyze
	$(PY) -m udisplit --smoke paper

study:
	$(PY) -m udisplit simulate --nproc $(NPROC)
	$(PY) -m udisplit analyze

analyze:
	$(PY) -m udisplit analyze

paper:
	$(PY) -m udisplit paper

all: study paper

clean-smoke:
	rm -rf runs_smoke
