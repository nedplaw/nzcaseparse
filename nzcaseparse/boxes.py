"""The text-only copy of a result: every bounding box and the page sizes removed."""

from typing import Any

BOX_KEY_SUFFIXES = ("bbox", "boxes")
PAGE_SIZES_KEY = "pages"


def is_box_key(key: str) -> bool:
    """True for `bbox`, `boxes` and any key ending `_bbox` or `_boxes`."""
    return any(key == suffix or key.endswith("_" + suffix) for suffix in BOX_KEY_SUFFIXES)


def strip_boxes(result: dict) -> dict:
    """A copy of a result with every box key and the top-level page sizes removed. The argument is not changed."""
    stripped = _without_box_keys(result)
    stripped.pop(PAGE_SIZES_KEY, None)
    return stripped


def _without_box_keys(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _without_box_keys(item) for key, item in value.items() if not is_box_key(key)}
    if isinstance(value, list):
        return [_without_box_keys(item) for item in value]
    return value
