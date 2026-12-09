# volumio_resilience -- Volumio must not freeze when an external server fails.
#
#   make test                       fast result tests for the patch applier
#   make deploy-shd SHD_PASS=...    patch /volumio/app on the SHD + install watchdog
#
# See README.md for what the patch changes and how to roll it back.

SHD_HOST ?= 192.168.88.39
SHD_USER ?= volumiooem
SHD_PASS ?=

.PHONY: test deploy-shd

test:
	python3 -m unittest discover -s . -p 'test_*.py' -v

deploy-shd:
	@if [ -z "$(SHD_PASS)" ]; then \
	  echo "Set SHD_PASS (volumiooem SSH/sudo password)."; \
	  exit 1; \
	fi
	chmod +x deploy-shd.sh apply_resilience.py
	SHD_HOST="$(SHD_HOST)" SHD_USER="$(SHD_USER)" SHD_PASS="$(SHD_PASS)" \
	  ./deploy-shd.sh
