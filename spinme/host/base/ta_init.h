/* Init TaskActor: starts a static entry list (host stub). */
#ifndef SPINME_TA_INIT_H
#define SPINME_TA_INIT_H

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif


typedef void (*ta_entry_fn)(void);

/* ta_init_reset -- Ta init reset.
 * Arguments: none.
 * Returns: nothing. */
void ta_init_reset(void);
/* Append name+start; returns -1 if full or bad args.
 * Arguments:
 *   name: in, const char *name
 *   start: in, ta_entry_fn start
 * Returns: int. */
int ta_init_add_entry(const char *name, ta_entry_fn start);
/* Call each start() in order (actors register themselves).
 * Arguments: none.
 * Returns: nothing. */
void ta_init_run_entries(void);
/* ta_init_entry_count -- Ta init entry count.
 * Arguments: none.
 * Returns: size_t. */
size_t ta_init_entry_count(void);


#ifdef __cplusplus
}
#endif
#endif
