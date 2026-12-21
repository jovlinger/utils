#include "ta_input_isr.h"

#include <string.h>

/* Classic quadrature: valid single-bit transitions.
 * Arguments:
 *   prev_ab: in, uint8_t prev_ab
 *   cur_ab: in, uint8_t cur_ab
 * Returns: int. */
int ta_encoder_gray_step(uint8_t prev_ab, uint8_t cur_ab) {
    static const int8_t table[4][4] = {
        /* to:  0   1   2   3 */
        /*0*/ {0, 1, -1, 0},
        /*1*/ {-1, 0, 0, 1},
        /*2*/ {1, 0, 0, -1},
        /*3*/ {0, -1, 1, 0},
    };
    prev_ab &= 3u;
    cur_ab &= 3u;
    return (int)table[prev_ab][cur_ab];
}

/* ta_encoder_velocity_steps -- Ta encoder velocity steps.
 * Arguments:
 *   delta_us: in, uint32_t delta_us
 *   max_step: in, int max_step
 * Returns: int. */
int ta_encoder_velocity_steps(uint32_t delta_us, int max_step) {
    int step;

    if (max_step < 1) {
        max_step = 1;
    }
    if (delta_us == 0 || delta_us > 200000u) {
        return 1;
    }
    /* Map ~200ms -> 1, ~10ms -> max_step. */
    if (delta_us >= 100000u) {
        return 1;
    }
    step = (int)(100000u / delta_us);
    if (step < 1) {
        step = 1;
    }
    if (step > max_step) {
        step = max_step;
    }
    return step;
}

/* ISR-context envelope fill: byte loops only, no flash-resident helpers.
 * Arguments:
 *   env: inout, ta_event_envelope_t *env
 *   type: in, ta_event_type_t type
 * Returns: void TA_ISR_ATTR. */
static void TA_ISR_ATTR isr_event_init(ta_event_envelope_t *env,
                                       ta_event_type_t type) {
    uint8_t *p = (uint8_t *)(void *)env;
    size_t i;

    for (i = 0; i < sizeof(*env); i++) {
        p[i] = 0;
    }
    env->event.type = type;
    env->src[0] = 'I';
    env->src[1] = 'S';
    env->src[2] = 'R';
    env->src[3] = '\0';
}

/* ta_isr_post_touch -- Ta isr post touch.
 * Arguments:
 *   mail: inout, ta_isr_mail_t *mail
 *   x: in, uint16_t x
 *   y: in, uint16_t y
 * Returns: int TA_ISR_ATTR. */
int TA_ISR_ATTR ta_isr_post_touch(ta_isr_mail_t *mail, uint16_t x,
                                  uint16_t y) {
    ta_event_envelope_t env;

    isr_event_init(&env, TA_EV_ISR_TOUCH);
    env.event.u.isr_touch.x = x;
    env.event.u.isr_touch.y = y;
    return ta_isr_mail_push_from_isr(mail, &env);
}

/* ta_isr_post_rotary -- Ta isr post rotary.
 * Arguments:
 *   mail: inout, ta_isr_mail_t *mail
 *   steps: in, int8_t steps
 *   vel_q8: in, uint8_t vel_q8
 * Returns: int TA_ISR_ATTR. */
int TA_ISR_ATTR ta_isr_post_rotary(ta_isr_mail_t *mail, int8_t steps,
                                   uint8_t vel_q8) {
    ta_event_envelope_t env;

    isr_event_init(&env, TA_EV_ISR_ROTARY);
    env.event.u.isr_rotary.steps = steps;
    env.event.u.isr_rotary.vel_q8 = vel_q8;
    return ta_isr_mail_push_from_isr(mail, &env);
}
