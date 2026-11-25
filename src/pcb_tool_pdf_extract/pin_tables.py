"""Pin-function tables, parsed from the datasheet rather than retyped by a model.

An MCU's function-select grid is the table a model is worst at: 48 rows x 12
columns of near-identical tokens (`UART0 TX`, `UART1 TX`, `PWM8 A`), where a
slipped row looks exactly like a right one. So this module reads it from the
PDF's geometry and the step-1 markdown, deterministically, and cross-checks
every source it can find against every other:

- **Function grids** come from word positions on the PDF page. Column bands
  are taken from the header labels (`GPIO`, `F0` ... `F11`) and row bands from
  the drawn horizontal rules, so a column that happens to be empty on one page
  cannot shift the others left - which is exactly what the markdown renderer
  does to these tables. Every cell line must start on a column edge, or the
  parse fails rather than guessing. Datasheets often print the grid twice (a
  quick reference and the peripheral chapter); every copy is parsed and they
  must agree cell for cell.
- **Pin lists** (pin name -> package pin number) come from the step-1
  markdown, where they survive intact, and must give every package pin
  exactly once.
- **Pinout figures** supply pins the lists omit and are checked against the
  lists.

What a datasheet's tables are called and where they sit is data, not code: a
per-datasheet spec in `pin_specs/<name>.yaml`. Anything the tables cannot
give - an exposed pad's number, a correction to a datasheet's own error, a
note stated only in prose - is written into the spec by hand with its page
and reason, and carried into the output so it stays visible.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from . import __version__
from .hashing import content_sha256, file_sha256
from .validate_profile import check_pin_functions

#: How far (points) a cell line may start from its column's header edge.
ALIGN_TOLERANCE = 2.0
#: Rules closer together than this (points) are one rule drawn twice.
RULE_MERGE = 1.0


class PinTableError(ValueError):
    """A table did not parse cleanly or two sources disagree."""


# --- spec ---------------------------------------------------------------------

def load_spec(path: Path) -> dict[str, Any]:
    spec = yaml.safe_load(path.read_text(encoding="utf-8"))
    for key in ("profile", "datasheet", "document", "selectors", "packages"):
        if key not in spec:
            raise PinTableError(f"{path.name}: spec needs `{key}`")
    spec.setdefault("gpio_name", r"^GPIO(?P<gpio>\d+)(?:_(?P<analog>ADC\d+))?$")
    spec["_path"] = str(path)
    return spec


def pages_label(pages: list[int]) -> str:
    """'PDF pages 18-20 (printed 17-19)' - both, so either can be looked up."""
    lo, hi = min(pages), max(pages)
    pdf = f"{lo}" if lo == hi else f"{lo}-{hi}"
    printed = f"{lo - 1}" if lo == hi else f"{lo - 1}-{hi - 1}"
    return f"PDF page{'s' if lo != hi else ''} {pdf} (printed {printed})"


# --- function grids, from PDF geometry -----------------------------------------

@dataclass
class Grid:
    """One parsed copy of a function-select table: key -> selector -> function."""
    name: str
    pages: list[int]
    rows: dict[str, dict[str, str]] = field(default_factory=dict)
    skipped: list[str] = field(default_factory=list)


def _header(words: list[tuple], key: str, selectors: list[str]) -> tuple[float, list[float]] | None:
    """(header y, column left edges) when this page carries the grid's header."""
    for word in words:
        if word[4] != selectors[0]:
            continue
        line = [w for w in words if abs(w[1] - word[1]) < 2]
        by_text = {w[4]: w for w in line}
        if key in by_text and all(s in by_text for s in selectors):
            lefts = [by_text[key][0]] + [by_text[s][0] for s in selectors]
            if lefts == sorted(lefts):
                return word[1], lefts
    return None


