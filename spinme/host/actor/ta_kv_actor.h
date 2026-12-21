/* KvConfig TaskActor: owns the linked-list KV image (get/set/list/delete). */
#ifndef SPINME_TA_KV_ACTOR_H
#define SPINME_TA_KV_ACTOR_H

#include "ta_event.h"
#include "ta_kv.h"

#include <stddef.h>

#define TA_KVCONFIG_NAME "KvConfig"

/* ta_kvconfig_reset -- Ta kvconfig reset.
 * Arguments: none.
 * Returns: nothing. */
void ta_kvconfig_reset(void);
/* ta_kvconfig_enqueue -- Ta kvconfig enqueue.
 * Arguments:
 *   env: in, const ta_event_envelope_t *env
 * Returns: int. */
int ta_kvconfig_enqueue(const ta_event_envelope_t *env);
/* ta_kvconfig_start -- Ta kvconfig start.
 * Arguments: none.
 * Returns: nothing. */
void ta_kvconfig_start(void);

/* Compatibility wrappers used by Log / tests (blob put + AllInformResult get).
 * Arguments:
 *   key: in, const char *key
 *   src: in, const void *src
 *   n: in, size_t n
 * Returns: int. */
int ta_kv_actor_set(const char *key, const void *src, size_t n);
/* ta_kv_actor_get -- Ta kv actor get.
 * Arguments:
 *   reply_to: in, const char *reply_to
 *   key: in, const char *key
 * Returns: int. */
int ta_kv_actor_get(const char *reply_to, const char *key);

#endif
