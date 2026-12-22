#include "ta_net_events.h"

#include "ta_kv.h"
#include "ta_net_backend.h"
#include "ta_net_http_event.h"
#include "ta_registry.h"
#include "ta_sched_events.h"
#if !defined(SPINME_TA_DEVICE)
#include "ta_syslog_host.h"
#endif

#include <stdio.h>
#include <string.h>

static ta_net_stats_t g_stats;
static const ta_net_backend_t *g_backend;

/* Pending completion targets (one in flight per class for now). */
static char g_poll_reply[TA_NAME_MAX];
static ta_session_id_t g_poll_session;
static char g_set_reply[TA_NAME_MAX];
static ta_session_id_t g_set_session;
static char g_art_reply[TA_NAME_MAX];
static ta_session_id_t g_art_session;

/* ta_net_reset -- Ta net reset.
 * Arguments: none.
 * Returns: nothing. */
void ta_net_reset(void) {
    memset(&g_stats, 0, sizeof(g_stats));
    g_backend = NULL;
    g_poll_reply[0] = '\0';
    g_set_reply[0] = '\0';
    g_art_reply[0] = '\0';
}

/* ta_net_set_backend -- Ta net set backend.
 * Arguments:
 *   backend: in, const ta_net_backend_t *backend
 * Returns: nothing. */
void ta_net_set_backend(const ta_net_backend_t *backend) {
    g_backend = backend;
}

/* ta_net_stats -- Ta net stats.
 * Arguments: none.
 * Returns: const ta_net_stats_t *. */
const ta_net_stats_t *ta_net_stats(void) {
    return &g_stats;
}

/* remember -- Remember.
 * Arguments:
 *   dst: inout, char *dst
 *   sess: inout, ta_session_id_t *sess
 *   reply_to: in, const char *reply_to
 *   session: in, ta_session_id_t session
 * Returns: nothing. */
static void remember(char *dst, ta_session_id_t *sess, const char *reply_to,
                     ta_session_id_t session) {
    if (reply_to != NULL && reply_to[0] != '\0') {
        memcpy(dst, reply_to, TA_NAME_MAX);
    } else {
        dst[0] = '\0';
    }
    *sess = session;
}

/* post_done -- Post done.
 * Arguments:
 *   reply_to: in, const char *reply_to
 *   session: in, ta_session_id_t session
 *   done_type: in, ta_event_type_t done_type
 *   status: in, const ta_coord_inform_playerstate_t *status
 * Returns: nothing. */
static void post_done(const char *reply_to, ta_session_id_t session,
                      ta_event_type_t done_type,
                      const ta_coord_inform_playerstate_t *status) {
    ta_event_envelope_t reply;

    if (reply_to == NULL || reply_to[0] == '\0') {
        return;
    }
    ta_env_clear(&reply);
    reply.event.type = done_type;
    reply.session_id = session;
    (void)ta_env_set_src(&reply, TA_NET_NAME);
    if (done_type == TA_EV_NET_POLL_DONE) {
        if (status != NULL) {
            reply.event.u.coord_inform_playerstate = *status;
        } else {
            /* No snapshot: leave volume/playing unknown (0xFF), not 0. */
            reply.event.u.coord_inform_playerstate.volume =
                TA_NET_STATUS_UNKNOWN;
            reply.event.u.coord_inform_playerstate.playing =
                TA_NET_STATUS_UNKNOWN;
        }
    }
    if (ta_registry_post(reply_to, &reply) == 0) {
        g_stats.replies_posted++;
    }
}

/* maybe_reply_immediate -- Maybe reply immediate.
 * Arguments:
 *   reply_to: in, const char *reply_to
 *   session: in, ta_session_id_t session
 *   done: in, ta_event_type_t done
 * Returns: nothing. */
static void maybe_reply_immediate(const char *reply_to, ta_session_id_t session,
                                  ta_event_type_t done) {
    post_done(reply_to, session, done, NULL);
}

