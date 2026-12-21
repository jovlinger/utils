#include "uimk2_arena.h"

#include <stddef.h>
#include <string.h>

/* align_up -- Align up.
 * Arguments:
 *   n: in, uint32_t n
 * Returns: uint32_t. */
static uint32_t align_up(uint32_t n) {
    return (n + (UIMK2_ARENA_ALIGN - 1u)) & ~(UIMK2_ARENA_ALIGN - 1u);
}

/* uimk2_arena_init -- Uimk2 arena init.
 * Arguments:
 *   a: inout, uimk2_arena *a
 *   buf: inout, void *buf
 *   cap: in, uint32_t cap
 * Returns: nothing. */
void uimk2_arena_init(uimk2_arena *a, void *buf, uint32_t cap) {
    a->base = (uint8_t *)buf;
    a->cap = cap & ~(UIMK2_ARENA_ALIGN - 1u);
    a->top = 0;
    a->static_top = 0;
    a->album_mark = 0;
    a->song_mark = 0;
    a->pinned_top = 0;
    a->sealed = false;
}

/* uimk2_arena_alloc -- Uimk2 arena alloc.
 * Arguments:
 *   a: inout, uimk2_arena *a
 *   n: in, uint32_t n
 * Returns: void *. */
void *uimk2_arena_alloc(uimk2_arena *a, uint32_t n) {
    uint32_t need;
    void *p;
    if (n > a->cap) {
        return NULL;
    }
    need = align_up(n);
    if (need > a->cap - a->top) {
        return NULL;
    }
    p = a->base + a->top;
    a->top += need;
    return p;
}

/* uimk2_arena_alloc_pinned -- Uimk2 arena alloc pinned.
 * Arguments:
 *   a: inout, uimk2_arena *a
 *   n: in, uint32_t n
 * Returns: void *. */
void *uimk2_arena_alloc_pinned(uimk2_arena *a, uint32_t n) {
    void *p = uimk2_arena_alloc(a, n);
    if (p != NULL && a->sealed) {
        a->pinned_top = a->top;
    }
    return p;
}

/* uimk2_arena_seal -- Uimk2 arena seal.
 * Arguments:
 *   a: inout, uimk2_arena *a
 * Returns: nothing. */
void uimk2_arena_seal(uimk2_arena *a) {
    if (a->sealed) {
        return;
    }
    a->static_top = a->top;
    a->album_mark = a->top;
    a->song_mark = a->top;
    a->sealed = true;
}

/* uimk2_arena_mark_song -- Uimk2 arena mark song.
 * Arguments:
 *   a: inout, uimk2_arena *a
 * Returns: nothing. */
void uimk2_arena_mark_song(uimk2_arena *a) {
    a->song_mark = a->top;
}

/* uimk2_arena_rewind -- Uimk2 arena rewind.
 * Arguments:
 *   a: inout, uimk2_arena *a
 *   mark: in, uint32_t mark
 * Returns: bool. */
bool uimk2_arena_rewind(uimk2_arena *a, uint32_t mark) {
    if (!a->sealed) {
        return false;
    }
    if (mark != a->static_top && mark != a->album_mark && mark != a->song_mark) {
        return false;
    }
    if (mark > a->top || a->pinned_top > mark) {
        return false;
    }
    a->top = mark;
    return true;
}

/* uimk2_arena_reset -- Uimk2 arena reset.
 * Arguments:
 *   a: inout, uimk2_arena *a
 * Returns: nothing. */
void uimk2_arena_reset(uimk2_arena *a) {
    a->top = a->static_top;
    a->album_mark = a->static_top;
    a->song_mark = a->static_top;
    a->pinned_top = 0;
}

/* uimk2_arena_off -- Uimk2 arena off.
 * Arguments:
 *   a: in, const uimk2_arena *a
 *   p: in, const void *p
 * Returns: uint32_t. */
uint32_t uimk2_arena_off(const uimk2_arena *a, const void *p) {
    return (uint32_t)((const uint8_t *)p - a->base);
}