def _rules(page: Any, x_min: float, x_max: float) -> list[float]:
    """y of every horizontal rule spanning part of the table's width."""
    ys: list[float] = []
    for drawing in page.get_drawings():
        for item in drawing["items"]:
            if item[0] == "l":
                a, b = item[1], item[2]
                if abs(a.y - b.y) < 0.5 and abs(b.x - a.x) > 15 \
                        and max(a.x, b.x) > x_min and min(a.x, b.x) < x_max:
                    ys.append((a.y + b.y) / 2)
            elif item[0] == "re":
                rect = item[1]
                if rect.height < 2 and rect.width > 15 \
                        and rect.x1 > x_min and rect.x0 < x_max:
                    ys.append((rect.y0 + rect.y1) / 2)
    merged: list[float] = []
    for y in sorted(ys):
        if not merged or y - merged[-1] > RULE_MERGE:
            merged.append(y)
    return merged


def _column(x0: float, lefts: list[float]) -> int:
    col = 0
    for index, left in enumerate(lefts):
        if x0 >= left - ALIGN_TOLERANCE:
            col = index
    return col


def _cell_lines(words: list[tuple]) -> list[list[tuple]]:
    """Words grouped into visual lines, top to bottom, each sorted by x."""
    lines: list[list[tuple]] = []
    for word in sorted(words, key=lambda w: (w[1], w[0])):
        if lines and abs(lines[-1][0][1] - word[1]) < 2:
            lines[-1].append(word)
        else:
            lines.append([word])
    return [sorted(line, key=lambda w: w[0]) for line in lines]


def parse_grid(doc: Any, name: str, pages: list[int], key: str,
               selectors: list[str], key_pattern: re.Pattern[str]) -> Grid:
    """Parse one copy of a function-select grid spanning `pages` (1-based).

    The header is found on the first page; continuation pages reuse its
    column edges, and every cell line on every page must start on one of
    them - a table that moved between pages fails here instead of being read
    one column off.
    """
    grid = Grid(name=name, pages=pages)
    lefts: list[float] | None = None
    for page_no in pages:
        page = doc[page_no - 1]
        words = page.get_text("words")
        top = 0.0
        found = _header(words, key, selectors)
        if found:
            top, lefts = found
            top += 4  # below the header line itself
        elif lefts is None:
            raise PinTableError(f"{name}: no `{key} {' '.join(selectors)}` header "
                                f"on page {page_no}")
        x_min, x_max = lefts[0] - 10, page.rect.width
        rules = [y for y in _rules(page, x_min, x_max) if y > top]
        if len(rules) < 2:
            raise PinTableError(f"{name}: page {page_no} has no row rules below "
                                f"the header; cannot band rows")
        for upper, lower in zip(rules, rules[1:]):
            band = [w for w in words
                    if upper < (w[1] + w[3]) / 2 < lower and w[0] >= x_min]
            if not band:
                continue
            cells: dict[int, list[tuple]] = {}
            for word in band:
                cells.setdefault(_column(word[0], lefts), []).append(word)
            key_text = " ".join(w[4] for line in _cell_lines(cells.get(0, []))
                                for w in line)
            if not key_pattern.fullmatch(key_text):
                text = " ".join(w[4] for w in sorted(band, key=lambda w: (w[1], w[0])))
                grid.skipped.append(f"p{page_no}: {text[:60]}")
                continue
            row: dict[str, str] = {}
            for col, cell_words in sorted(cells.items()):
                if col == 0:
                    continue
                lines = _cell_lines(cell_words)
                for line in lines:
                    if abs(line[0][0] - lefts[col]) > ALIGN_TOLERANCE:
                        raise PinTableError(
                            f"{name}: page {page_no}, row {key_text}: text "
                            f"{line[0][4]!r} at x={line[0][0]:.1f} does not start "
                            f"on a column edge ({selectors[col - 1]} at "
                            f"{lefts[col]:.1f})")
                row[selectors[col - 1]] = " ".join(w[4] for line in lines for w in line)
            if key_text in grid.rows:
                raise PinTableError(f"{name}: row {key_text} appears twice")
            grid.rows[key_text] = row
    return grid


