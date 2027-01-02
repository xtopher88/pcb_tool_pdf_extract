# TODO — pcb_tool_pdf_extract

Open items as of 2026-09-07, with the evidence behind each so they can be
picked up cold. The 2026-09-06/07 work (rename, text-loss fix, pymupdf4llm
swap, extraction passes) is committed as of `59373bd`. Design narrative and history live in
[`pdf-schematic-extraction-plan.md`](pdf-schematic-extraction-plan.md); this is
the actionable list.

---

## 0. Pin functions (2026-11-24, RP2350 DS-4)

Brief: `C:\Projects\AI_Design\part_info\BRIEF-rp2354b-pin-functions.md`.

**Decisions (owner, 2026-11-24)**

- Working copy is `C:\Projects\AI_Design\part_info\pcb_tool_pdf_extract`;
  `pdf_input` and `pdf_step1` were copied beside it (robocopy, so the
  `Zone.Identifier` provenance streams came too). The `C:\Projects\opensource`
  clone is untouched and can be deleted.
- One shared profile directory, `part_info\pcb_tool_pdf_output`, read by every
  board (as `C:\Projects\KiCad\parts` is for footprints).
- One profile per datasheet: RP2350 with the other parts as variants, and one
  `pin_functions` table per package (QFN-60, QFN-80).

**Done**

- `schematic.pin_functions` (optional for `mcu`): schema fragment,
  `part_types.py`, `validate_profile.check_pin_functions` (unique pins and
  GPIOs, source and method required, selectors declared).
- `pin-functions <spec>` parses the tables without a model
  (`pin_tables.py`, spec `pin_specs/RP2350.yaml`); `profile` re-merges the
  result on every run and `.meta.json` records it under `sections` - the
  first per-section provenance (§3.3).
- `render-md <profile>`.
- Profile `RP2350A.yaml` (+ `.md`) from DS-4: `profile --passes auto
  --category mcu`, schematic and software passes on claude-opus-5-5,
  registers skipped; validates with every expected mcu section filled.
  The model named it after the first part in the datasheet (RP2350A, QFN-60)
  and wrote `variants` as prose, which part-number lookups ignore; the merge
  now adds each table's `parts` to `component.aliases`, so
  `ProfileLibrary.match` finds it exactly for RP2350A/B and RP2354A/B. Its
  model-extracted `schematic.pinout` is QFN-60 only; use `pin_functions` for
  QFN-80 pin numbers.
- Pin-function sidecars live in `pcb_tool_pdf_output/pin_functions/`, out of
  the `*.yaml` glob profile readers use.
- Verified (`part_info\checks\verify_rp2350_pin_functions.py`): both printed
  copies of each function grid agree cell for cell; the pinout figures agree
  with the pin lists; every pin name matches KiCad's RP2350A/B symbols; the
  PWM-slice rule holds for all 48 GPIOs; servo_driver's whole pin map is
  correct per DS-4. Spot check of 10 rows against the rendered PDF (seed
  20261124: GPIO 0, 2, 8, 10, 11, 29, 31, 38, 43, 46): no mismatch.

**Learned**

- The markdown tables cannot be trusted for wide grids that continue across
  pages: a column empty in every row of a continuation page is dropped and
  the rest shift left (RP2350 Table 3 and Table 677 both lose F0), and rows
  can merge (`23<br>24`). Geometry (header x-edges, drawn row rules) parses
  them exactly. The same failure will hit any vendor's pin tables.
- DS-4 Table 1679 lists QFN-60 pin 54 under both IOVDD and QSPI_IOVDD and
  omits pin 1. The spec corrects it with the figures as evidence. Worth
  reporting to Raspberry Pi.
- KiCad's RP2350A/B symbols have **zero** alternate functions, not "almost
  none".
- `schematic.boot_config` was expected for `mcu` but `boot configuration`
  chunks were never selected, so the pass could not fill it. Added to the mcu
  type's schematic sections.
- `content_sha256` crashed on any profile containing an unquoted YAML date,
  after the model passes had run, losing them. Fixed, and every pass's raw
  response is now saved to `pcb_tool_pdf_output/.raw/` before parsing.

**Next**

- kicad_builder adapter (brief step 8): done 2026-11-25 on kicad_builder
  branch `profile-pin-functions` (servo_driver branch `pinmap-profile`).
  `pinmap` falls back to the profile named in the board's mcu.py, found
  through the KiCad path variable `PART_PROFILES_DIR`. rc_usb is the next
  RP2354B board to move onto it.
- Clock/crystal material has no heading rule and sits in `general` (§4.1),
  so `schematic.clock_sources` depends on the identity preamble and pin
  description pages.
- A second MCU through `pin-functions` will show which parts of the spec are
  RP2350-specific (the figure parser assumes a QFN with four equal sides).

## 1. Do first

### 1.1 Regenerate every profile

**Every profile is stale.** Measured against the current `pdf_step1`:

