# chuk-mcp-font — Architectural Principles

## Core Principles

### 1. Async Native
Every MCP tool entry point is `async def`. No blocking I/O on the event loop. Internal
helpers are synchronous pure functions — they transform data, never touch the network or
file system. Only the tool functions and the UFO compile step do I/O.

### 2. Pydantic Native
All structured data is expressed as Pydantic `BaseModel` subclasses defined in `models.py`.
Tool functions return view-schema Pydantic models (`GalleryContent`, `JsonContent`,
`DetailContent`) — never raw `dict`, never raw JSON strings. Validation happens at the
model level via Pydantic field types and validators. No "dictionary goop".

### 3. Clean
One concern per module:

| Module      | Responsibility                                                       |
|-------------|----------------------------------------------------------------------|
| `models.py` | All Pydantic schemas and domain constants (colours, glyph sets, etc.) |
| `helpers.py`| Pure stateless functions: validation, SVG encoding, path collection  |
| `server.py` | MCP wiring only — `@*_tool` decorators, server instance, `main()`   |

No cross-cutting concerns. No imports that go `server → server`. Functions have a single
responsibility. Logging goes to `stderr`; `stdout` is reserved for the JSON-RPC stream.

### 4. No Magic Strings
All string constants live in `models.py`:

```python
CHUK_TEAL: str = "#00B4D8"
BACKGROUND_DARK: str = "#1a1a2e"
PHASE_0_GLYPHS: frozenset[str] = frozenset({"H", "O", "M", "K", "S", "n", "o", "a", "g", "s"})
PHASE_1_GLYPHS: frozenset[str] = frozenset({*PHASE_0_GLYPHS, "i", "v", "t", "u", "r", "m", "b", "e", "f"})
HAMBURGEFONTSIV_GLYPHS: tuple[str, ...] = ("H", "a", "m", "b", "u", "r", "g", "e", "f", "o", "n", "t", "s", "i", "v")
SQAR_MASTERS: tuple[int, ...] = (200, 300, 380, 450, 500)
GLYPH_CATEGORIES: dict[str, list[str]] = { ... }  # category → glyph name list
```

No inline colour literals, glyph name sets, or axis value tuples scattered through the
codebase. Consumers import the constant; they never write the literal.

### 5. Composable
Tools compose via shared helpers. `build_proof_glyph` and `generate_proof_sheet` both call
`collect_glyph_paths` + `glyph_to_svg_doc` + `svg_to_data_uri`. `compare_squareness` calls
`superellipse_to_svg_path` + `paths_to_svg` + `svg_to_data_uri` — the same building blocks
used by `generate_superellipse`. No copy-pasted logic between tools.

### 6. 90% Test Coverage Per File
Every source file maintains ≥ 90% line coverage measured independently:

```
pytest --cov=src --cov-report=term-missing:skip-covered --cov-fail-under=90
```

Tests cover: valid inputs, all boundary conditions, and every error path. Coverage is
enforced in CI before merge.

### 7. Linting and Type-checking Must Pass
`make check` must be green before any merge:

- `ruff check .` — zero lint errors
- `ruff format --check .` — consistent formatting (line length 100)
- `mypy src` — zero type errors with `warn_return_any = true`
- `bandit -r src -ll` — zero security issues

### 8. Visible — Font Lives Inside the Tools
All visual outputs (glyphs, proof sheets, superellipses) are returned as `GalleryContent`
view-schema objects rendered as interactive image galleries in Claude Code. Font metrics are
returned as `JsonContent` with expand/search. Compilation results are returned as
`DetailContent` with labelled key-value fields. Nothing is "just a JSON string".

## Dependency Direction

```
server.py  →  helpers.py  →  models.py
server.py  →  models.py
```

`models.py` imports only from `pydantic` and the standard library — no circular imports,
no imports from the font library itself.

## What Belongs Where

- **`models.py`**: Any data shape (Pydantic model) or named constant → lives here
- **`helpers.py`**: Any data transformation → pure function, typed, returns a value
- **`server.py`**: Tool registration + the thinnest possible glue between helpers and MCP

If you find yourself writing `{"key": value}` in `server.py` you are probably building
something that belongs in `helpers.py` or `models.py`.
