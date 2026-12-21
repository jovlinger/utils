/* MPDController (real: drives Net) + SonosController stub (ControlEvents). */
#ifndef SPINME_TA_CONTROLLER_H
#define SPINME_TA_CONTROLLER_H

#include "ta_event.h"
#include "ta_net_events.h" /* ControlEvents + Net types */

#ifdef __cplusplus
extern "C" {
#endif


#define TA_MPD_NAME "MPDController"
#define TA_SONOS_NAME "SonosController"

/* Poll cadence armed on CTRL_SET_ACTIVE: Scheduler -> CTRL_POLL -> NET_POLL. */
#ifndef TA_MPD_POLL_MS
#define TA_MPD_POLL_MS 2000u
#endif
/* Volume model before any poll/absolute set has seeded it. */
#ifndef TA_MPD_VOL_DEFAULT
#define TA_MPD_VOL_DEFAULT 50
#endif

/*
 * CTRL_VOLUME (ta_ctrl_volume_t):
 *   mode NONE : touch on volume chrome; no Net traffic.
 *   mode REL  : model += delta, clamped 0..100.
 *   mode ABS  : model = absolute 0..100.
 * Any change posts NET_SET volume; while a SET is in flight the latest
 * level is coalesced and sent on SET_DONE.
 */

typedef struct ta_controller_stats {
    unsigned handled;
    unsigned unknown;
    unsigned set_active;
    unsigned toggle;
    unsigned volume;
    unsigned next;
    unsigned prev;
    unsigned replies_posted;
    /* MPD -> Net traffic. */
    unsigned net_set_posted;
    unsigned net_poll_posted;
    unsigned polls_skipped; /* CTRL_POLL while a poll was in flight */
    unsigned coalesced;     /* volume/toggle deferred behind in-flight SET */
    unsigned set_done;
    unsigned poll_done;
    unsigned draw_status_posted; /* DRAW_UPDATE status toward Draw */
} ta_controller_stats_t;

/* ta_mpd_reset -- Ta mpd reset.
 * Arguments: none.
 * Returns: nothing. */
void ta_mpd_reset(void);
/* ta_mpd_start -- Ta mpd start.
 * Arguments: none.
 * Returns: nothing. */
void ta_mpd_start(void);
/* ta_mpd_enqueue -- Ta mpd enqueue.
 * Arguments:
 *   env: in, const ta_event_envelope_t *env
 * Returns: int. */
int ta_mpd_enqueue(const ta_event_envelope_t *env);
/* ta_mpd_stats -- Ta mpd stats.
 * Arguments: none.
 * Returns: const ta_controller_stats_t *. */
const ta_controller_stats_t *ta_mpd_stats(void);
/* Current volume model (0..100).
 * Arguments: none.
 * Returns: int. */
int ta_mpd_volume(void);
/* Last player-reported volume / playing from POLL_DONE; -1 unknown.
 * Arguments: none.
 * Returns: int. */
int ta_mpd_polled(void);
/* ta_mpd_playing -- Ta mpd playing.
 * Arguments: none.
 * Returns: int. */
int ta_mpd_playing(void);
/* Nonzero while a NET_SET / NET_POLL awaits its DONE.
 * Arguments: none.
 * Returns: int. */
int ta_mpd_set_inflight(void);
/* ta_mpd_poll_inflight -- Ta mpd poll inflight.
 * Arguments: none.
 * Returns: int. */
int ta_mpd_poll_inflight(void);

/* ta_sonos_reset -- Ta sonos reset.
 * Arguments: none.
 * Returns: nothing. */
void ta_sonos_reset(void);
/* ta_sonos_start -- Ta sonos start.
 * Arguments: none.
 * Returns: nothing. */
void ta_sonos_start(void);
/* ta_sonos_enqueue -- Ta sonos enqueue.
 * Arguments:
 *   env: in, const ta_event_envelope_t *env
 * Returns: int. */
int ta_sonos_enqueue(const ta_event_envelope_t *env);
/* ta_sonos_stats -- Ta sonos stats.
 * Arguments: none.
 * Returns: const ta_controller_stats_t *. */
const ta_controller_stats_t *ta_sonos_stats(void);


#ifdef __cplusplus
}
#endif
#endif