/* Take the pending slot, clear it, then post: the DONE handler may issue a
 * new request of the same class synchronously (MPD coalesced volume), and
 * that new reply_to must survive this completion.
 * Arguments:
 *   reply: inout, char *reply
 *   session: inout, ta_session_id_t *session
 *   done_type: in, ta_event_type_t done_type
 *   status: in, const ta_coord_inform_playerstate_t *status
 * Returns: nothing. */
static void complete_slot(char *reply, ta_session_id_t *session,
                          ta_event_type_t done_type,
                          const ta_coord_inform_playerstate_t *status) {
    char to[TA_NAME_MAX];
    ta_session_id_t sess = *session;

    memcpy(to, reply, TA_NAME_MAX);
    reply[0] = '\0';
    post_done(to, sess, done_type, status);
}

/* ta_net_backend_complete_ex -- Ta net backend complete ex.
 * Arguments:
 *   kind: in, int kind
 *   payload: in, const uint8_t *payload
 *   len: in, size_t len
 * Returns: nothing. */
void ta_net_backend_complete_ex(int kind, const uint8_t *payload, size_t len) {
    ta_coord_inform_playerstate_t status;
    const ta_coord_inform_playerstate_t *st = NULL;

    memset(&status, 0, sizeof(status));
    if (payload != NULL && len >= TA_NET_STATUS_LEN) {
        status.volume = payload[TA_NET_STATUS_VOLUME];
        status.playing = payload[TA_NET_STATUS_PLAYING];
        st = &status;
    }
    switch (kind) {
    case 1: /* poll ok */
    case 2: /* poll fail -- still DONE so Controllers unblock */
        complete_slot(g_poll_reply, &g_poll_session, TA_EV_NET_POLL_DONE, st);
        break;
    case 3:
    case 4:
        complete_slot(g_set_reply, &g_set_session, TA_EV_NET_SET_DONE, NULL);
        break;
    case 5:
    case 6:
        complete_slot(g_art_reply, &g_art_session, TA_EV_NET_ALBUMART_DONE,
                      NULL);
        break;
    default:
        break;
    }
}

/* ta_net_backend_complete -- Ta net backend complete.
 * Arguments:
 *   kind: in, int kind
 * Returns: nothing. */
void ta_net_backend_complete(int kind) {
    ta_net_backend_complete_ex(kind, NULL, 0);
}

/* ta_net_handle -- Ta net handle.
 * Arguments:
 *   env: in, const ta_event_envelope_t *env
 * Returns: int. */
