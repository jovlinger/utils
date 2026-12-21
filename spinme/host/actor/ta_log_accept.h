/* Log accept path: sample into a bounded buffer, dump on full or cadence. */
#ifndef SPINME_TA_LOG_ACCEPT_H
#define SPINME_TA_LOG_ACCEPT_H

#include "ta_event.h"

#include <stddef.h>
#include <stdint.h>

#define TA_LOG_MSG_MAX 64
#define TA_LOG_ACCEPT_BYTES_MAX (128u * 1024u)
#define TA_LOG_ACCEPT_DEFAULT_CAP 8u
#define TA_LOG_BUFFER_KB_DEFAULT 1u
#define TA_LOG_BUFFER_KB_MAX 128u
#define TA_LOG_CADENCE_S_DEFAULT 300u

typedef struct ta_log_accept_event {
    uint32_t emit_time_ms;
    char message[TA_LOG_MSG_MAX];
} ta_log_accept_event_t;

#define TA_LOG_ACCEPT_MAX_EVENTS                                               \
    (TA_LOG_ACCEPT_BYTES_MAX / sizeof(ta_log_accept_event_t))

/* Compat aliases used by older tests. */
#define TA_LOG_ACCEPT_CAP TA_LOG_ACCEPT_DEFAULT_CAP
#define TA_LOG_EMPTY_DUE_MS ((TA_LOG_CADENCE_S_DEFAULT * 1000u) - 30000u)

/* ta_log_accept_reset -- Reset the Log actor acceptance state.
 * Arguments: none.
 * Returns: nothing. */
void ta_log_accept_reset(void);
/* ta_log_set_buffer_kb -- Ta log set buffer kb.
 * Arguments:
 *   kb: in, uint16_t kb
 * Returns: nothing. */
void ta_log_set_buffer_kb(uint16_t kb);
/* ta_log_buffer_cap -- Ta log buffer cap.
 * Arguments: none.
 * Returns: size_t. */
size_t ta_log_buffer_cap(void);
/* ta_log_set_cadence_s -- Ta log set cadence s.
 * Arguments:
 *   seconds: in, uint32_t seconds
 * Returns: nothing. */
void ta_log_set_cadence_s(uint32_t seconds);
/* ta_log_cadence_s -- Ta log cadence s.
 * Arguments: none.
 * Returns: uint32_t. */
uint32_t ta_log_cadence_s(void);

/* ta_log_accept -- Ta log accept.
 * Arguments:
 *   emit_time_ms: in, uint32_t emit_time_ms
 *   message: in, const char *message
 * Returns: int. */
int ta_log_accept(uint32_t emit_time_ms, const char *message);
/* Same as ta_log_accept but routes by ESP-IDF-style severity into rings.
 * Arguments:
 *   level: in, uint8_t level
 *   emit_time_ms: in, uint32_t emit_time_ms
 *   message: in, const char *message
 * Returns: int. */
int ta_log_accept_level(uint8_t level, uint32_t emit_time_ms,
                        const char *message);
/* ta_log_accept_count -- Ta log accept count.
 * Arguments: none.
 * Returns: size_t. */
size_t ta_log_accept_count(void);
/* ta_log_accept_at -- Ta log accept at.
 * Arguments:
 *   index: in, size_t index
 * Returns: const ta_log_accept_event_t *. */
const ta_log_accept_event_t *ta_log_accept_at(size_t index);
/* ta_log_accept_rejected -- Ta log accept rejected.
 * Arguments: none.
 * Returns: unsigned. */
unsigned ta_log_accept_rejected(void);

typedef int (*ta_log_send_fn)(const char *url, const ta_log_accept_event_t *rows,
                             size_t n, void *ud);

/* ta_log_set_sender -- Ta log set sender.
 * Arguments:
 *   fn: in, ta_log_send_fn fn
 *   ud: inout, void *ud
 * Returns: nothing. */
void ta_log_set_sender(ta_log_send_fn fn, void *ud);
/* ta_log_set_url -- Ta log set url.
 * Arguments:
 *   url: in, const char *url
 * Returns: nothing. */
void ta_log_set_url(const char *url);
/* ta_log_url -- Ta log url.
 * Arguments: none.
 * Returns: const char *. */
const char *ta_log_url(void);

/* ta_log_dump -- Ta log dump.
 * Arguments:
 *   now_ms: in, uint32_t now_ms
 * Returns: int. */
int ta_log_dump(uint32_t now_ms);
/* ta_log_on_empty_tick -- Ta log on empty tick.
 * Arguments:
 *   now_ms: in, uint32_t now_ms
 * Returns: int. */
int ta_log_on_empty_tick(uint32_t now_ms);
/* ta_log_last_empty_ms -- Ta log last empty ms.
 * Arguments: none.
 * Returns: uint32_t. */
uint32_t ta_log_last_empty_ms(void);

/* ta_log_apply_kv_settings -- Ta log apply kv settings.
 * Arguments: none.
 * Returns: nothing. */
void ta_log_apply_kv_settings(void);
/* ta_log_handle_envelope -- Ta log handle envelope.
 * Arguments:
 *   env: in, const ta_event_envelope_t *env
 * Returns: int. */
int ta_log_handle_envelope(const ta_event_envelope_t *env);
/* Register canonical lowercase actor name "log".
 * Arguments: none.
 * Returns: nothing. */
void ta_log_start(void);

/* ta_log_format_syslog -- Ta log format syslog.
 * Arguments:
 *   dst: inout, char *dst
 *   cap: in, size_t cap
 *   emit_time_ms: in, uint32_t emit_time_ms
 *   message: in, const char *message
 * Returns: size_t. */
size_t ta_log_format_syslog(char *dst, size_t cap, uint32_t emit_time_ms,
                            const char *message);

#endif
