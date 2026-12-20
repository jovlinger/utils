# spinme host tests (off-device redesign). Builds into build/ (gitignored).
#
# Library: event/ shape/ actor/ base/.
# Tests: ../tests/<subject>/c (PC). Post-flash drivers: ../tests/ondevice/.
# VPATH + -I keep #include "ta_*.h" and bare ta_*.c prerequisites working.

CC ?= cc
SRC_DIRS := event shape actor base
VPATH := ../tests/shapes/c ../tests/draw/c ../tests/ui/c ../tests/actors/c ../tests/events/c ../tests/kv/c ../tests/net/c ../tests/log/c $(SRC_DIRS)
INCLUDES := $(addprefix -I,$(SRC_DIRS))
WARN := -std=c99 -pedantic -Wall -Wextra -Werror -O1 -g \
	-fsanitize=address,undefined -fno-omit-frame-pointer $(INCLUDES)
BUILD := build

TESTS := $(BUILD)/test_smoke $(BUILD)/test_event_envelope $(BUILD)/test_queue \
	$(BUILD)/test_registry_logger $(BUILD)/test_router $(BUILD)/test_isr_mail \
	$(BUILD)/test_kv $(BUILD)/test_draw_events $(BUILD)/test_net_events \
	$(BUILD)/test_sched_events $(BUILD)/test_controller $(BUILD)/test_uilayout \
	$(BUILD)/test_shape_l2r $(BUILD)/test_shape_t2b $(BUILD)/test_text \
	$(BUILD)/test_draw_update \
	$(BUILD)/test_draw_phase1 $(BUILD)/test_draw_phase2 \
	$(BUILD)/test_sched_cadence $(BUILD)/test_follow_chrome \
	$(BUILD)/test_hit_dispatch $(BUILD)/test_net_mpd $(BUILD)/test_viewport \
	$(BUILD)/test_artwork $(BUILD)/test_actor $(BUILD)/test_boot \
	$(BUILD)/test_net_kv_http $(BUILD)/test_all_init $(BUILD)/test_kv_actor \
	$(BUILD)/test_log_accept $(BUILD)/test_log_drain $(BUILD)/test_log_init \
	$(BUILD)/test_net_sntp $(BUILD)/test_shape_swap \
	$(BUILD)/test_kv_editor $(BUILD)/test_screenshots $(BUILD)/test_wire \
	$(BUILD)/test_net_http_event $(BUILD)/test_debug $(BUILD)/test_runtime_cfg \
	$(BUILD)/test_debug_all

.PHONY: test test-py clean test-badness-music uitest test_driver ir-shapes

TESTS := $(TESTS) $(BUILD)/test_under_image $(BUILD)/test_draw_glass_contract \
	$(BUILD)/test_input_isr $(BUILD)/test_mpd_net $(BUILD)/test_draw_glass_owner \
	$(BUILD)/test_shape_draw \
	$(BUILD)/test_test_actor $(BUILD)/test_log_rings \
	$(BUILD)/test_http_actor $(BUILD)/test_rlc_badness \
	$(BUILD)/test_disi_glyphs_full \
	$(BUILD)/test_shape_recolor

# UI layout demos (xy_timed, compose_timed) run via ../tests/ui/py + build/test_driver.
PYTEST := .venv/bin/pytest

# ListEvents offers HTTP bodies via ta_net_http_event.
HTTP_EVENT := ta_net_http_event.c

# Draw is the glass owner: its actor pulls the whole glass model in.
DRAW_CORE := ta_draw_events.c ta_draw_glass.c ta_draw_update.c ta_ws_ui.c \
	ta_draw_phase1.c ta_draw_phase2.c ta_follow_chrome.c ta_hit_dispatch.c \
	ta_text.c ta_shape_l2r.c ta_shape_t2b.c ta_shape_swap.c \
	ta_shape_recolor.c ta_shape_draw.c \
	ta_chrome_icons.c \
	ta_wire.c ta_debug.c ta_log_accept.c ta_log_rings.c ta_kv_actor.c \
	ta_stack_compose.c ta_runtime_cfg.c ta_kv.c ta_uilayout.c ta_isr_mail.c \
	ta_queue.c $(HTTP_EVENT)