| State | Count |
|---|---|
| current | **0** |
| stale (produced by extractor 0.1.0) | 15 |
| no profile yet | 3 (`9e56b777…`, `a84bd8d5…`, RP2350) |

Extraction changed three times (0.1.0 → 0.2.0 → 0.3.0), so every
`step1_content_sha256` differs from what the profiles were built on. Step 1
and step 2 are already done for all 18 PDFs in `pdf_input/`; only step 3 is
outstanding. Use `batch` for the 50% rate.

**Check these three first** — they are the gaps that drove the whole
extraction rework, and they are the cheapest way to confirm it worked:

- **ADS114S06B** — had no `schematic.pinout` at all, because TI's "Pin
  Configuration and Functions" matched no heading. That section now reaches
  the prompt.
- **M95P32-I** — pin *names* only, no numbers. `pymupdf4llm` now surfaces
  "Table 1. Signal names" (pad number → signal name) in full. If this comes
  through, the `pinmap.yaml` override in `pcb_board_kiln_controller` becomes
  unnecessary — delete it and re-run `net-context` to confirm 8/8 pins still
  resolve.
- **ST1L05** — pinout merged the DFN6 and DFN8 variants into 9 entries for a
  6-pin part.

### 1.2 Re-validate after regeneration

7 of 15 profiles fail schema validation today:

| Profile | Failure |
|---|---|
| ADS114S06B | missing `schematic.pinout` |
| gqrelays | missing `schematic.pinout` |
| 100, 2d53d8d8…, BSS316N | missing `schematic.supply` |
| RP2040 | missing `schematic.decoupling` |
| ST7567 | `component.package` is required |

That table predates schema 2.0. The three failures caused by `passive`
requiring `schematic.supply` are gone - the rule was wrong, not the data - and
the remaining ones now name real gaps. Re-run **step 2** before §1.1: the
chunk files predate the new heading rules. See §2.

---

## 2. Part taxonomy and category-driven schema

**Done 2026-09-08 (schema 2.0), except 2.5.** Twelve part types in
`part_types.py`, read by chunk selection, prompt assembly and validation
alike; required/expected/optional with `not_in_datasheet` for a declared
absence; per-type schema fragments under `schema/types/`; type-aware heading
promotion and six new heading rules. See the plan's Status section for the
measurements.

Consequences for the items in §1:

- **Chunk files are stale.** The new heading rules (`command set`, `truth
  table`, `contact ratings`, `optical characteristics`, `boot configuration`,
  `mechanical specifications`) only take effect once step 2 is re-run. Do that
  before §1.1.
- **Four profiles are filed under the wrong type.** `100` and `PEC12R` are
  `electromechanical`, `2d53d8d8...` is `connector`, `BSS316N` is `discrete`;
  all four are still `passive`. Regeneration should fix them; pass
  `--category` if it does not.
- Re-validating the corpus under the new rules: **none** of the failures is a
  schema defect any more. What remains is either genuinely missing content
  (ADS114S06B has no pinout, gqrelays none either) or a section the new
  contracts expect and the old extraction never asked for
  (`schematic.clock_sources` and `schematic.boot_config` on both MCUs).
- `component.package` is now a warning rather than an error - ST7567 failed
  validation on that alone, and a controller die sold bonded to a module has
  no package of its own.

### 2.5 Add a cheap identify pre-pass

Still open, and now the largest single win left. Category is decided *during*
extraction, which is too late to shape it: with no category the model is shown
the core, the taxonomy and every type's fragment - **40.4K characters** against
9.8-15.3K once the type is known. A front-page-only pass (~8K characters, the
identity preamble every pass already receives) returning part number,
manufacturer and category would remove that:

- the model sees only its category's schema
- chunk selection promotes that type's own sections from the first pass
- pass selection can skip registers for an MCU without waiting for the
  schematic pass
- validation applies the right rules from the start
- a colliding or unusable part number is caught before three passes are paid
  for

`part_types.taxonomy_markdown()` already generates the table such a prompt
needs, so the pre-pass and the extraction cannot drift apart on what a
category means.

**Do not add a separate classifier.** Category must keep coming from one
place. Two sources of truth for part type will disagree, and resolving that
is the problem `merge_profiles` already had to solve once for
`component.part_number`. `cmd_profile` already threads the category from the
first pass into the later ones; a pre-pass replaces where it comes from, not
how many opinions there are.

Related: a private prototype of this exists in `llm_kicad`
(`scripts/identify.py`, `prompts/identify.txt`) with a deterministic tier-1
scorer and an LLM tier 2. Its prompt carries the old six categories and a
`category_fit: forced` escape hatch invented because they did not cover
flash, displays, connectors, relays, switches or MOSFETs - all six of which
are now types of their own. Port it against `taxonomy_markdown()` and drop
the escape hatch.

## 3. Pipeline gaps

### 3.1 `batch` does not support passes

`batch` still uses the single-prompt path; `--passes` works only through
`profile`. This blocks running the split at batch rates, which is exactly
where it matters — the large MCUs are the parts that need passes *and* the
parts whose re-extraction costs most.

