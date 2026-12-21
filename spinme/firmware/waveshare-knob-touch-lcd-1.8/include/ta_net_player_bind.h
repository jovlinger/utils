#ifndef SPINME_TA_NET_PLAYER_BIND_H
#define SPINME_TA_NET_PLAYER_BIND_H

#ifdef __cplusplus
extern "C" {
#endif

/* ta_net_bind_player_http -- Ta net bind player http.
 * Arguments: none.
 * Returns: nothing. */
void ta_net_bind_player_http(void);
/* ta_net_on_player_http_event -- Ta net on player http event.
 * Arguments:
 *   player_http_event: in, int player_http_event
 * Returns: nothing. */
void ta_net_on_player_http_event(int player_http_event);

#ifdef __cplusplus
}
#endif

#endif