DRAW_HDRS := ta_draw_events.h ta_draw_glass.h ta_draw_update.h ta_ws_ui.h \
	ta_draw_phase1.h ta_draw_phase2.h ta_follow_chrome.h ta_hit_dispatch.h \
	ta_text.h ta_shape_l2r.h ta_shape_t2b.h ta_shape_swap.h \
	ta_shape_recolor.h ta_shape_draw.h \
	ta_chrome_icons.h \
	ta_wire.h ta_stack_compose.h ta_runtime_cfg.h ta_kv.h ta_uilayout.h \
	ta_isr_mail.h ta_queue.h ta_net_http_event.h

# Python-IR generated C (shapes/generated). Linked into DRAW_CORE so
# ta_glass_paint calls ContentShape bake + XYShape screen dispatch.
# ir_shapes remains a smoke binary. Product pixels still phase1/phase2
# until the cutover WI. Frozen host/tests are not edited here.
SHAPES := $(abspath ../shapes)
IR_GEN := \
	$(SHAPES)/generated/bitmap_methods.gen.c \
	$(SHAPES)/generated/l2r_methods.gen.c \
	$(SHAPES)/generated/viewport_methods.gen.c \
	$(SHAPES)/generated/swap_methods.gen.c \
	$(SHAPES)/generated/t2b_methods.gen.c \
	$(SHAPES)/generated/recolor_methods.gen.c \
	$(SHAPES)/generated/dispatch.gen.c \
	$(SHAPES)/generated/xy_methods.gen.c \
	$(SHAPES)/generated/app_title_methods.gen.c \
	$(SHAPES)/generated/app_follow_methods.gen.c
IR_WRAP := $(SHAPES)/lib/ta_shape_dispatch.c
IR_MAIN := $(SHAPES)/lib/ir_host_main.c
IR_CFLAGS := -DSPINME_IR_HOST -I$(SHAPES)/lib
IR_LINK := ta_ir_glass.c $(IR_GEN) $(IR_WRAP)
DRAW_CORE := $(DRAW_CORE) $(IR_LINK)
DRAW_HDRS := $(DRAW_HDRS) ta_ir_glass.h
WARN += $(IR_CFLAGS)

test: $(TESTS) $(BUILD)/test_driver $(BUILD)/ir_shapes
	@set -e; for t in $(TESTS); do ./$$t; done
	./$(BUILD)/ir_shapes
	$(MAKE) test-py

ir-shapes: $(BUILD)/ir_shapes

$(BUILD)/ir_shapes: $(IR_GEN) $(IR_WRAP) $(IR_MAIN) | $(BUILD)
	$(MAKE) -C $(SHAPES) regen
	$(CC) $(WARN) $(CFLAGS) $(IR_CFLAGS) -o $@ $(IR_GEN) $(IR_WRAP) $(IR_MAIN)

test-py: $(BUILD)/test_driver
	@test -x $(PYTEST) || { \
	  echo "missing $(PYTEST); from utils root: ./create_pipenv.sh spinme/host" >&2; \
	  exit 1; \
	}
	$(PYTEST) -q -c pytest.ini ../tests/ui/py

$(BUILD)/test_smoke: test_smoke.c | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

$(BUILD)/test_event_envelope: test_event_envelope.c ta_event.c ta_event.h \
		| $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

$(BUILD)/test_queue: test_queue.c ta_queue.c ta_queue.h ta_event.c ta_event.h \
		| $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

REG_SRCS := test_registry_logger.c ta_registry.c ta_init.c ta_logger.c \
	ta_queue.c ta_event.c $(HTTP_EVENT)