def agree(grids: list[Grid]) -> list[str]:
    """Differences between copies of the same grid, as readable lines."""
    problems: list[str] = []
    first = grids[0]
    for other in grids[1:]:
        for key in sorted(set(first.rows) | set(other.rows), key=_natural):
            a, b = first.rows.get(key), other.rows.get(key)
            if a is None or b is None:
                missing = other.name if b is None else first.name
                problems.append(f"row {key} missing from {missing}")
                continue
            for selector in sorted(set(a) | set(b), key=_natural):
                if a.get(selector) != b.get(selector):
                    problems.append(f"row {key} {selector}: {first.name} has "
                                    f"{a.get(selector)!r}, {other.name} has "
                                    f"{b.get(selector)!r}")
    return problems


def _natural(text: str) -> tuple:
    return tuple(int(t) if t.isdigit() else t for t in re.split(r"(\d+)", text))


# --- pin lists and figures, from step-1 markdown -------------------------------

def _clean(cell: str) -> str:
    cell = cell.replace("<br>", " ").replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", cell).strip()


def _md_rows(text: str) -> list[list[str]]:
    """Every markdown table row on a page, separator rows dropped."""
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not (line.startswith("|") and line.endswith("|")):
            continue
        cells = [_clean(c) for c in line[1:-1].split("|")]
        if all(re.fullmatch(r"-*", c) for c in cells):
            continue
        rows.append(cells)
    return rows


def parse_pin_lists(page_texts: dict[int, str], pages: list[int],
                    packages: dict[str, str]) -> dict[str, list[dict[str, Any]]]:
    """package -> [{pin, name, attrs}] from the datasheet's pin-list tables.

    `packages` maps a package to the header its number column starts with,
    e.g. {"QFN-80": "QFN-80 Number"}. A table that continues onto a new page
    arrives with no header - its first data row was promoted to one - so a
    row is only a header when it has a `Name` cell, and other rows reuse the
    last header seen.
    """
    out: dict[str, list[dict[str, Any]]] = {package: [] for package in packages}
    header: list[str] | None = None
    for page_no in pages:
        for cells in _md_rows(page_texts[page_no]):
            if "Name" in cells:
                header = cells
                continue
            if header is None or len(cells) != len(header):
                continue
            row = dict(zip(header, cells))
            name = row.get("Name", "")
            if not name:
                continue  # wrapped description text
            attrs = {k: v for k, v in row.items()
                     if k != "Name" and not any(k.startswith(p) for p in packages.values())
                     and v}
            for package, prefix in packages.items():
                column = next((k for k in header if k.startswith(prefix)), None)
                if column is None:
                    raise PinTableError(f"pin list on page {page_no} has no "
                                        f"`{prefix}` column: {header}")
                value = row[column]
                if value in ("", "-"):
                    continue
                for number in value.split(","):
                    number = number.strip()
                    if not number.isdigit():
                        raise PinTableError(f"page {page_no}: {name} has pin "
                                            f"number {number!r} for {package}")
                    out[package].append({"pin": int(number), "name": name,
                                         "attrs": attrs, "page": page_no})
    return out


def parse_figure(text: str, pin_count: int) -> list[dict[int, str]]:
    """Candidate pin -> name maps from a QFN pinout figure's picture text.

    The side rows read `NAME n m NAME`. The top and bottom rows arrive as a
    line of numbers and two lines of names, and nothing in the text says which
    names line is which edge - so both assignments are returned and the caller
    keeps the one the pin list agrees with.
    """
    match = re.search(r"<!-- Start of picture text -->(.*?)<!-- End of picture text -->",
                      text, re.S)
    if not match:
        raise PinTableError("no picture text in the pinout figure page")
    lines = [line.strip() for line in match.group(1).split("<br>") if line.strip()]
    per_side = pin_count // 4
    sides: dict[int, str] = {}
    number_rows: list[list[int]] = []
    name_rows: list[list[str]] = []
    for line in lines:
        tokens = line.split()
        if all(t.isdigit() for t in tokens) and len(tokens) == per_side:
            number_rows.append([int(t) for t in tokens])
            continue
        side = re.fullmatch(r"(\S+) (\d+) (?:.*? )?(\d+) (\S+)", line)
        if side and len(tokens) <= 7:
            sides[int(side.group(2))] = side.group(1)
            sides[int(side.group(3))] = side.group(4)
            continue
        if len(tokens) == per_side:
            name_rows.append(tokens)
    if len(number_rows) != 2 or len(name_rows) != 2:
        raise PinTableError(f"pinout figure: expected 2 number rows and 2 name "
                            f"rows of {per_side}, found {len(number_rows)} and "
                            f"{len(name_rows)}")
    candidates = []
    for first, second in ((0, 1), (1, 0)):
        pins = dict(sides)
        pins.update(zip(number_rows[0], name_rows[first]))
        pins.update(zip(number_rows[1], name_rows[second]))
        candidates.append(pins)
    return candidates


