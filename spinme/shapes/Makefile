# Regen generated/dispatch.gen.c from Python IR emitters (emitters_c.py).
# Host compile of those units is spinme/host/Makefile (build/ir_shapes).

ROOT := $(abspath ..)
PYTHON ?= python3

GEN := generated/dispatch.gen.c generated/shape.c generated/draw.c generated/generated_draw.h

GEN_DEPS := \
	gen_c_methods.py \
	emitters_c.py \
	emit_draw_c.py \
	c_docstrings.py \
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
	lib/ta_shape_dispatch.c \
	lib/ta_shape_dispatch.h \
	app/title.py \
	app/follow.py \
	app/emitters_c.py

.PHONY: regen check

regen: $(GEN)

$(GEN): $(GEN_DEPS)
	cd "$(ROOT)" && PYTHONPATH=. $(PYTHON) ./shapes/gen_c_methods.py

check:
	cd "$(ROOT)" && PYTHONPATH=. $(PYTHON) ./shapes/gen_c_methods.py --check