$(BUILD)/test_registry_logger: $(REG_SRCS) ta_registry.h ta_init.h ta_logger.h \
		ta_queue.h ta_event.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

ROUTER_SRCS := test_router.c ta_router.c $(HTTP_EVENT) ta_registry.c \
	ta_event.c
$(BUILD)/test_router: $(ROUTER_SRCS) ta_router.h ta_net_http_event.h \
		ta_registry.h ta_event.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

$(BUILD)/test_debug_all: test_debug_all.c ta_router.c $(HTTP_EVENT) \
		ta_registry.c ta_event.c ta_router.h ta_net_http_event.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

ISR_SRCS := test_isr_mail.c ta_isr_mail.c ta_queue.c ta_event.c
$(BUILD)/test_isr_mail: $(ISR_SRCS) ta_isr_mail.h ta_queue.h ta_event.h \
		| $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

$(BUILD)/test_kv: test_kv.c ta_kv.c ta_runtime_cfg.c ta_kv.h ta_runtime_cfg.h \
		| $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

$(BUILD)/test_runtime_cfg: test_runtime_cfg.c ta_runtime_cfg.c ta_kv.c \
		ta_runtime_cfg.h ta_kv.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

DRAW_SRCS := test_draw_events.c $(DRAW_CORE) ta_registry.c ta_event.c
$(BUILD)/test_draw_events: $(DRAW_SRCS) $(DRAW_HDRS) ta_registry.h \
		ta_event.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

NET_SRCS := test_net_events.c ta_net_events.c $(HTTP_EVENT) \
	ta_sched_events.c ta_registry.c ta_event.c ta_kv.c ta_runtime_cfg.c \
	ta_syslog_host.c ta_log_accept.c ta_log_rings.c ta_kv_actor.c
$(BUILD)/test_net_events: $(NET_SRCS) ta_net_events.h ta_net_http_event.h \
		ta_sched_events.h ta_registry.h ta_event.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

SCHED_SRCS := test_sched_events.c ta_sched_events.c $(HTTP_EVENT) \
	ta_registry.c ta_event.c
$(BUILD)/test_sched_events: $(SCHED_SRCS) ta_sched_events.h ta_draw_events.h \
		ta_registry.h ta_event.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

CAD_SRCS := test_sched_cadence.c ta_sched_events.c $(HTTP_EVENT) \
	ta_registry.c ta_event.c
$(BUILD)/test_sched_cadence: $(CAD_SRCS) ta_sched_events.h ta_draw_events.h \
		ta_registry.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

$(BUILD)/test_follow_chrome: test_follow_chrome.c ta_follow_chrome.c \
		ta_uilayout.c ta_follow_chrome.h ta_uilayout.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

# Host QuLog UDP sender required wherever ta_net_events links NET_LOG_DRAIN.
NET_SYSLOG := ta_syslog_host.c

HIT_SRCS := test_hit_dispatch.c $(DRAW_CORE) ta_controller.c ta_router.c \
	ta_net_events.c ta_sched_events.c ta_registry.c ta_event.c $(NET_SYSLOG)
$(BUILD)/test_hit_dispatch: $(HIT_SRCS) $(DRAW_HDRS) ta_controller.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

MPD_SRCS := test_net_mpd.c ta_net_mpd.c ta_registry.c ta_event.c
$(BUILD)/test_net_mpd: $(MPD_SRCS) ta_net_mpd.h ta_net_events.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

$(BUILD)/test_viewport: test_viewport.c ta_viewport.c ta_uilayout.c \
		ta_viewport.h ta_uilayout.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

ART_SRCS := test_artwork.c ta_artwork.c ta_sched_events.c $(HTTP_EVENT) \
	ta_registry.c ta_event.c
$(BUILD)/test_artwork: $(ART_SRCS) ta_artwork.h ta_sched_events.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