# --- joining -------------------------------------------------------------------

@dataclass
class Build:
    tables: list[dict[str, Any]]
    checks: list[str]
    errors: list[str]


def _function_rows(doc: Any, spec: dict[str, Any], checks: list[str],
                   errors: list[str]) -> tuple[dict[str, dict[str, str]], list[str]]:
    """key -> functions for every grid group, after the copies agree."""
    selectors = spec["selectors"]
    rows: dict[str, dict[str, str]] = {}
    sources: list[str] = []
    for group in spec.get("function_grids", []):
        if group.get("labels"):
            pattern = re.compile("|".join(re.escape(k) for k in group["labels"]))
        else:
            pattern = re.compile(r"\d+")
        grids = [parse_grid(doc, copy["name"], copy["pages"], group["key"],
                            selectors, pattern) for copy in group["copies"]]
        for grid in grids:
            sources.append(f"{grid.name}, {pages_label(grid.pages)}")
            checks.append(f"{grid.name}: {len(grid.rows)} rows parsed"
                          + (f"; skipped {len(grid.skipped)} non-table bands"
                             if grid.skipped else ""))
        problems = agree(grids)
        if problems:
            errors.extend(f"{group['group']}: {p}" for p in problems)
        elif len(grids) > 1:
            checks.append(f"{group['group']}: {len(grids)} copies agree cell for "
                          f"cell ({', '.join(g.name for g in grids)})")
        expected = group.get("expect_rows")
        if expected is not None:
            want = ([str(n) for n in range(expected[0], expected[1] + 1)]
                    if isinstance(expected, list) else None)
            if want and sorted(grids[0].rows, key=_natural) != want:
                errors.append(f"{group['group']}: rows {sorted(grids[0].rows, key=_natural)} "
                              f"!= GPIO {expected[0]}-{expected[1]}")
        labels = group.get("labels") or {}
        for key, functions in grids[0].rows.items():
            rows[labels.get(key, key)] = functions
    return rows, sources


