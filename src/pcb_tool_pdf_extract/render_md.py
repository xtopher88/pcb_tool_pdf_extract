"""A profile as markdown, for people and for later sessions to cite.

Generated from the YAML and never edited by hand, so the two cannot drift: the
header says so and names the file it came from. Most sections render
generically (a list of mappings becomes a table, a mapping becomes a list);
`schematic.pin_functions` gets its own layout because it is the one section a
reader checks row by row against the PDF, so its source pages lead and
repeated per-pin notes collapse into numbered footnotes.
"""
from __future__ import annotations

from typing import Any


def _inline(value: Any) -> str:
    """One table cell or list item; pipes and newlines would break the table."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return "; ".join(_inline(v) for v in value)
    if isinstance(value, dict):
        return "; ".join(f"{k}: {_inline(v)}" for k, v in value.items())
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def _table(rows: list[dict[str, Any]]) -> list[str]:
    columns: list[str] = []
    for row in rows:
        for key in row:
            if key not in columns:
                columns.append(key)
    lines = ["| " + " | ".join(columns) + " |",
             "|" + "---|" * len(columns)]
    for row in rows:
        lines.append("| " + " | ".join(_inline(row.get(c)) for c in columns) + " |")
    return lines


def _block(value: Any, depth: int = 0) -> list[str]:
    indent = "  " * depth
    if isinstance(value, list) and value and all(isinstance(v, dict) for v in value):
        return _table(value)
    if isinstance(value, list):
        return [f"{indent}- {_inline(v)}" for v in value]
    if isinstance(value, dict):
        lines = []
        for key, item in value.items():
            if isinstance(item, (dict, list)) and item and not (
                    isinstance(item, list) and all(not isinstance(v, (dict, list))
                                                   for v in item)):
                lines.append(f"{indent}- **{key}**:")
                if isinstance(item, list) and all(isinstance(v, dict) for v in item):
                    lines.append("")
                    lines.extend(_table(item))
                    lines.append("")
                else:
                    lines.extend(_block(item, depth + 1))
            else:
                lines.append(f"{indent}- **{key}**: {_inline(item)}")
        return lines
    return [f"{indent}{_inline(value)}"]


def render_pin_functions(tables: list[dict[str, Any]]) -> list[str]:
    lines: list[str] = []
    for table in tables:
        selectors = table.get("selectors") or sorted(
            {k for p in table["pins"] for k in (p.get("functions") or {})})
        lines += [f"### {table['package']} ({', '.join(table.get('parts', []))})", ""]
        lines += [f"- **Method**: {table.get('method')}"]
        for part in str(table.get("source", "")).split("; "):
            lines.append(f"- **Source**: {part}")
        for note in table.get("notes", []):
            lines.append(f"- {_inline(note)}")
        lines.append("")

        footnotes: list[str] = []
        def ref(note: str) -> str:
            if note not in footnotes:
                footnotes.append(note)
            return f"[{footnotes.index(note) + 1}]"

        header = ["Pin", "Name", "GPIO", *selectors, "Analog", "Notes"]
        lines.append("| " + " | ".join(header) + " |")
        lines.append("|" + "---|" * len(header))
        for pin in sorted(table["pins"], key=lambda p: (str(p["pin"]).isdigit() is False,
                                                        int(p["pin"]) if str(p["pin"]).isdigit()
                                                        else 0, str(p["pin"]))):
            functions = pin.get("functions") or {}
            cells = [str(pin["pin"]), _inline(pin["name"]),
                     "" if pin.get("gpio") is None else str(pin["gpio"]),
                     *[_inline(functions.get(s)) for s in selectors],
                     _inline(pin.get("analog")),
                     " ".join(ref(_inline(n)) for n in pin.get("notes", []))]
            lines.append("| " + " | ".join(cells) + " |")
        if footnotes:
            lines.append("")
            lines += [f"{i}. {note}" for i, note in enumerate(footnotes, 1)]
        lines.append("")
    return lines


def render_profile(profile: dict[str, Any], meta: dict[str, Any] | None = None,
                   source_name: str = "") -> str:
    meta = meta or {}
    component = profile.get("component") or {}
    title = component.get("part_number") or source_name
    lines = [f"# {title}", "",
             f"_Generated from `{source_name}` by `pcb_tool_pdf_extract render-md`. "
             f"Do not edit; change the YAML and re-render._", ""]
    facts = {
        "Datasheet": meta.get("source_file"),
        "Source URL": meta.get("source_url"),
        "Source SHA-256": meta.get("source_sha256"),
        "Extractor": meta.get("extractor_version"),
        "Model": meta.get("model"),
        "Passes run": meta.get("passes_run"),
        "Passes skipped": meta.get("passes_skipped"),
        "Sections from other tools": meta.get("sections"),
    }
    lines += [f"- **{k}**: {_inline(v)}" for k, v in facts.items() if v]
    lines += ["", "## component", ""] + _block(component) + [""]

    for block in ("schematic", "software"):
        sections = profile.get(block) or {}
        for name, value in sections.items():
            lines += [f"## {block}.{name}", ""]
            if name == "pin_functions" and isinstance(value, list):
                lines += render_pin_functions(value)
            else:
                lines += _block(value) + [""]

    absent = profile.get("not_in_datasheet")
    if absent:
        lines += ["## not_in_datasheet", ""] + _block(absent) + [""]
    for key, value in profile.items():
        if key not in ("component", "schematic", "software", "not_in_datasheet"):
            lines += [f"## {key}", ""] + _block(value) + [""]
    return "\n".join(lines).rstrip() + "\n"