CTRL_SRCS := test_controller.c ta_controller.c ta_router.c $(DRAW_CORE) \
	ta_net_events.c ta_sched_events.c ta_registry.c ta_event.c $(NET_SYSLOG)
$(BUILD)/test_controller: $(CTRL_SRCS) ta_controller.h ta_router.h \
		$(DRAW_HDRS) ta_net_events.h ta_net_http_event.h ta_sched_events.h \
		ta_registry.h ta_event.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

MPDNET_SRCS := test_mpd_net.c ta_controller.c ta_router.c $(DRAW_CORE) \
	ta_net_events.c ta_sched_events.c ta_registry.c ta_event.c $(NET_SYSLOG)
$(BUILD)/test_mpd_net: $(MPDNET_SRCS) ta_controller.h ta_router.h \
		$(DRAW_HDRS) ta_net_events.h ta_net_http_event.h ta_net_backend.h \
		ta_sched_events.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

OWNER_SRCS := test_draw_glass_owner.c ta_controller.c ta_router.c $(DRAW_CORE) \
	ta_input_isr.c ta_net_events.c ta_sched_events.c ta_registry.c ta_event.c \
	$(NET_SYSLOG)
$(BUILD)/test_draw_glass_owner: $(OWNER_SRCS) ta_controller.h ta_router.h \
		$(DRAW_HDRS) ta_input_isr.h ta_net_events.h ta_net_http_event.h \
		ta_net_backend.h ta_sched_events.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

GLASS_SRCS := test_draw_glass_contract.c ta_draw_update.c ta_ws_ui.c \
	ta_draw_phase1.c ta_draw_phase2.c ta_under_image.c ta_shape_l2r.c \
	ta_shape_t2b.c ta_shape_swap.c ta_shape_recolor.c ta_shape_draw.c \
	ta_uilayout.c ta_viewport.c
$(BUILD)/test_draw_glass_contract: $(GLASS_SRCS) ta_draw_update.h ta_ws_ui.h \
		ta_draw_phase1.h ta_draw_phase2.h ta_under_image.h \
		ta_shape_swap.h ta_shape_recolor.h ta_shape_draw.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

$(BUILD)/test_under_image: test_under_image.c ta_under_image.c ta_uilayout.c \
		ta_under_image.h ta_draw_update.h ta_uilayout.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

IN_SRCS := test_input_isr.c ta_input_isr.c ta_isr_mail.c ta_queue.c ta_event.c
$(BUILD)/test_input_isr: $(IN_SRCS) ta_input_isr.h ta_isr_mail.h ta_queue.h \
		ta_event.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

$(BUILD)/test_uilayout: test_uilayout.c ta_uilayout.c ta_uilayout.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

L2R_SRCS := test_shape_l2r.c ta_shape_l2r.c ta_uilayout.c
$(BUILD)/test_shape_l2r: $(L2R_SRCS) ta_shape_l2r.h ta_uilayout.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

T2B_SRCS := test_shape_t2b.c ta_shape_t2b.c ta_shape_l2r.c ta_uilayout.c
$(BUILD)/test_shape_t2b: $(T2B_SRCS) ta_shape_t2b.h ta_shape_l2r.h \
		ta_uilayout.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

TEXT_SRCS := test_text.c ta_text.c ta_shape_l2r.c ta_uilayout.c
$(BUILD)/test_text: $(TEXT_SRCS) ta_text.h ta_shape_l2r.h ta_uilayout.h \
		| $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

UPD_SRCS := test_draw_update.c ta_draw_update.c ta_ws_ui.c ta_shape_l2r.c \
	ta_uilayout.c ta_viewport.c
$(BUILD)/test_draw_update: $(UPD_SRCS) ta_draw_update.h ta_ws_ui.h \
		ta_shape_l2r.h ta_uilayout.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

P1_SRCS := test_draw_phase1.c ta_draw_phase1.c ta_shape_l2r.c ta_shape_t2b.c \
	ta_shape_swap.c ta_shape_recolor.c ta_shape_draw.c ta_uilayout.c
