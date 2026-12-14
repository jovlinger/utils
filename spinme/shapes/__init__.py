"""Python IR for spinme shapes: classes emit isomorphic C (zero runtime).

Library layer (this package) stays separate from application UI. Iteration 1
exemplar is ViewportShape. Live objects are 10-bit idx table slots
(TA_SHAPE_MAX = TA_SD_SLOTS = 1024), not PyObjects.
"""

from .constants import (
    TA_SD_SLOTS,
    TA_SHAPE_MAX,
    TA_SHAPE_TAG_VIEWPORT,
)
from .shape import Shape
from .viewport import ViewportMotion, ViewportShape

__all__ = [
    "TA_SD_SLOTS",
    "TA_SHAPE_MAX",
    "TA_SHAPE_TAG_VIEWPORT",
    "Shape",
    "ViewportMotion",
    "ViewportShape",
]
