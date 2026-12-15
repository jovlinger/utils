# shadup - content-addressed store and ingest pipeline.
#
# Library actions. This file is symlinked from
# /mnt/sdb2/music/flac/files/Makefile, so `make` there runs these targets.
# `make` with no goal prints this list.
#
#   make ingest DIRS="path ..."
#       Content-address each directory into data/ and files/<name>/.
#       Does not import tags or rebuild browse mirrors.
#   make postingest
#       For albums already under files/: musicscan where a provider sidecar
#       is missing, write .meta.combined.json, importtags,
#       refresh-extracted-tags (files/_meta and files/_tags), then remove
#       leftover album-local _tags directories and album-root symlinks whose
#       target has a _tags or _meta path component.
#
# Dev targets (invoked by name; safe from either directory):
#   make binlinks    refresh utils/binlinks for the shadup commands
#   make test        pytest
#   make all-tests   same as test

# realpath follows the files/Makefile symlink back to this directory.
SHADUP := $(patsubst %/,%,$(dir $(realpath $(lastword $(MAKEFILE_LIST)))))
BINLINKS := $(abspath $(SHADUP)/../binlinks)

.PHONY: help binlinks test all-tests ingest postingest

.DEFAULT_GOAL := help

VENV_PYTHON := $(SHADUP)/.venv/bin/python

$(VENV_PYTHON): $(SHADUP)/requirements.txt
	"$(SHADUP)/../create_pipenv.sh" --sync shadup

help:
	@printf '%s\n' \
	  'ingest DIRS="path ..."  import album dirs into the store; does NOT postingest (no tags)' \
	  'postingest              update musicology, import tags, rebuild mirrors, drop leftover in-album tag links', finally ensure tags have correct structure. \
	  'binlinks                refresh utils/binlinks for the shadup commands' \
	  'test                    pytest' \
	  'all-tests               same as test'

# Content-address album directories into the store. DIRS is required.
ingest:
	@test -n "$(DIRS)" || { printf '%s\n' 'usage: make ingest DIRS="path/to/album ..."' >&2; exit 2; }
	"$(SHADUP)/ingest.sh" $(DIRS)

# Scan missing sidecars, combine, importtags, rebuild _meta and _tags,
# then drop leftover in-album tag symlinks and album-local _tags dirs.
postingest:
	"$(SHADUP)/postingest"

binlinks:
	ln -sf ../shadup/ingest.sh $(BINLINKS)/ingest
	ln -sf ../shadup/postingest $(BINLINKS)/postingest
	ln -sf ../shadup/shadup $(BINLINKS)/shadup
	ln -sf ../shadup/importtags $(BINLINKS)/importtags
	ln -sf ../shadup/ingest-rename.sh $(BINLINKS)/ingest-rename
	ln -sf ../shadup/ingest-rename-dryrun.py $(BINLINKS)/ingest-rename-dryrun
	ln -sf ../shadup/refresh-extracted-tags.sh $(BINLINKS)/refresh-extracted-tags

test: $(VENV_PYTHON)
	cd "$(SHADUP)" && "$(VENV_PYTHON)" -m pytest

all-tests: test