def build(spec: dict[str, Any], pdf_path: Path,
          page_texts: dict[int, str]) -> Build:
    """Every package's pin_functions table, with what was checked."""
    import pymupdf  # deferred: only this command needs the PDF itself

    checks: list[str] = []
    errors: list[str] = []
    doc = pymupdf.open(pdf_path)
    try:
        functions, grid_sources = _function_rows(doc, spec, checks, errors)
    except PinTableError as error:
        return Build([], checks, [str(error)])
    finally:
        doc.close()

    gpio_re = re.compile(spec["gpio_name"])
    lists_spec = spec["pin_lists"]
    number_headers = {pkg: p["number_column"] for pkg, p in spec["packages"].items()}
    try:
        listed = parse_pin_lists(page_texts, lists_spec["pages"], number_headers)
    except PinTableError as error:
        return Build([], checks, errors + [str(error)])

    tables = []
    for package, pkg in spec["packages"].items():
        notes = list(pkg.get("notes", []))
        rows = list(listed[package])
        for fix in pkg.get("corrections", []):
            hit = [r for r in rows if r["name"] == fix["name"] and r["pin"] == fix["pin"]]
            if len(hit) != 1:
                errors.append(f"{package}: correction for {fix['name']} pin "
                              f"{fix['pin']} matches {len(hit)} rows - remove it "
                              f"if the datasheet was fixed")
                continue
            if fix.get("replace_with") is None:
                rows.remove(hit[0])
            else:
                hit[0]["pin"] = fix["replace_with"]
            notes.append(f"Correction: {fix['reason']}")
        by_pin: dict[int, dict[str, Any]] = {}
        for row in rows:
            if row["pin"] in by_pin:
                errors.append(f"{package}: pin {row['pin']} is listed as both "
                              f"{by_pin[row['pin']]['name']} and {row['name']}")
            by_pin[row["pin"]] = row
        checks.append(f"{package}: pin list gives {len(by_pin)} of "
                      f"{pkg['pins']} pins")

        figure = pkg.get("figure")
        figure_pins: dict[int, str] = {}
        if figure:
            candidates = parse_figure(page_texts[figure["page"]], pkg["pins"])
            def agreement(c: dict[int, str]) -> int:
                return sum(1 for pin, r in by_pin.items() if c.get(pin) == r["name"])
            figure_pins = max(candidates, key=agreement)
            misreads = {int(k): v for k, v in (figure.get("misreads") or {}).items()}
            disagree = []
            for pin, row in sorted(by_pin.items()):
                seen = figure_pins.get(pin)
                if seen is None or seen == row["name"]:
                    continue
                if pin in misreads:
                    continue
                disagree.append(f"pin {pin}: figure {seen!r}, list {row['name']!r}")
            if disagree:
                errors.extend(f"{package}: {figure['name']} disagrees with the "
                              f"pin list: {d}" for d in disagree)
            else:
                checks.append(f"{package}: {figure['name']} agrees with the pin "
                              f"list on every pin both give"
                              + (f" (known figure misreads: "
                                 f"{', '.join(map(str, sorted(misreads)))})"
                                 if misreads else ""))

        pins_out = []
        for pin in range(1, pkg["pins"] + 1):
            row = by_pin.get(pin)
            if row is None and pin in figure_pins:
                row = {"pin": pin, "name": figure_pins[pin], "attrs": {},
                       "from_figure": True}
            if row is None:
                errors.append(f"{package}: pin {pin} is in neither the pin list "
                              f"nor the figure")
                continue
            pins_out.append(_pin_entry(row, functions, gpio_re, spec, figure))
        pad = pkg.get("exposed_pad")
        if pad:
            pins_out.append({"pin": pad["pin"], "name": pad["name"],
                             "notes": [pad["note"]]})
        used = {p["name"] for p in pins_out}
        orphans = [k for k in functions
                   if not k.isdigit() and k not in used] + \
                  [f"GPIO{k}" for k in functions if k.isdigit()
                   and not any(p.get("gpio") == int(k) for p in pins_out)]
        if orphans:
            notes.append(f"Function rows with no pin in this package: "
                         f"{', '.join(orphans)}")
        gpios = sorted(p["gpio"] for p in pins_out if "gpio" in p)
        checks.append(f"{package}: {len(pins_out)} pins, GPIO "
                      f"{gpios[0]}-{gpios[-1]} ({len(gpios)} GPIOs)")

        source = "; ".join([
            spec["document"],
            *[f"functions: {s}" for s in grid_sources],
            f"pin numbers: {lists_spec['name']}, {pages_label(lists_spec['pages'])}",
            *([f"figure: {figure['name']}, {pages_label([figure['page']])}"]
              if figure else []),
        ])
        tables.append({
            "package": package,
            "parts": pkg["parts"],
            "source": source,
            "method": "parsed",
            "selectors": spec["selectors"],
            "pins": pins_out,
            **({"notes": notes} if notes else {}),
        })

    for message in check_pin_functions(tables):
        errors.append(f"validation: {message}")
    return Build(tables, checks, errors)