$(BUILD)/test_draw_phase1: $(P1_SRCS) ta_draw_phase1.h ta_draw_update.h \
		ta_shape_l2r.h ta_shape_t2b.h ta_shape_swap.h ta_shape_recolor.h \
		ta_shape_draw.h ta_uilayout.h ta_viewport.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

P2_SRCS := test_draw_phase2.c ta_draw_phase2.c ta_shape_l2r.c ta_shape_t2b.c \
	ta_uilayout.c
$(BUILD)/test_draw_phase2: $(P2_SRCS) ta_draw_phase2.h ta_draw_update.h \
		ta_shape_l2r.h ta_shape_t2b.h ta_uilayout.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

$(BUILD)/test_actor: test_actor.c ta_actor.c ta_actor.h ta_registry.c \
		$(HTTP_EVENT) ta_registry.h ta_event.c ta_event.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

$(BUILD)/test_boot: test_boot.c ta_boot.c ta_boot.h ta_actor.c ta_kv.c \
		ta_runtime_cfg.c ta_registry.c $(HTTP_EVENT) ta_event.c ta_actor.h \
		ta_kv.h ta_registry.h ta_event.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

$(BUILD)/test_net_kv_http: test_net_kv_http.c ta_net_kv_http.c \
		ta_net_kv_http.h ta_boot.c ta_actor.c ta_kv.c ta_runtime_cfg.c \
		ta_registry.c $(HTTP_EVENT) ta_event.c | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

$(BUILD)/test_net_http_event: test_net_http_event.c $(HTTP_EVENT) \
		ta_test_actor.c ta_debug.c ta_log_accept.c ta_log_rings.c \
		ta_kv_actor.c ta_kv.c ta_runtime_cfg.c ta_router.c \
		ta_net_http_event.h ta_test_actor.h ta_registry.c ta_event.c \
		ta_net_events.h ta_event.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

$(BUILD)/test_all_init: test_all_init.c ta_all.c ta_all.h ta_registry.c \
		ta_event.c ta_registry.h ta_event.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

$(BUILD)/test_kv_actor: test_kv_actor.c ta_kv_actor.c ta_kv_actor.h ta_kv.c \
		ta_runtime_cfg.c ta_registry.c ta_event.c ta_net_http_event.c \
		ta_net_http_event.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

LOG_SRCS := ta_log_accept.c ta_log_rings.c ta_kv_actor.c ta_kv.c \
	ta_runtime_cfg.c ta_registry.c $(HTTP_EVENT) ta_event.c

$(BUILD)/test_log_accept: test_log_accept.c $(LOG_SRCS) | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

$(BUILD)/test_log_drain: test_log_drain.c $(LOG_SRCS) | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

$(BUILD)/test_log_rings: test_log_rings.c ta_log_rings.c ta_log_rings.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

$(BUILD)/test_log_init: test_log_init.c ta_log_accept.c ta_log_rings.c \
		ta_kv_actor.c ta_kv.c ta_runtime_cfg.c ta_all.c ta_registry.c \
		$(HTTP_EVENT) ta_event.c | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

$(BUILD)/test_net_sntp: test_net_sntp.c ta_net_sntp.c ta_runtime_cfg.c \
		ta_kv.c ta_net_sntp.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

$(BUILD)/test_shape_swap: test_shape_swap.c ta_shape_swap.c ta_draw_phase1.c \
		ta_draw_phase2.c ta_shape_l2r.c ta_shape_t2b.c ta_shape_recolor.c \
		ta_shape_draw.c ta_uilayout.c ta_viewport.c ta_shape_swap.h \
		ta_draw_phase1.h ta_draw_phase2.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

$(BUILD)/test_shape_recolor: test_shape_recolor.c ta_shape_recolor.c \
		ta_uilayout.c ta_shape_recolor.h ta_uilayout.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

