/* Logger TaskActor: aggregate log events; policy NVM / external / drop. */
#ifndef SPINME_TA_LOGGER_H
#define SPINME_TA_LOGGER_H

#include "ta_event.h"

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif


#define TA_LOGGER_NAME "Logger"

typedef enum {
    TA_LOG_POLICY_DROP = 0,
    TA_LOG_POLICY_NVM = 1,
    TA_LOG_POLICY_EXTERNAL = 2
} ta_log_policy_t;

/* TA_EV_LOG body is ta_log_emit_line_t. */
typedef struct ta_log_stats {
    unsigned accepted;
    unsigned dropped;
    unsigned nvm;
    unsigned external;
} ta_log_stats_t;

/* ta_logger_reset -- Ta logger reset.
 * Arguments: none.
 * Returns: nothing. */
void ta_logger_reset(void);
/* ta_logger_start -- Ta logger start.
 * Arguments: none.
 * Returns: nothing. */
void ta_logger_start(void); /* register name + queue; call from Init entry */
/* ta_logger_enqueue -- Ta logger enqueue.
 * Arguments:
 *   env: in, const ta_event_envelope_t *env
 * Returns: int. */
int ta_logger_enqueue(const ta_event_envelope_t *env);
/* ta_logger_set_policy -- Ta logger set policy.
 * Arguments:
 *   severity: in, uint8_t severity
 *   policy: in, ta_log_policy_t policy
 * Returns: nothing. */
void ta_logger_set_policy(uint8_t severity, ta_log_policy_t policy);
/* ta_logger_policy -- Ta logger policy.
 * Arguments:
 *   severity: in, uint8_t severity
 * Returns: ta_log_policy_t. */
ta_log_policy_t ta_logger_policy(uint8_t severity);
/* Drain up to max events; returns number handled.
 * Arguments:
 *   max: in, size_t max
 * Returns: size_t. */
size_t ta_logger_drain(size_t max);
/* ta_logger_stats -- Ta logger stats.
 * Arguments: none.
 * Returns: const ta_log_stats_t *. */
const ta_log_stats_t *ta_logger_stats(void);

/* Helper: build and post TA_EV_LOG via registry (or direct enqueue).
 * Arguments:
 *   session: in, ta_session_id_t session
 *   src: in, const char *src
 *   severity: in, uint8_t severity
 *   tag: in, uint8_t tag
 *   text: in, const char *text
 * Returns: int. */
int ta_logger_emit(ta_session_id_t session, const char *src, uint8_t severity,
                   uint8_t tag, const char *text);


#ifdef __cplusplus
}
#endif
#endif
