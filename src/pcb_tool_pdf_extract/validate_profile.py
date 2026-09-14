"""Validating a profile against the contract for its part type.

The rules come from `part_types.py`, which is also what narrowed the prompt
that produced the profile - one taxonomy, read by selection, extraction and
validation alike.

Three levels, because "absent" has two meanings. A required section is one the
part cannot meaningfully lack. An expected section may be missing for a good
reason - a fixed-output LDO has no feedback network, a toggle switch has no
supply rail - and that reason has to be *said*, under `not_in_datasheet`.
Before this distinction existed, validation reported a schema defect as a data
defect: `passive` required `schematic.supply`, so a MOSFET, a connector and a
switch all failed on a rail they could never have.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .part_types import (
    PART_TYPE_NAMES,
    get_part_type,
    normalize_category,
)
from .schema_rules import deep_get


@dataclass
class ValidationResult:
    ok: bool
    errors: list[str]
    warnings: list[str]
    #: Sections the profile declared absent, path -> reason.
    declared_absent: dict[str, str] = field(default_factory=dict)


def _declared_absent(profile: dict[str, Any]) -> tuple[dict[str, str], list[str]]:
    """Parse `not_in_datasheet` into path -> reason, plus any complaints.

    Both shapes are accepted: a mapping of path to reason, which is what the
    schema asks for, and a bare list, which is what a model reaches for when it
    has nothing to add. Rejecting the list would cost a whole extraction over
    a formatting preference.
    """
    raw = profile.get("not_in_datasheet")
    if raw is None:
        return {}, []
    if isinstance(raw, dict):
        return {str(k): str(v) for k, v in raw.items()}, []
    if isinstance(raw, list):
        return {str(item): "" for item in raw if isinstance(item, (str, int))}, []
    return {}, ["not_in_datasheet must be a mapping of section path to reason, "
                "or a list of section paths"]


def _is_empty(value: Any) -> bool:
    """True when a section is present but holds nothing.

    An empty list is not an answer. It looks like content to a `is None` check
    and like a filled section to anything reading the profile afterwards.
    """
    if value is None:
        return True
    if isinstance(value, (list, dict, str)):
        return len(value) == 0
    return False


def _present_sections(profile: dict[str, Any]) -> set[str]:
    """Every `block.section` path the profile actually carries content for."""
    present: set[str] = set()
    for block in ("schematic", "software"):
        value = profile.get(block)
        if not isinstance(value, dict):
            continue
        present.update(f"{block}.{key}" for key, item in value.items()
                       if not _is_empty(item))
    if not _is_empty(profile.get("component")):
        present.add("component")
    return present


def validate_profile(profile: dict[str, Any]) -> ValidationResult:
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(profile, dict):
        return ValidationResult(False, ["Profile is not a mapping"], warnings)

    component = profile.get("component")
    if not isinstance(component, dict):
        return ValidationResult(False, ["Missing component block"], warnings)

    raw_category = component.get("category")
    if not raw_category:
        return ValidationResult(False, ["component.category is required"], warnings)

    part_type = get_part_type(raw_category)
    if part_type is None:
        return ValidationResult(
            False,
            [f"component.category {raw_category!r} is not a known part type. "
             f"Choose one of: {', '.join(PART_TYPE_NAMES)}"],
            warnings,
        )
    if normalize_category(raw_category) != str(raw_category).strip().lower():
        warnings.append(
            f"component.category {raw_category!r} was read as '{part_type.name}'"
        )

    for key in ("part_number", "manufacturer", "description", "category"):
        if not component.get(key):
            errors.append(f"component.{key} is required")

    # A warning, not an error: a controller die sold only bonded to a module,
    # or a series datasheet covering a dozen packages, genuinely has no single
    # answer here. ST7567 failed validation on this alone.
    if not component.get("package"):
        warnings.append("component.package is not set")

    absent, absent_errors = _declared_absent(profile)
    errors.extend(absent_errors)

    present = _present_sections(profile)
    contract = set(part_type.required) | set(part_type.expected) | set(part_type.optional)

    for path in part_type.required:
        if path in present:
            continue
        if path in absent:
            errors.append(
                f"{path} is required for a {part_type.name} and cannot be "
                f"declared under not_in_datasheet"
            )
        elif deep_get(profile, path) is not None:
            errors.append(f"Required section is empty: {path}")
        else:
            errors.append(f"Missing required section: {path}")

    for path in part_type.expected:
        if path in present or path in absent:
            continue
        errors.append(
            f"Missing expected section: {path} - fill it in, or declare it "
            f"under not_in_datasheet with a reason"
        )

    for path in absent:
        if path in present:
            warnings.append(f"{path} is declared under not_in_datasheet but has content")
        elif path not in contract:
            warnings.append(
                f"{path} is declared under not_in_datasheet but is not part of "
                f"the {part_type.name} contract"
            )

    for path in sorted(present - contract - {"component"}):
        warnings.append(f"{path} is not part of the {part_type.name} contract")

    schematic = profile.get("schematic") or {}
    if isinstance(schematic, dict):
        for supply in schematic.get("supply") or []:
            if isinstance(supply, dict) and supply.get("unit", "V") != "V":
                errors.append("schematic.supply.unit must be 'V'")

    completeness = component.get("profile_completeness")
    if completeness is not None and not isinstance(completeness, list):
        errors.append("component.profile_completeness must be a list")

    return ValidationResult(ok=(len(errors) == 0), errors=errors,
                            warnings=warnings, declared_absent=absent)
