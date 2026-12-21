/* Global name -> enqueueFn registry (one mutex; not held across handlers). */
#ifndef SPINME_TA_REGISTRY_H
#define SPINME_TA_REGISTRY_H

#include "ta_event.h"

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef int (*ta_enqueue_fn)(const ta_event_envelope_t *env);

/* ta_registry_reset -- Ta registry reset.
 * Arguments: none.
 * Returns: nothing. */
void ta_registry_reset(void);
/* ta_registry_register -- Ta registry register.
 * Arguments:
 *   name: in, const char *name
 *   fn: in, ta_enqueue_fn fn
 * Returns: int. */
int ta_registry_register(const char *name, ta_enqueue_fn fn);
/* Drop name. 0 if removed, -1 if missing or bad args.
 * Arguments:
 *   name: in, const char *name
 * Returns: int. */
int ta_registry_unregister(const char *name);
/* ta_registry_lookup -- Ta registry lookup.
 * Arguments:
 *   name: in, const char *name
 * Returns: ta_enqueue_fn. */
ta_enqueue_fn ta_registry_lookup(const char *name);
/* Lookup + call; returns -1 if missing or enqueue fails.
 * Arguments:
 *   name: in, const char *name
 *   env: in, const ta_event_envelope_t *env
 * Returns: int. */
int ta_registry_post(const char *name, const ta_event_envelope_t *env);
/* Copy registered names into dst[i * stride]. Returns the count copied.
 * Arguments:
 *   dst: inout, char *dst
 *   stride: in, size_t stride
 *   max: in, size_t max
 * Returns: size_t. */
size_t ta_registry_copy_names(char *dst, size_t stride, size_t max);

/*
 * Actor stub: reply to Controller DebugStatus fan-out.
 * Posts DebugStatus with text to "controller" (same session_id).

 * Arguments:
 *   req: in, const ta_event_envelope_t *req
 *   actor_name: in, const char *actor_name
 *   text: in, const char *text
 * Returns: int. */
int ta_debug_status_reply(const ta_event_envelope_t *req, const char *actor_name,
                          const char *text);

#ifdef __cplusplus
}
#endif
#endif