### 3.2 No `_index.yaml` in the output directory

`ProfileLibrary` (in `pcb_tool_schematic`) already reads an `_index.yaml`
manifest and falls back to globbing when there is none. Generating one means
matching a part number no longer parses every profile. Not urgent — the whole
library is 124 KB and parses in 0.11 s — but it is the lever that keeps
working at 500 parts.

### 3.3 Per-section provenance is only half done

`.meta.json` now records `passes_run` and `passes_skipped` with reasons. It
does not record which extractor version or which chunk hints produced each
*section*. That is what would let a single pass be re-run without redoing the
others.

---

## 4. Extraction quality

### 4.1 Half of the large datasheets is still unlabelled

After the register-page rule, `general` still holds **46% of RP2350 (1.78M
chars)** and **45% of RP2040 (668K)**. Sampling showed real structure in
there — `# Chapter 9. GPIO`, `7.6.1. Power-on reset (POR)`, `3.6.2.5.
Instruction summary`. More vocabulary would recover it. Whether that is worth
doing depends on whether anything downstream wants those sections.

### 4.2 The register pass cannot fit a large register map

It reaches 22% of RP2350's register pages and 49% of RP2040's. Currently
mitigated by skipping the pass entirely for HAL-covered parts, which is the
right call for microcontrollers — but a *peripheral* with a large register map
would hit the same wall and would not be skipped.

Register pages are independent of one another, so the pass could be split into
several sub-calls and the results concatenated. Only worth building if such a
peripheral actually turns up.

### 4.3 Chart-only data is not extracted

Roughly 15% of corpus pages are characteristic curves, and some carry data
that exists nowhere else. The motivating case is on your own board: BSS316N
specifies R_DS(on) only at V_GS = 4.5 V and 10 V, but the kiln controller
drives its gates at 3.3 V — the answer is only in the page-5 curves. A vision
pass would need to target charts specifically and ask for digitised operating
points at stated conditions, not whole curves.

### 4.4 Pinouts that exist only in package drawings

BSS316N's pin numbering appears nowhere but the SOT-23 outline
(`PG-SOT23 / 3 / 1 / 2`). There is no pin table to extract, which is why the
kiln analysis had to assert G/S/D from SOT-23 convention. No current path to
recover this; it may be the same vision problem as 4.3.

### 4.5 The `auto` fallback threshold is unreliable

`auto` falls back to Docling below 150 characters. `9e56b777…` extracts 162
characters of noise — above the threshold, so no fallback, but the content is
worthless. The threshold catches empty PDFs but not near-empty ones.

---

## 5. Known data problems

- **`9e56b777c022540fcce7c7f67825f55e.pdf` has no usable content.** Even with
  Docling OCR it yields 120 characters (`B AA B ROHS`). It is a pure image.
  Replace it with a real datasheet or drop it — step 3 will correctly refuse
  it as-is.
- **`2d53d8d8…pdf` is mislabelled in the README.** The README says it becomes
  `TPS62843.yaml`; it is actually a Shenzhen USB Type-C connector mechanical
  drawing. Fix the example.
- **The plan doc's seed-corpus notes are out of date.** It says 12 profiles
  have no local source PDF; all 15 current profiles now match a source by
  hash. Refresh that Status entry.

---

## 6. Environment and licensing

- **Docling needs `HF_HUB_DISABLE_SYMLINKS=1` on Windows**, or it fails with
  `WinError 1314` creating the HuggingFace model cache. Add to `.env.example`
  and the README troubleshooting section.
- **The Docling compatibility fixes have no test coverage.** Two API breaks
  were fixed by hand (`PyPdfium2DocumentBackend` renamed in docling 2.85;
  `PictureItem.export_to_markdown()` now requires the document). Both were
  silent until exercised, and `auto`'s fallback path depends on them.
- **Licensing is unresolved.** The repo is MIT; `PyMuPDF`, `pymupdf4llm` and
  `pymupdf-layout` are all AGPL-3.0-or-Artifex-commercial, and the last two
  are now required dependencies pulling in ~245 MB. An MIT licence over an
  AGPL-only runtime needs a deliberate decision before publishing.
  `--extractor pymupdf` remains as a dependency-light path.

---

## 7. From the original plan, still not started

- Data repo (`pcb_tool_pdf_output`) publishing flow and the `publish` command
- CI: golden-fixture diffs in this repo, hash re-derivation in the data repo
- `tests/fixtures/` with permissively licensed PDFs and golden outputs
- The component profile schema is still markdown prose; the formal JSON Schema
  is open. §2 has landed, so the category list and the per-type contracts are
  now settled and machine-readable in `part_types.py` - a generator could emit
  JSON Schema from it rather than a second hand-written copy
- Raw-layer output for *schematic* PDFs (text boxes, vectors, coordinates).
  The pipeline targets *datasheet* PDFs; this remains design-only.
