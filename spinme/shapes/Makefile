# Regen generated/*.gen.c from Python IR emitters (emitters_c.py).
# Host compile of those units is spinme/host/Makefile (build/ir_shapes).

ROOT := $(abspath ..)
PYTHON ?= python3

GEN := \
	generated/viewport_methods.gen.c \
	generated/bitmap_methods.gen.c \
	generated/l2r_methods.gen.c \
	generated/recolor_methods.gen.c \
	generated/swap_methods.gen.c \
	generated/t2b_methods.gen.c \
	generated/dispatch.gen.c \
	generated/xy_methods.gen.c \
	generated/app_title_methods.gen.c \
	generated/app_follow_methods.gen.c

GEN_DEPS := \
	gen_c_methods.py \
	emitters_c.py \
	viewport.py \
	bitmap.py \
	l2r.py \
	shapepack.py \
	mem.py \
	recolor.py \
	swap.py \
	t2b.py \
	xy.py \
	pack66.py \
	shape.py \
	paint.py \
	constants.py \
	lib/ta_shape_dispatch.c \
	lib/ta_shape_dispatch.h \
	lib/ir_pack66.h \
	app/title.py \
	app/follow.py \
	app/emitters_c.py

.PHONY: regen check

regen: $(GEN)

$(GEN): $(GEN_DEPS)
	cd "$(ROOT)" && PYTHONPATH=. $(PYTHON) ./shapes/gen_c_methods.py

check:
	cd "$(ROOT)" && PYTHONPATH=. $(PYTHON) ./shapes/gen_c_methods.py --check
