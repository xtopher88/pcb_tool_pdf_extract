"""Section lookup helpers.

The rules themselves live in `part_types.py`, which is the single place the
taxonomy is written down - chunk selection, prompt assembly and validation all
read it. What remains here is the path helper and two thin accessors over it.
"""
from __future__ import annotations

from .part_types import get_part_type


def get_required_paths(category: str) -> list[str]:
    """Sections a profile of this category is invalid without."""
    part_type = get_part_type(category)
    return list(part_type.required) if part_type else []


def get_expected_paths(category: str) -> list[str]:
    """Sections that must be filled in or declared under `not_in_datasheet`."""
    part_type = get_part_type(category)
    return list(part_type.expected) if part_type else []


def deep_get(data: dict, path: str):
    current = data
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current
