# spinme top-level Make: host tests + board install (nucleus USB vs tasks OTA).
#
# Install (from this directory):
#   make usbinstallall      # rebuild + full USB flash (nucleus + linked actors)
#   make usbinstalltasks    # rebuild task blobs; USB-only tasks path (see note)
#   make otainstalltasks    # rebuild task blobs; PUT /kv/<key> to SPINME_HOST
#
# Env: SPINME_PIO, UPLOAD_PORT, SPINME_HOST (default spinme.local),
#      SPINME_OTA_REQUIRE_BLOBS=1 to fail otainstalltasks when stage is empty.

BINLINKS := ../binlinks
ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
SCRIPTS := $(ROOT)/scripts
FW_DIR := $(ROOT)/firmware/waveshare-knob-touch-lcd-1.8
PIO_ENV := waveshare_knob_18_s3
TASKS_DIR := $(ROOT)/build/tasks
BUILD_DIR := $(ROOT)/build

.PHONY: binlinks test all-tests test-taskevent test-shapes uitest
.PHONY: build build-nucleus build-tasks
.PHONY: clean distclean
.PHONY: usbinstallall usbinstalltasks otainstalltasks
.PHONY: shapes-c-methods

# Emitted C from Python IR. Regen when emitter sources change.
SHAPES_GEN := \
	$(ROOT)/shapes/generated/viewport_methods.gen.c \
	$(ROOT)/shapes/generated/bitmap_methods.gen.c \
	$(ROOT)/shapes/generated/l2r_methods.gen.c \
	$(ROOT)/shapes/generated/recolor_methods.gen.c \
	$(ROOT)/shapes/generated/swap_methods.gen.c \
	$(ROOT)/shapes/generated/t2b_methods.gen.c \
	$(ROOT)/shapes/generated/dispatch.gen.c \
	$(ROOT)/shapes/generated/xy_methods.gen.c \
	$(ROOT)/shapes/generated/app_title_methods.gen.c \
	$(ROOT)/shapes/generated/app_follow_methods.gen.c
SHAPES_GEN_DEPS := \
	$(ROOT)/shapes/gen_c_methods.py \
	$(ROOT)/shapes/emitters_c.py \
	$(ROOT)/shapes/viewport.py \
	$(ROOT)/shapes/bitmap.py \
	$(ROOT)/shapes/l2r.py \
	$(ROOT)/shapes/shapepack.py \
	$(ROOT)/shapes/mem.py \
	$(ROOT)/shapes/recolor.py \
	$(ROOT)/shapes/swap.py \
	$(ROOT)/shapes/t2b.py \
	$(ROOT)/shapes/xy.py \
	$(ROOT)/shapes/pack66.py \
	$(ROOT)/shapes/shape.py \
	$(ROOT)/shapes/paint.py \
	$(ROOT)/shapes/constants.py \
	$(ROOT)/shapes/lib/ta_shape_dispatch.c \
	$(ROOT)/shapes/lib/ta_shape_dispatch.h \
	$(ROOT)/shapes/lib/ir_pack66.h \
	$(ROOT)/shapes/app/title.py \
	$(ROOT)/shapes/app/follow.py \
	$(ROOT)/shapes/app/emitters_c.py

binlinks:
	mkdir -p $(BINLINKS)
	ln -sf ../spinme/host/scripts/spinmecli $(BINLINKS)/spinmecli
	ln -sf ../spinme/host/scripts/uitest $(BINLINKS)/uitest

uitest:
	$(MAKE) -C host uitest

# Fast suite: Python TaskEvent SoT + shape IR exemplar + host C tests.
test: test-taskevent test-shapes
	$(MAKE) -C host test

test-taskevent:
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/taskevent/py/test_taskevent.py
	cd "$(ROOT)" && PYTHONPATH=. ./taskevent/gen_c_header.py --check

shapes-c-methods:
	$(MAKE) -C "$(ROOT)/shapes" regen

$(SHAPES_GEN): $(SHAPES_GEN_DEPS)
	$(MAKE) -C "$(ROOT)/shapes" regen

test-shapes: $(SHAPES_GEN)
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_shape_dispatch.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_dispatch_packing.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_emitters.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_compose.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_viewport_shape.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_bitmap_shape.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_l2r_shape.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_recolor_shape.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_swap_shape.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_t2b_shape.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_xy_shape.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_dirty.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_paint.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_glyph_bin.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_pack66.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_app_title.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_app_follow.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_shapepack_mem.py
	cd "$(ROOT)" && PYTHONPATH=. detest --runner=unittest tests/shapes/py/test_dispatch_call_count.py
	cd "$(ROOT)" && PYTHONPATH=. python3 ./shapes/gen_c_methods.py --check

all-tests: test

# --- nucleus / tasks build -----------------------------------------------

build: build-nucleus build-tasks

build-nucleus:
	PIO="$$($(SCRIPTS)/resolve_pio.sh)"; \
	cd "$(FW_DIR)" && "$$PIO" run -e "$(PIO_ENV)"

build-tasks: $(TASKS_DIR)/.built

$(TASKS_DIR)/.built: $(SCRIPTS)/build_tasks.sh
	$(SCRIPTS)/build_tasks.sh "$(TASKS_DIR)"

# --- install -------------------------------------------------------------

usbinstallall: build
	PIO="$$($(SCRIPTS)/resolve_pio.sh)"; \
	PORT="$$($(SCRIPTS)/resolve_upload_port.sh)"; \
	cd "$(FW_DIR)" && "$$PIO" run -e "$(PIO_ENV)" -t upload --upload-port "$$PORT"

# Tasks-only over USB: no separate tasks partition yet (all-but-nucleus still
# linked into the USB image). Staging still runs; delivery is OTA PUT when
# blobs exist. Set SPINME_USB_TASKS_FORCE_FULL=1 to fall back to full USB flash.
usbinstalltasks: build-tasks
	@if [ "$(SPINME_USB_TASKS_FORCE_FULL)" = "1" ]; then \
	  $(MAKE) usbinstallall; \
	else \
	  echo "usbinstalltasks: no tasks-only USB partition yet; delivering via OTA path"; \
	  $(MAKE) otainstalltasks; \
	fi

otainstalltasks: build-tasks
	$(SCRIPTS)/ota_install_tasks.sh "$(or $(SPINME_HOST),spinme.local)" "$(TASKS_DIR)"

# --- clean ---------------------------------------------------------------

# clean: host C test objects + staged tasks + PlatformIO build for the active env.
clean:
	$(MAKE) -C host clean || true
	rm -rf "$(TASKS_DIR)"
	PIO="$$($(SCRIPTS)/resolve_pio.sh)"; \
	cd "$(FW_DIR)" && "$$PIO" run -e "$(PIO_ENV)" -t clean

# distclean: clean + wipe broader build caches under spinme/build and PIO.
distclean: clean
	rm -rf "$(BUILD_DIR)"
	rm -rf "$(FW_DIR)/.pio"
