/* pack66 word for generated IR compilation units.
 *
 * Host compile (-DSPINME_IR_HOST) uses ta_uilayout.h (C authority).
 * Standalone Python-emitter compile uses a local uint32_t typedef.
 */
#ifndef SPINME_IR_PACK66_H
#define SPINME_IR_PACK66_H

#include <stdint.h>

#ifdef SPINME_IR_HOST
#include "ta_uilayout.h"
#else
typedef uint32_t ta_pack66_t;
#endif

#endif /* SPINME_IR_PACK66_H */
