/* Portable mutex / cond for host (pthread) and device (FreeRTOS). */
#ifndef SPINME_TA_SYNC_H
#define SPINME_TA_SYNC_H

#ifdef __cplusplus
extern "C" {
#endif


#ifdef SPINME_TA_DEVICE
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"

typedef SemaphoreHandle_t ta_mutex_t;
typedef SemaphoreHandle_t ta_cond_t;

/* ta_mutex_init -- Ta mutex init.
 * Arguments:
 *   m: inout, ta_mutex_t *m
 * Returns: int. */
static inline int ta_mutex_init(ta_mutex_t *m) {
    if (m == NULL) {
        return -1;
    }
    *m = xSemaphoreCreateMutex();
    return *m != NULL ? 0 : -1;
}

/* ta_mutex_destroy -- Ta mutex destroy.
 * Arguments:
 *   m: inout, ta_mutex_t *m
 * Returns: nothing. */
static inline void ta_mutex_destroy(ta_mutex_t *m) {
    if (m != NULL && *m != NULL) {
        vSemaphoreDelete(*m);
        *m = NULL;
    }
}

/* ta_mutex_lock -- Ta mutex lock.
 * Arguments:
 *   m: inout, ta_mutex_t *m
 * Returns: nothing. */
static inline void ta_mutex_lock(ta_mutex_t *m) {
    (void)xSemaphoreTake(*m, portMAX_DELAY);
}

/* ta_mutex_unlock -- Ta mutex unlock.
 * Arguments:
 *   m: inout, ta_mutex_t *m
 * Returns: nothing. */
static inline void ta_mutex_unlock(ta_mutex_t *m) {
    (void)xSemaphoreGive(*m);
}

/* ta_cond_init -- Ta cond init.
 * Arguments:
 *   c: inout, ta_cond_t *c
 * Returns: int. */
static inline int ta_cond_init(ta_cond_t *c) {
    if (c == NULL) {
        return -1;
    }
    /* Counting semaphore used as wake signal (binary). */
    *c = xSemaphoreCreateBinary();
    return *c != NULL ? 0 : -1;
}

/* ta_cond_destroy -- Ta cond destroy.
 * Arguments:
 *   c: inout, ta_cond_t *c
 * Returns: nothing. */
static inline void ta_cond_destroy(ta_cond_t *c) {
    if (c != NULL && *c != NULL) {
        vSemaphoreDelete(*c);
        *c = NULL;
    }
}

/* ta_cond_signal -- Ta cond signal.
 * Arguments:
 *   c: inout, ta_cond_t *c
 * Returns: nothing. */
static inline void ta_cond_signal(ta_cond_t *c) {
    (void)xSemaphoreGive(*c);
}

/* Wait while holding mutex: unlock, block on cond, re-lock.
 * Arguments:
 *   c: inout, ta_cond_t *c
 *   m: inout, ta_mutex_t *m
 * Returns: nothing. */
static inline void ta_cond_wait(ta_cond_t *c, ta_mutex_t *m) {
    ta_mutex_unlock(m);
    (void)xSemaphoreTake(*c, portMAX_DELAY);
    ta_mutex_lock(m);
}

#else /* host */

#include <pthread.h>

typedef pthread_mutex_t ta_mutex_t;
typedef pthread_cond_t ta_cond_t;

/* ta_mutex_init -- Ta mutex init.
 * Arguments:
 *   m: inout, ta_mutex_t *m
 * Returns: int. */
static inline int ta_mutex_init(ta_mutex_t *m) {
    return pthread_mutex_init(m, NULL) == 0 ? 0 : -1;
}

/* ta_mutex_destroy -- Ta mutex destroy.
 * Arguments:
 *   m: inout, ta_mutex_t *m
 * Returns: nothing. */
static inline void ta_mutex_destroy(ta_mutex_t *m) {
    (void)pthread_mutex_destroy(m);
}

/* ta_mutex_lock -- Ta mutex lock.
 * Arguments:
 *   m: inout, ta_mutex_t *m
 * Returns: nothing. */
static inline void ta_mutex_lock(ta_mutex_t *m) {
    (void)pthread_mutex_lock(m);
}

/* ta_mutex_unlock -- Ta mutex unlock.
 * Arguments:
 *   m: inout, ta_mutex_t *m
 * Returns: nothing. */
static inline void ta_mutex_unlock(ta_mutex_t *m) {
    (void)pthread_mutex_unlock(m);
}

/* ta_cond_init -- Ta cond init.
 * Arguments:
 *   c: inout, ta_cond_t *c
 * Returns: int. */
static inline int ta_cond_init(ta_cond_t *c) {
    return pthread_cond_init(c, NULL) == 0 ? 0 : -1;
}

/* ta_cond_destroy -- Ta cond destroy.
 * Arguments:
 *   c: inout, ta_cond_t *c
 * Returns: nothing. */
static inline void ta_cond_destroy(ta_cond_t *c) {
    (void)pthread_cond_destroy(c);
}

/* ta_cond_signal -- Ta cond signal.
 * Arguments:
 *   c: inout, ta_cond_t *c
 * Returns: nothing. */
static inline void ta_cond_signal(ta_cond_t *c) {
    (void)pthread_cond_signal(c);
}

/* ta_cond_wait -- Ta cond wait.
 * Arguments:
 *   c: inout, ta_cond_t *c
 *   m: inout, ta_mutex_t *m
 * Returns: nothing. */
static inline void ta_cond_wait(ta_cond_t *c, ta_mutex_t *m) {
    (void)pthread_cond_wait(c, m);
}

#endif /* SPINME_TA_DEVICE */


#ifdef __cplusplus
}
#endif
#endif
