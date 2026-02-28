# chuk-mcp-font — Roadmap

The MCP server roadmap mirrors the chrishayuk-font pipeline phases.
Each phase adds tools that expose the new font capabilities to LLMs as they land in the
pipeline library.

---

## Phase 0 — Proof of Concept ✓ Complete

**Font pipeline:** 10 key proof characters (H O M K S n o a g s), superellipse math,
UFO compiler.

**MCP tools (6):**

| Tool | View | Purpose |
|------|------|---------|
| `get_font_metrics` | JsonContent | Font constants + axis params for given weight/SQAR/TRAP |
| `generate_superellipse` | GalleryContent | Superellipse shape at a given SQAR value |
| `compare_squareness` | GalleryContent | All 5 SQAR masters side by side |
| `build_proof_glyph` | FontContent | Single glyph with typographic guide lines |
| `generate_proof_sheet` | FontContent | All 10 proof chars in a grid |
| `compile_to_ufo` | DetailContent | Run pipeline → write UFO to disk |

**Test coverage:** 62 tests passing. `make check` green.

---

## Phase 1 — Full Regular

**Font pipeline deliverables:** 450+ glyphs (Basic Latin + Latin-1 + Extended-A), 5 SQAR
masters (n=2.0, 3.0, 3.8, 4.5, 5.0), 3 TRAP masters (0, 50, 100), basic wght axis
(Regular + Bold), ss01 coding alternates, ss03 display alternates, .otf + .woff2 output.

**New MCP tools (7):**

| Tool | View | Purpose |
|------|------|---------|
| `list_glyphs` | JsonContent | Enumerate all available glyphs by category (uppercase, lowercase, numerals, punctuation, symbols). Lets an LLM discover the character set before calling `build_proof_glyph`. |
| `build_text_proof` | FontContent | Render an arbitrary text string (e.g. `"Hamburgefontsiv"`) as a proof — each character as a `FontGlyph` in sequence. Natural extension of `build_proof_glyph` to multi-char strings. |
| `compare_axis` | FontContent | Render the same glyph(s) at a series of axis values (e.g. SQAR 200 → 500 in 5 steps). Returns one `FontGlyph` per step, labelled. Replaces the manual loops in `example_save_svgs.py`. |
| `get_glyph_spacing` | JsonContent | Sidebearings, advance width, and kerning group membership for a named glyph. Foundation for spacing QA. |
| `preview_feature` | FontContent | Render a text string with and without a named OpenType feature (ss01, ss03, etc.) to show the visual effect side by side. |
| `compile_to_otf` | DetailContent | Run the full pipeline and produce a compiled .otf static instance. Returns path + fontbakery summary. |
| `compile_to_woff2` | DetailContent | Subset + brotli-compress to .woff2 for web deployment. Returns path + file size. |

**Infrastructure:**
- `models.py` — add `PHASE_1_GLYPHS`, `OT_FEATURES` constants
- `helpers.py` — add `text_to_font_content()` (multi-glyph string renderer)

---

## Phase 2 — Full Variable Font

**Font pipeline deliverables:** All 8 weights (Thin→Black), Regular italic, avar2 axis
composition (opsz → SQAR + TRAP), full class-based kerning (~200–300 pairs), ink trap
scaling validated across wght × SQAR × TRAP design space.

**New MCP tools (5):**

| Tool | View | Purpose |
|------|------|---------|
| `compare_weights` | FontContent | Same text string rendered at multiple weights (e.g. 300/400/700/900) in a single proof sheet. Shows stroke width progression and ink trap scaling. |
| `compare_roman_italic` | FontContent | Upright vs italic of the same text side by side. Highlights the 11° slant + italic construction changes (open-tail a, descending f). |
| `preview_avar2` | JsonContent | Show opsz → SQAR + TRAP mappings as a table + interpolation curve. Lets an LLM (or human) understand the axis composition system. |
| `get_kerning` | JsonContent | Kerning value and class info for a pair or string. Useful for spacing QA: `get_kerning("T", "a")` → class, value at current weight. |
| `build_variable_font` | DetailContent | Compile full variable .ttf with wght + SQAR + TRAP + opsz axes. Returns path, axis table, instance count. |