$(BUILD)/test_kv_editor: test_kv_editor.c ta_kv_editor.c ta_kv.c \
		ta_runtime_cfg.c ta_shape_swap.c ta_uilayout.c ta_kv_editor.h \
		ta_kv.h ta_shape_swap.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

$(BUILD)/test_wire: test_wire.c ta_wire.c ta_shape_swap.c ta_uilayout.c \
		ta_registry.c ta_event.c ta_wire.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -DSPINME_NO_DEBUG_CHROME -o $@ $(filter %.c,$^) -lpthread

$(BUILD)/test_debug: test_debug.c $(DRAW_CORE) ta_viewport.c ta_registry.c \
		ta_event.c | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

SHOT_SRCS := test_screenshots.c ta_pack66_png.c ta_glyph_bin.c ta_kv_editor.c \
	ta_kv.c ta_runtime_cfg.c ta_draw_glass.c ta_draw_update.c ta_ws_ui.c \
	ta_draw_phase1.c ta_draw_phase2.c ta_follow_chrome.c ta_hit_dispatch.c \
	ta_text.c ta_shape_l2r.c ta_shape_t2b.c ta_shape_swap.c \
	ta_shape_recolor.c ta_shape_draw.c \
	ta_chrome_icons.c ta_wire.c ta_debug.c ta_log_accept.c ta_log_rings.c \
	ta_kv_actor.c ta_stack_compose.c ta_uilayout.c ta_isr_mail.c ta_queue.c \
	ta_viewport.c ta_registry.c $(HTTP_EVENT) ta_event.c $(IR_LINK)
$(BUILD)/test_screenshots: $(SHOT_SRCS) ta_pack66_png.h ta_glyph_bin.h \
		ta_kv_editor.h ta_draw_glass.h ta_follow_chrome.h ta_wire.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lz -lpthread

# Host glass capture: same ta_glass_paint / scroll_step path as device.
UITEST_SRCS := uitest.c ta_pack66_png.c ta_glyph_bin.c ta_artwork.c \
	ta_sched_events.c ta_kv.c ta_runtime_cfg.c ta_draw_glass.c ta_draw_update.c \
	ta_ws_ui.c \
	ta_draw_phase1.c ta_draw_phase2.c ta_follow_chrome.c ta_hit_dispatch.c \
	ta_text.c ta_shape_l2r.c ta_shape_t2b.c ta_shape_swap.c \
	ta_shape_recolor.c ta_shape_draw.c \
	ta_chrome_icons.c ta_wire.c ta_debug.c ta_log_accept.c ta_log_rings.c \
	ta_kv_actor.c ta_stack_compose.c ta_uilayout.c ta_isr_mail.c ta_queue.c \
	ta_viewport.c ta_registry.c $(HTTP_EVENT) ta_event.c $(IR_LINK)
$(BUILD)/uitest: $(UITEST_SRCS) ta_pack66_png.h ta_glyph_bin.h ta_artwork.h \
		ta_draw_glass.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lz -lpthread

uitest: $(BUILD)/uitest

# Host-only test driver: stdin commands, stdout PNG paths (driven by ../tests/ui/py).
TEST_DRIVER_SRCS := test_driver.c ta_pack66_png.c ta_glyph_bin.c \
	ta_kv.c ta_runtime_cfg.c ta_draw_glass.c ta_draw_update.c ta_ws_ui.c \
	ta_draw_phase1.c ta_draw_phase2.c ta_follow_chrome.c ta_hit_dispatch.c \
	ta_text.c ta_shape_l2r.c ta_shape_t2b.c ta_shape_swap.c \
	ta_shape_recolor.c ta_shape_draw.c ta_chrome_icons.c ta_wire.c \
	ta_debug.c ta_log_accept.c ta_log_rings.c ta_kv_actor.c \
	ta_stack_compose.c ta_uilayout.c ta_isr_mail.c ta_queue.c ta_viewport.c \
	ta_registry.c $(HTTP_EVENT) ta_event.c $(IR_LINK)
