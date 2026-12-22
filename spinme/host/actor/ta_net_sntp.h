/* Net-owned SNTP: call after WiFi is up. Host stub records the request. */
#ifndef SPINME_TA_NET_SNTP_H
#define SPINME_TA_NET_SNTP_H

#ifdef __cplusplus
extern "C" {
#endif

/* ta_net_sntp_after_wifi -- Ta net sntp after wifi.
 * Arguments: none.
 * Returns: nothing. */
void ta_net_sntp_after_wifi(void);
/* Host tests: 1 after a successful after_wifi call.
 * Arguments: none.
 * Returns: int. */
int ta_net_sntp_started(void);
/* ta_net_sntp_reset -- Ta net sntp reset.
 * Arguments: none.
 * Returns: nothing. */
void ta_net_sntp_reset(void);

#ifdef __cplusplus
}
#endif

#endif
