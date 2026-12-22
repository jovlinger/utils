#include "ta_queue.h"

#include <stdio.h>
#include <string.h>

/* ta_queue_init -- Ta queue init.
 * Arguments:
 *   q: inout, ta_queue_t *q
 *   storage: inout, ta_event_envelope_t *storage
 *   capacity: in, size_t capacity
 * Returns: int. */
int ta_queue_init(ta_queue_t *q, ta_event_envelope_t *storage, size_t capacity) {
    if (q == NULL || storage == NULL || capacity < 2) {
        return -1;
    }
    memset(q, 0, sizeof(*q));
    q->slots = storage;
    q->capacity = capacity;
    if (ta_mutex_init(&q->mu) != 0) {
        return -1;
    }
    if (ta_cond_init(&q->not_empty) != 0) {
        ta_mutex_destroy(&q->mu);
        return -1;
    }
    return 0;
}

/* ta_queue_fini -- Ta queue fini.
 * Arguments:
 *   q: inout, ta_queue_t *q
 * Returns: nothing. */
void ta_queue_fini(ta_queue_t *q) {
    if (q == NULL) {
        return;
    }
    ta_cond_destroy(&q->not_empty);
    ta_mutex_destroy(&q->mu);
}

/* ta_queue_push -- Ta queue push.
 * Arguments:
 *   q: inout, ta_queue_t *q
 *   env: in, const ta_event_envelope_t *env
 * Returns: int. */
int ta_queue_push(ta_queue_t *q, const ta_event_envelope_t *env) {
    ta_event_envelope_t slot;

    if (q == NULL || env == NULL) {
        return -1;
    }
    slot = *env;
    slot.enqueue_time_ms = ta_now_ms();
    ta_mutex_lock(&q->mu);
    if (q->count >= q->capacity) {
        q->drops++;
        fprintf(stderr, "ERROR: event queue full\n");
        ta_mutex_unlock(&q->mu);
        return -1;
    }
    q->slots[q->tail] = slot;
    q->tail = (q->tail + 1) % q->capacity;
    q->count++;
    ta_cond_signal(&q->not_empty);
    ta_mutex_unlock(&q->mu);
    return 0;
}

/* ta_queue_peek_wait -- Ta queue peek wait.
 * Arguments:
 *   q: inout, ta_queue_t *q
 *   out: out, ta_event_envelope_t *out
 * Returns: nothing. */
void ta_queue_peek_wait(ta_queue_t *q, ta_event_envelope_t *out) {
    ta_mutex_lock(&q->mu);
    while (q->count == 0) {
        ta_cond_wait(&q->not_empty, &q->mu);
    }
    *out = q->slots[q->head];
    ta_mutex_unlock(&q->mu);
}

/* ta_queue_try_peek -- Ta queue try peek.
 * Arguments:
 *   q: inout, ta_queue_t *q
 *   out: out, ta_event_envelope_t *out
 * Returns: int. */
int ta_queue_try_peek(ta_queue_t *q, ta_event_envelope_t *out) {
    int rc = -1;

    if (q == NULL || out == NULL) {
        return -1;
    }
    ta_mutex_lock(&q->mu);
    if (q->count > 0) {
        *out = q->slots[q->head];
        rc = 0;
    }
    ta_mutex_unlock(&q->mu);
    return rc;
}

/* ta_queue_pop -- Ta queue pop.
 * Arguments:
 *   q: inout, ta_queue_t *q
 * Returns: nothing. */
void ta_queue_pop(ta_queue_t *q) {
    ta_mutex_lock(&q->mu);
    if (q->count > 0) {
        q->head = (q->head + 1) % q->capacity;
        q->count--;
    }
    ta_mutex_unlock(&q->mu);
}

/* ta_queue_try_peek_verb -- Ta queue try peek verb.
 * Arguments:
 *   q: inout, ta_queue_t *q
 *   out: out, ta_event_envelope_t *out
 *   match: in, ta_queue_verb_match_fn match
 *   ctx: inout, void *ctx
 * Returns: int. */