$(BUILD)/test_driver: $(TEST_DRIVER_SRCS) ta_draw_glass.h ta_pack66_png.h \
		ta_glyph_bin.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lz -lpthread

test_driver: $(BUILD)/test_driver

$(BUILD)/test_shape_draw: test_shape_draw.c ta_shape_draw.c ta_uilayout.c \
		ta_shape_draw.h ta_uilayout.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

$(BUILD)/test_rlc_badness: test_rlc_badness.c ta_shape_draw.c ta_uilayout.c \
		ta_shape_draw.h ta_uilayout.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^)

# Zone "Disi": 'i' and 's' ink fully on panel after circle-edge meta paint.
DISI_SRCS := test_disi_glyphs_full.c ta_pack66_png.c ta_glyph_bin.c \
	ta_kv.c ta_runtime_cfg.c ta_draw_glass.c ta_draw_update.c ta_ws_ui.c \
	ta_draw_phase1.c ta_draw_phase2.c ta_follow_chrome.c ta_hit_dispatch.c \
	ta_text.c ta_shape_l2r.c ta_shape_t2b.c ta_shape_swap.c \
	ta_shape_recolor.c ta_shape_draw.c \
	ta_chrome_icons.c ta_wire.c ta_debug.c ta_log_accept.c ta_log_rings.c \
	ta_kv_actor.c ta_stack_compose.c ta_uilayout.c ta_isr_mail.c ta_queue.c \
	ta_viewport.c ta_registry.c $(HTTP_EVENT) ta_event.c $(IR_LINK)
$(BUILD)/test_disi_glyphs_full: $(DISI_SRCS) ta_draw_glass.h ta_glyph_bin.h \
		ta_pack66_png.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lz -lpthread

BADNESS_MUSIC_SRCS := test_badness_music_paint.c ta_pack66_png.c ta_glyph_bin.c \
	ta_draw_glass.c ta_draw_update.c ta_ws_ui.c ta_draw_phase1.c \
	ta_draw_phase2.c \
	ta_follow_chrome.c ta_hit_dispatch.c ta_text.c ta_shape_l2r.c \
	ta_shape_t2b.c ta_shape_swap.c ta_shape_recolor.c ta_shape_draw.c \
	ta_chrome_icons.c \
	ta_wire.c ta_debug.c \
	ta_log_accept.c ta_log_rings.c ta_kv_actor.c ta_stack_compose.c ta_kv.c \
	ta_runtime_cfg.c ta_uilayout.c ta_isr_mail.c ta_queue.c ta_viewport.c \
	ta_event.c ta_registry.c $(HTTP_EVENT) ta_syslog_host.c $(IR_LINK)
$(BUILD)/test_badness_music_paint: $(BADNESS_MUSIC_SRCS) | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lz -lpthread

# Random albums from SPINME_MUSIC_ROOT (default /Volumes/flac/files).
test-badness-music: $(BUILD)/test_badness_music_paint
	./$(BUILD)/test_badness_music_paint

$(BUILD)/test_test_actor: test_test_actor.c ta_test_actor.c ta_net_http_event.c \
		ta_debug.c ta_log_accept.c ta_log_rings.c ta_kv_actor.c ta_kv.c \
		ta_runtime_cfg.c ta_registry.c ta_event.c ta_test_actor.h \
		ta_registry.h ta_event.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread

$(BUILD)/test_http_actor: test_http_actor.c ta_http_actor.c $(HTTP_EVENT) \
		ta_registry.c ta_event.c ta_http_actor.h ta_net_http_event.h \
		ta_registry.h | $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -o $@ $(filter %.c,$^) -lpthread


$(BUILD):
	mkdir -p $(BUILD)

clean:
	rm -rf $(BUILD)
