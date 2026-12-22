"""Application UI composition (layer 3).

May refer to library shape classes and packed glyph objects. Must not
collapse into the library module the way ta_draw_glass.c mixes engine
and Volumio chrome.
"""

from .follow import (
    DEVICE_METRICS,
    EXAMPLE_METRICS,
    FollowChrome,
    FollowMetrics,
    TA_FOLLOW_N,
)
from .title import TitleCompose, TitleRecolorNest

__all__ = [
    "DEVICE_METRICS",
    "EXAMPLE_METRICS",
    "FollowChrome",
    "FollowMetrics",
    "TA_FOLLOW_N",
    "TitleCompose",
    "TitleRecolorNest",
]