def _pin_entry(row: dict[str, Any], functions: dict[str, dict[str, str]],
               gpio_re: re.Pattern[str], spec: dict[str, Any],
               figure: dict[str, Any] | None) -> dict[str, Any]:
    name = row["name"]
    entry: dict[str, Any] = {"pin": row["pin"], "name": name}
    match = gpio_re.fullmatch(name)
    if match:
        gpio = int(match.group("gpio"))
        entry["gpio"] = gpio
        row_functions = functions.get(str(gpio))
    else:
        row_functions = functions.get(name)
    if row_functions:
        entry["functions"] = {k: v for k, v in row_functions.items() if v}
    if match and match.groupdict().get("analog"):
        entry["analog"] = match.group("analog")
    notes = [f"{k}: {v}" for k, v in row["attrs"].items()
             if k in spec.get("pin_list_notes", [])]
    if row.get("from_figure") and figure:
        notes.append(f"not in the pin list; name from {figure['name']}")
    for extra in spec.get("pin_notes", []):
        if re.fullmatch(extra["names"], name):
            notes.append(extra["text"])
    if notes:
        entry["notes"] = notes
    return entry


# --- files ---------------------------------------------------------------------

#: Sidecars live in a subdirectory: profile readers glob `*.yaml` in the output
#: directory (pcb_tool_schematic's ProfileLibrary does), and would otherwise
#: load a sidecar as a profile.
SIDECAR_DIR = "pin_functions"


def sidecar_path(output_dir: Path, profile: str) -> Path:
    return output_dir / SIDECAR_DIR / f"{profile}.yaml"


def write_sidecar(path: Path, spec: dict[str, Any], pdf_path: Path,
                  result: Build) -> dict[str, Any]:
    record = {
        "profile": spec["profile"],
        "source_file": pdf_path.name,
        "source_sha256": file_sha256(pdf_path),
        "spec": Path(spec["_path"]).name,
        "extractor_version": __version__,
        "date": date.today().isoformat(),
        "checks": result.checks,
        "pin_functions": result.tables,
        "content_sha256": content_sha256(result.tables),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(record, sort_keys=False, allow_unicode=True,
                                   width=100), encoding="utf-8")
    return record


def merge_into_profile(profile: dict[str, Any], sidecar: dict[str, Any]) -> dict[str, Any]:
    """The profile with `schematic.pin_functions` replaced by the parsed tables.

    Also adds every part number the tables name to `component.aliases`, so a
    board asking for any of them (RP2354B) finds this profile. Models write
    `variants` as prose - "RP2354B (QFN-80, 2 MB stacked flash)" - which a
    part-number lookup must ignore; the spec's `parts` come from the
    datasheet's own package headings and are single tokens.
    """
    schematic = profile.setdefault("schematic", {})
    schematic["pin_functions"] = sidecar["pin_functions"]
    component = profile.setdefault("component", {})
    own = str(component.get("part_number", "")).strip()
    aliases = [a for a in (component.get("aliases") or []) if isinstance(a, str)]
    for table in sidecar["pin_functions"]:
        for part in table.get("parts", []):
            if part != own and part not in aliases:
                aliases.append(part)
    if aliases:
        component["aliases"] = aliases
    return profile


def section_provenance(sidecar: dict[str, Any]) -> dict[str, Any]:
    """What `.meta.json` records about the section, so it can be redone alone."""
    return {
        "method": "parsed",
        "tool": "pin-functions",
        "spec": sidecar["spec"],
        "extractor_version": sidecar["extractor_version"],
        "date": str(sidecar["date"]),   # YAML reads it back as a date object
        "content_sha256": sidecar["content_sha256"],
        "also_sets": ["component.aliases (part numbers from each table's `parts`)"],
    }


def find_sidecar(output_dir: Path, source_sha256: str) -> dict[str, Any] | None:
    """A pin_functions sidecar built from the same PDF, if there is one."""
    for path in (output_dir / SIDECAR_DIR).glob("*.yaml"):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if data.get("source_sha256") == source_sha256:
            return data
    return None


def load_page_texts(step1_path: Path) -> dict[int, str]:
    data = json.loads(step1_path.read_text(encoding="utf-8"))
    return {page["page_num"]: page["text"] for page in data["pages"]}