/* ---- dynamic text stack ------------------------------------------------
 * Arguments:
 *   t: inout, uimk2_track_text *t
 *   a: inout, uimk2_arena *a
 * Returns: nothing. */

void uimk2_track_text_init(uimk2_track_text *t, uimk2_arena *a) {
    t->a = a;
    t->artist = NULL;
    t->album = NULL;
    t->title = NULL;
    t->resets = 0;
}

/* copy_line -- Copy line.
 * Arguments:
 *   a: inout, uimk2_arena *a
 *   s: in, const char *s
 * Returns: char *. */
static char *copy_line(uimk2_arena *a, const char *s) {
    size_t len = strlen(s);
    char *p;
    if (len >= UINT32_MAX) {
        return NULL;
    }
    p = (char *)uimk2_arena_alloc(a, (uint32_t)len + 1u);
    if (p != NULL) {
        memcpy(p, s, len + 1u);
    }
    return p;
}

/* same -- Same.
 * Arguments:
 *   cur: in, const char *cur
 *   s: in, const char *s
 * Returns: bool. */
static bool same(const char *cur, const char *s) {
    return cur != NULL && strcmp(cur, s) == 0;
}

/* build_album -- Build album.
 * Arguments:
 *   t: inout, uimk2_track_text *t
 *   artist: in, const char *artist
 *   album: in, const char *album
 * Returns: bool. */
static bool build_album(uimk2_track_text *t, const char *artist,
                        const char *album) {
    t->artist = copy_line(t->a, artist);
    if (t->artist == NULL) {
        return false;
    }
    t->album = copy_line(t->a, album);
    if (t->album == NULL) {
        return false;
    }
    uimk2_arena_mark_song(t->a);
    return true;
}

/* build_title -- Build title.
 * Arguments:
 *   t: inout, uimk2_track_text *t
 *   title: in, const char *title
 * Returns: bool. */
static bool build_title(uimk2_track_text *t, const char *title) {
    t->title = copy_line(t->a, title);
    return t->title != NULL;
}

/* Reset to static_top and rebuild album then song from the inputs.
 * Arguments:
 *   t: inout, uimk2_track_text *t
 *   artist: in, const char *artist
 *   album: in, const char *album
 *   title: in, const char *title
 * Returns: uimk2_tt_result. */
static uimk2_tt_result rebuild_after_reset(uimk2_track_text *t,
                                           const char *artist,
                                           const char *album,
                                           const char *title) {
    uimk2_arena_reset(t->a);
    t->resets++;
    if (!build_album(t, artist, album) || !build_title(t, title)) {
        uimk2_arena_reset(t->a);
        t->artist = NULL;
        t->album = NULL;
        t->title = NULL;
        return UIMK2_TT_FAIL;
    }
    return UIMK2_TT_ALBUM;
}

/* uimk2_track_text_set -- Uimk2 track text set.
 * Arguments:
 *   t: inout, uimk2_track_text *t
 *   artist: in, const char *artist
 *   album: in, const char *album
 *   title: in, const char *title
 * Returns: uimk2_tt_result. */
uimk2_tt_result uimk2_track_text_set(uimk2_track_text *t, const char *artist,
                                     const char *album, const char *title) {
    uimk2_arena *a = t->a;
    bool album_same = same(t->artist, artist) && same(t->album, album);

    if (album_same && same(t->title, title)) {
        return UIMK2_TT_SAME;
    }
    if (album_same) {
        (void)uimk2_arena_rewind(a, a->song_mark);
        if (!build_title(t, title)) {
            return rebuild_after_reset(t, artist, album, title);
        }
        return UIMK2_TT_TITLE;
    }
    (void)uimk2_arena_rewind(a, a->album_mark);
    if (!build_album(t, artist, album) || !build_title(t, title)) {
        return rebuild_after_reset(t, artist, album, title);
    }
    return UIMK2_TT_ALBUM;
}