---

## Phase 3 — COLRv1 + Full OpenType

**Font pipeline deliverables:** All 8 weights + italics, COLRv1 colour font (base layer +
CHUK teal accent on ink traps + squared terminals), CPAL palette, complete OpenType feature
set (liga, dlig, calt, ss01–ss04, tnum, onum, frac, case, cpsp), fontbakery QA pass,
cross-platform testing.

**New MCP tools (4):**

| Tool | View | Purpose |
|------|------|---------|
| `preview_color_layers` | GalleryContent | Show a glyph decomposed into base layer (stems) + accent layer (ink traps + squared terminals in CHUK teal). Makes the COLRv1 engineering visible. |
| `list_features` | JsonContent | All available OpenType features with descriptions, affected characters, and example pairs. Reference tool for LLMs writing CSS or Figma settings. |
| `build_color_font` | DetailContent | Compile the COLRv1 variable font. Returns path, layer count, palette entries. |
| `run_qa` | DetailContent | Run fontbakery checks on a compiled font. Returns pass/fail counts, severity breakdown, and a list of actionable issues. |

---

## Phase 4 — Extended Charset + Distribution

**Font pipeline deliverables:** Latin Extended-B, Greek, Cyrillic, Box Drawing + Powerline
symbols, hinting refinement (ttfautohint + manual deltas at 12/14/16/18px), wdth axis
prototype, npm + Google Fonts submission.

**New MCP tools (4):**

| Tool | View | Purpose |
|------|------|---------|
| `check_coverage` | DetailContent | Given a text string or Unicode range, report which characters are supported and which are missing. Useful for internationalisation planning. |
| `compare_reference` | GalleryContent | Visual diff of a proof string rendered in chrishayuk sans vs a reference font (Inter, Geist, or DIN). Shows differentiation at body text sizes. Validates the design divergence commitments from spec §2. |
| `get_hinting_info` | JsonContent | TrueType zone hints and delta values for a given glyph at target pixel sizes (12/14/16/18px). |
| `export_release` | DetailContent | Full release build: variable .ttf + 16 static .otf instances + .woff2 subsets + COLRv1 variant. Returns manifest of output files + sizes. |

---

## MCP Infrastructure (across phases)

These are server-level improvements not tied to a single font phase:

### Phase 1 — MCP Prompts

Add `@mcp.prompt()` templates for common LLM-driven workflows:

- `proof_new_glyph` — step-by-step prompt guiding an LLM through building + proofing a new character
- `explore_design_space` — prompt for systematically comparing axis extremes
- `validate_spacing` — prompt for sidebearing + kerning QA against the Walter Tracy method

### Phase 2 — MCP Resources

Expose compiled assets as MCP resources so host applications can download them directly:

- `font://ufo/regular` — current UFO source directory
- `font://build/otf` — compiled .otf
- `font://build/woff2` — compiled .woff2
- `font://proof/{glyph_name}` — pre-generated proof SVG

### Phase 2 — Result Caching

Cache expensive compilations (UFO build, variable font compile) keyed on `(weight, sqar, trap)`.
Hot path for repeated calls with the same params. Invalidated on pipeline library version bump.

### Phase 3 — Streaming Proofs

Stream large proof sheet generation (full charset at multiple weights) using MCP streaming
responses rather than blocking until all 450+ glyphs are rendered.

---

## Summary Table

| Phase | New Tools | Total | Key Capability Added |
|-------|-----------|-------|---------------------|
| 0 ✓   | 6         | 6     | Proof chars, superellipse, UFO compile |
| 1     | 7         | 13    | Full charset, text proofs, OTF/WOFF2 output |
| 2     | 5         | 18    | Variable font, italic, avar2, kerning |
| 3     | 4         | 22    | COLRv1, full OT features, QA |
| 4     | 4         | 26    | Extended charset, hinting, distribution |