int ta_queue_try_peek_verb(ta_queue_t *q, ta_event_envelope_t *out,
                           ta_queue_verb_match_fn match, void *ctx) {
    size_t i;
    int rc = -1;

    if (q == NULL || out == NULL || match == NULL) {
        return -1;
    }
    ta_mutex_lock(&q->mu);
    for (i = 0; i < q->count; i++) {
        size_t idx = (q->head + i) % q->capacity;

        if (match(&q->slots[idx], ctx)) {
            *out = q->slots[idx];
            rc = 0;
            break;
        }
    }
    ta_mutex_unlock(&q->mu);
    return rc;
}

/* ta_queue_take_at -- Ta queue take at.
 * Arguments:
 *   q: inout, ta_queue_t *q
 *   rel: in, size_t rel
 *   out: out, ta_event_envelope_t *out
 * Returns: int. */
int ta_queue_take_at(ta_queue_t *q, size_t rel, ta_event_envelope_t *out) {
    size_t idx;
    ta_event_envelope_t tmp;

    if (q == NULL || out == NULL) {
        return -1;
    }
    ta_mutex_lock(&q->mu);
    if (rel >= q->count) {
        ta_mutex_unlock(&q->mu);
        return -1;
    }
    idx = (q->head + rel) % q->capacity;
    if (rel != 0) {
        tmp = q->slots[q->head];
        q->slots[q->head] = q->slots[idx];
        q->slots[idx] = tmp;
    }
    *out = q->slots[q->head];
    q->head = (q->head + 1) % q->capacity;
    q->count--;
    ta_mutex_unlock(&q->mu);
    return 0;
}

/* ta_queue_try_take_verb -- Ta queue try take verb.
 * Arguments:
 *   q: inout, ta_queue_t *q
 *   out: out, ta_event_envelope_t *out
 *   match: in, ta_queue_verb_match_fn match
 *   ctx: inout, void *ctx
 * Returns: int. */
int ta_queue_try_take_verb(ta_queue_t *q, ta_event_envelope_t *out,
                           ta_queue_verb_match_fn match, void *ctx) {
    size_t i;
    int rc = -1;

    if (q == NULL || out == NULL || match == NULL) {
        return -1;
    }
    ta_mutex_lock(&q->mu);
    for (i = 0; i < q->count; i++) {
        size_t idx = (q->head + i) % q->capacity;

        if (match(&q->slots[idx], ctx)) {
            if (i != 0) {
                ta_event_envelope_t tmp = q->slots[q->head];

                q->slots[q->head] = q->slots[idx];
                q->slots[idx] = tmp;
            }
            *out = q->slots[q->head];
            q->head = (q->head + 1) % q->capacity;
            q->count--;
            rc = 0;
            break;
        }
    }
    ta_mutex_unlock(&q->mu);
    return rc;
}

/* ta_shape_lock_init -- Ta shape lock init.
 * Arguments:
 *   L: inout, ta_shape_lock_t *L
 * Returns: int. */
int ta_shape_lock_init(ta_shape_lock_t *L) {
    if (L == NULL) {
        return -1;
    }
    return ta_mutex_init(&L->mu);
}

/* ta_shape_lock_fini -- Ta shape lock fini.
 * Arguments:
 *   L: inout, ta_shape_lock_t *L
 * Returns: nothing. */
void ta_shape_lock_fini(ta_shape_lock_t *L) {
    if (L != NULL) {
        ta_mutex_destroy(&L->mu);
    }
}

/* ta_shape_lock_acquire -- Ta shape lock acquire.
 * Arguments:
 *   L: inout, ta_shape_lock_t *L
 * Returns: nothing. */
void ta_shape_lock_acquire(ta_shape_lock_t *L) {
    if (L != NULL) {
        ta_mutex_lock(&L->mu);
    }
}

/* ta_shape_lock_release -- Ta shape lock release.
 * Arguments:
 *   L: inout, ta_shape_lock_t *L
 * Returns: nothing. */
void ta_shape_lock_release(ta_shape_lock_t *L) {
    if (L != NULL) {
        ta_mutex_unlock(&L->mu);
    }
}
