#pragma once

/* Volumio HTTP wire behind the Net TaskActor (ta_net_player_bind).
 * Non-blocking: start / select-poll / read / close. The Draw task (the single
 * fabric runner) must only call player_http_tick; it must never block on
 * DNS or HTTP. Boot may resolve WiFi + Volumio IP once.
 *
 * Volumio volume/toggle use GET:
 *   /api/v1/commands/?cmd=volume&volume=N
 *   /api/v1/commands/?cmd=toggle
 *
 * WIFI_SSID / WIFI_PASS come from the gitignored wifi header or build flags.
 */

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct PlayerSnapshot {
  int volume; /* 0..100, or -1 when the body had no volume */
  bool playing;
  bool have_status;
  char status[16];
  char artist[96];
  char album[96];
  char title[96];
  /* Relative (/albumart?...) or absolute http(s) URL from getState. */
  char albumart[256];
} PlayerSnapshot;

typedef enum PlayerHttpEvent {
  PLAYER_HTTP_EV_NONE = 0,
  PLAYER_HTTP_EV_GETSTATE_OK,
  PLAYER_HTTP_EV_GETSTATE_FAIL,
  PLAYER_HTTP_EV_CMD_OK,
  PLAYER_HTTP_EV_CMD_FAIL,
  PLAYER_HTTP_EV_ALBUMART_OK,
  PLAYER_HTTP_EV_ALBUMART_FAIL
} PlayerHttpEvent;

/* Connect WiFi and cache Volumio IP (blocking, boot only).
 * Arguments: none.
 * Returns: nothing. */
void player_http_boot(void);

/* player_http_configured -- Player http configured.
 * Arguments: none.
 * Returns: bool. */
bool player_http_configured(void);

/* True while a socket op is in flight.
 * Arguments: none.
 * Returns: bool. */
bool player_http_busy(void);

/* Queue or start. Latest volume wins. getState coalesces while busy.
 * Returns false only when not configured.
 * Arguments: none.
 * Returns: bool. */
bool player_http_request_getstate(void);
/* player_http_request_toggle -- Player http request toggle.
 * Arguments: none.
 * Returns: bool. */
bool player_http_request_toggle(void);
/* player_http_request_volume -- Player http request volume.
 * Arguments:
 *   volume: in, int volume
 * Returns: bool. */
bool player_http_request_volume(int volume);
/* player_http_request_albumart -- Player http request albumart.
 * Arguments:
 *   albumart: in, const char *albumart
 *   cap: in, size_t cap
 * Returns: bool. */
bool player_http_request_albumart(const char *albumart, size_t cap);

/* Zero-timeout select pump. At most one completion event per call.
 * Arguments: none.
 * Returns: PlayerHttpEvent. */
PlayerHttpEvent player_http_tick(void);

/* Valid after PLAYER_HTTP_EV_GETSTATE_OK until the next getState start.
 * Arguments: none.
 * Returns: const PlayerSnapshot *. */
const PlayerSnapshot *player_http_snapshot(void);

/* After PLAYER_HTTP_EV_ALBUMART_OK: take ownership of the JPEG buffer
 * (caller free()s).
 * Arguments:
 *   buf_out: out, uint8_t **buf_out
 *   bytes_out: out, size_t *bytes_out
 *   ms_out: out, uint32_t *ms_out
 * Returns: bool. */
bool player_http_take_albumart(uint8_t **buf_out, size_t *bytes_out,
                               uint32_t *ms_out);

#ifdef __cplusplus
}
#endif
