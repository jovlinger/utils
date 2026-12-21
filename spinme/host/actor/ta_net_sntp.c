#include "ta_net_sntp.h"

#include "ta_runtime_cfg.h"

static int g_started;

/* ta_net_sntp_reset -- Ta net sntp reset.
 * Arguments: none.
 * Returns: nothing. */
void ta_net_sntp_reset(void) {
    g_started = 0;
}

/* ta_net_sntp_started -- Ta net sntp started.
 * Arguments: none.
 * Returns: int. */
int ta_net_sntp_started(void) {
    return g_started;
}

#ifndef SPINME_TA_DEVICE
/* ta_net_sntp_after_wifi -- Ta net sntp after wifi.
 * Arguments: none.
 * Returns: nothing. */
void ta_net_sntp_after_wifi(void) {
    (void)ta_runtime_cfg_load(NULL);
    g_started = 1;
}
#endif