int ta_net_handle(const ta_event_envelope_t *env) {
    if (env == NULL) {
        return -1;
    }
    switch (env->event.type) {
    case TA_EV_NET_SET_DIALECT:
        g_stats.set_dialect++;
        g_stats.handled++;
        return 0;
    case TA_EV_NET_POLL:
        g_stats.poll++;
        g_stats.handled++;
        if (g_backend == NULL || g_backend->request_poll == NULL) {
            maybe_reply_immediate(env->event.u.net_poll_playerstate.reply_to,
                                  env->session_id, TA_EV_NET_POLL_DONE);
            return 0;
        }
        remember(g_poll_reply, &g_poll_session,
                 env->event.u.net_poll_playerstate.reply_to, env->session_id);
        if (g_backend->request_poll() != 0) {
            complete_slot(g_poll_reply, &g_poll_session, TA_EV_NET_POLL_DONE,
                          NULL);
        }
        return 0;
    case TA_EV_NET_SET:
        g_stats.set++;
        g_stats.handled++;
        if (g_backend == NULL) {
            maybe_reply_immediate(env->event.u.net_set.reply_to, env->session_id,
                                  TA_EV_NET_SET_DONE);
            return 0;
        }
        remember(g_set_reply, &g_set_session, env->event.u.net_set.reply_to,
                 env->session_id);
        {
            int rc = -1;
            uint8_t op = env->event.u.net_set.op;

            if (op == TA_NET_SET_OP_TOGGLE) {
                if (g_backend->request_toggle != NULL) {
                    rc = g_backend->request_toggle();
                }
            } else if (g_backend->request_volume != NULL) {
                rc = g_backend->request_volume((int)env->event.u.net_set.volume);
            }
            if (rc != 0) {
                complete_slot(g_set_reply, &g_set_session, TA_EV_NET_SET_DONE,
                              NULL);
            }
        }
        return 0;
    case TA_EV_NET_ALBUMART:
        g_stats.albumart++;
        g_stats.handled++;
        if (g_backend == NULL || g_backend->request_albumart == NULL) {
            maybe_reply_immediate(env->event.u.net_fetch_albumart.reply_to,
                                  env->session_id, TA_EV_NET_ALBUMART_DONE);
            return 0;
        }
        remember(g_art_reply, &g_art_session,
                 env->event.u.net_fetch_albumart.reply_to, env->session_id);
        if (g_backend->request_albumart(env->event.u.net_fetch_albumart.path,
                                        512u * 1024u) != 0) {
            complete_slot(g_art_reply, &g_art_session, TA_EV_NET_ALBUMART_DONE,
                          NULL);
        }
        return 0;
    case TA_EV_NET_LOG_DRAIN: {
        ta_event_envelope_t ack;
        const ta_net_log_drain_t *drain;
        int send_rc = 0;

        g_stats.handled++;
        drain = &env->event.u.net_log_drain;
#if !defined(SPINME_TA_DEVICE)
        {
            char url[128];
            size_t ulen = 0;

            if (ta_kv_get(TA_KV_KEY_LOGTARGET, url, sizeof(url), &ulen) !=
                    TA_KV_OK &&
                ta_kv_get(TA_KV_KEY_LOG_URL, url, sizeof(url), &ulen) !=
                    TA_KV_OK) {
                snprintf(url, sizeof(url), "udp://qnap.local:514");
                ulen = strlen(url);
            }
            if (ulen >= sizeof(url)) {
                ulen = sizeof(url) - 1;
            }
            url[ulen] = '\0';
            if (drain->n > 0) {
                send_rc = ta_syslog_send_bytes(url, drain->bytes,
                                               (size_t)drain->n);
            }
        }
#endif
        ta_env_clear(&ack);
        (void)ta_env_set_src(&ack, TA_NET_NAME);
        ack.session_id = env->session_id;
        ack.event.type = TA_EV_NET_LOG_DRAIN_ACK;
        ack.event.u.net_log_drain_ack.status = send_rc == 0 ? 0 : 1;
        ack.event.u.net_log_drain_ack.max_seq = drain->max_seq;
        (void)ta_registry_post("Log", &ack);
        return 0;
    }
    case TA_EV_ALL_PERFORM_INIT:
        g_stats.handled++;
        ta_net_mdns_set_name(TA_NET_MDNS_HOSTNAME);
        (void)ta_net_mdns_advertise();
        (void)ta_sched_arm_periodic(TA_NET_NAME, env->session_id,
                                    TA_NET_MDNS_PERIOD_MS,
                                    TA_EV_NET_MDNS_ADVERTISE);
        return 0;
    case TA_EV_NET_MDNS_ADVERTISE:
        g_stats.handled++;
        return ta_net_mdns_advertise();
    case TA_EV_DEBUG_STATUS: {
        char line[64];

        g_stats.handled++;
        snprintf(line, sizeof(line), "mdns=%u", ta_net_mdns_advertise_count());
        return ta_debug_status_reply(env, TA_NET_NAME, line);
    }
    case TA_EV_LIST_EVENTS:
        g_stats.handled++;
        return ta_list_events_offer(
            env,
            "list_events,debug_status,netmdnsadvertise,allperforminit");
    default:
        g_stats.unknown++;
        return -1;
    }
}

/* ta_net_enqueue -- Ta net enqueue.
 * Arguments:
 *   env: in, const ta_event_envelope_t *env
 * Returns: int. */
int ta_net_enqueue(const ta_event_envelope_t *env) {
    return ta_net_handle(env);
}

/* ta_net_start -- Ta net start.
 * Arguments: none.
 * Returns: nothing. */
void ta_net_start(void) {
    (void)ta_registry_register(TA_NET_NAME, ta_net_enqueue);
}
