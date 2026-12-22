/* Controller Router: SetRoute, DebugAll fan-out; else forward to target. */
#ifndef SPINME_TA_ROUTER_H
#define SPINME_TA_ROUTER_H

#include "ta_event.h"

#ifdef __cplusplus
extern "C" {
#endif

#define TA_CONTROLLER_NAME "Controller"

/* ta_router_reset -- Ta router reset.
 * Arguments: none.
 * Returns: nothing. */
void ta_router_reset(void);
/* ta_router_start -- Ta router start.
 * Arguments: none.
 * Returns: nothing. */
void ta_router_start(void); /* register as Controller */
/* ta_router_enqueue -- Ta router enqueue.
 * Arguments:
 *   env: in, const ta_event_envelope_t *env
 * Returns: int. */
int ta_router_enqueue(const ta_event_envelope_t *env);
/* Empty string if none.
 * Arguments: none.
 * Returns: const char *. */
const char *ta_router_current_target(void);

#ifdef __cplusplus
}
#endif
#endif
