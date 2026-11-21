"""chuk-mcp-font — MCP server exposing the chrishayuk sans parametric pipeline.

Tools (Phase 0):
  get_font_metrics      — font metric constants + axis params (JSON view)
  generate_superellipse — bezier shape for a given SQAR value (gallery view)
  compare_squareness    — 5-master SQAR comparison side by side (gallery view)
  build_proof_glyph     — cubic bezier glyph outline with guide lines (font view)
  build_text_proof      — render a word/string as a sequence of glyphs (font view)
  generate_proof_sheet  — all Phase 0 proof characters in a grid (font view)
  compile_to_ufo        — generate UFO from params, return compilation info (detail view)

Architecture:
  - Async native: all tool entry points are async def
  - Pydantic native: tools return view-schema models, never raw strings
  - Clean: this file does MCP wiring only; all logic lives in helpers.py / models.py
  - Views: chuk-view-schemas gallery_tool / json_tool / detail_tool / font_tool
"""

import logging
import sys

from chuk_mcp_server import ChukMCPServer
from chuk_view_schemas.chuk_mcp import detail_tool, font_tool, gallery_tool, json_tool
from chuk_view_schemas.detail import DetailContent, DetailField
from chuk_view_schemas.font import FontContent
from chuk_view_schemas.gallery import GalleryContent, GalleryItem
from chuk_view_schemas.json_view import JsonContent

from chuk_mcp_font.helpers import (
    build_font_metrics,
    compile_font_to_otf,
    glyph_to_font_content,
    paths_to_svg,
    svg_to_data_uri,
    validate_glyph_name,
    validate_sqar,
    validate_trap,
    validate_weight,
)
from chuk_mcp_font.models import (
    CHUK_TEAL,
    GLYPH_CATEGORIES,
    PHASE_0_GLYPHS,
    PHASE_1_GLYPHS,
    SQAR_MASTERS,
)

# ---------------------------------------------------------------------------
# Logging — quiet in STDIO mode to keep the JSON-RPC stream clean
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.WARNING,
    format="%(levelname)s:%(name)s:%(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Server instance
# ---------------------------------------------------------------------------
mcp = ChukMCPServer(
    name="chuk-mcp-font",
    version="0.1.0",
    title="Font Design Server",
    description=(
        "Parametric font design tools for chrishayuk sans. "
        "Generate superellipse outlines, inspect font metrics, build proof glyphs, "
        "and compile UFO sources from mathematical definitions. "
        "Phase 0: 10 key proof characters (H, O, M, K, S, n, o, a, g, s)."
    ),
)

# ---------------------------------------------------------------------------
# Tool 1: get_font_metrics  →  JSON view
# ---------------------------------------------------------------------------


@json_tool(
    mcp,
    "get_font_metrics",
    description=(
        "Return all chrishayuk sans font metrics and current axis parameter values. "
        "Includes UPM, ascender/descender, cap-height, x-height, axis ranges, "
        "and derived values (n, stroke_width, ink_trap_depth) for the given params."
    ),
    read_only_hint=True,
)
async def get_font_metrics(
    weight: float = 400.0,
    sqar: float = 380.0,
    trap: float = 50.0,
    opsz: float = 14.0,
) -> JsonContent:
    """Return all chrishayuk sans font metrics as a rich JSON view.

    Args:
        weight: CSS font weight 100–900 (default 400 = Regular)
        sqar:   Squareness axis 200–500 (default 380 = n≈3.8 superellipse)
        trap:   Ink trap depth 0–100 (default 50)
        opsz:   Optical size 8–72pt (default 14 = body text)
    """
    from chrishayuk_font.metrics import FontParams

    weight = validate_weight(weight)
    sqar = validate_sqar(sqar)
    trap = validate_trap(trap)

    params = FontParams(weight=weight, sqar=sqar, trap=trap, opsz=opsz)
    metrics = build_font_metrics(params)

    return JsonContent(
        title="chrishayuk sans Font Metrics",
        data=metrics.model_dump(exclude_none=True),
        expand_depth=2,
        searchable=True,
    )


# ---------------------------------------------------------------------------
# Tool 2: generate_superellipse  →  gallery view
# ---------------------------------------------------------------------------


@gallery_tool(
    mcp,
    "generate_superellipse",
    description=(
        "Generate a superellipse shape for a given SQAR value and display it visually. "
        "SQAR 200 = ellipse (Inter-like), 380 = chrishayuk default (n=3.8), "
        "500 = squircle (Eurostile-like). Equation: |x/a|^n + |y/b|^n = 1."
    ),
    read_only_hint=True,
)
async def generate_superellipse(
    sqar: float = 380.0,
    width: float = 700.0,
    height: float = 700.0,
) -> GalleryContent:
    """Generate a superellipse and display it as a gallery image.

    Args:
        sqar:   Squareness axis value 200–500
        width:  Bounding box width in font units (default 700)
        height: Bounding box height in font units (default 700)
    """
    from chrishayuk_font.metrics import sqar_to_n
    from chrishayuk_font.superellipse import get_k, superellipse_to_svg_path

    sqar = validate_sqar(sqar)
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive.")

    n = sqar_to_n(sqar)
    k = get_k(n)
    cx, cy = width / 2, height / 2

    svg_path = superellipse_to_svg_path(cx, cy, width / 2, height / 2, n, svg_height=height)
    svg_doc = paths_to_svg(
        [svg_path],
        fill=CHUK_TEAL,
        viewbox_width=width,
        viewbox_height=height,
        svg_width=300,
        svg_height=300,
    )

    return GalleryContent(
        title=f"Superellipse — SQAR {sqar:.0f} (n={n:.2f})",
        items=[
            GalleryItem(
                src=svg_to_data_uri(svg_doc),
                title=f"n = {n:.2f}",
                caption=f"SQAR {sqar:.0f} · k = {k:.4f} · {width:.0f}×{height:.0f} units",
            )
        ],
    )


# ---------------------------------------------------------------------------
# Tool 3: compare_squareness  →  gallery view
# ---------------------------------------------------------------------------

_SQAR_COLORS: tuple[str, ...] = ("#555555", "#779977", CHUK_TEAL, "#aa7755", "#cc4444")
_SQAR_DESCRIPTIONS: tuple[str, ...] = (
    "Ellipse — Inter-like",
    "Softer squircle",
    "chrishayuk default",
    "Sharper squircle",
    "Squircle — Eurostile-like",
)


@gallery_tool(
    mcp,
    "compare_squareness",
    description=(
        "Display all 5 SQAR master values (200, 300, 380, 450, 500) as a gallery "
        "so you can compare superellipse shapes side by side. "
        "Use this to understand the SQAR design space before choosing a value."
    ),
    read_only_hint=True,
)
async def compare_squareness(
    width: float = 700.0,
    height: float = 700.0,
) -> GalleryContent:
    """Display superellipses at all 5 SQAR master values side by side.

    Args:
        width:  Bounding box width in font units (default 700)
        height: Bounding box height in font units (default 700)
    """
    from chrishayuk_font.metrics import sqar_to_n
    from chrishayuk_font.superellipse import superellipse_to_svg_path

    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive.")

    cx, cy = width / 2, height / 2
    rx, ry = width / 2 * 0.92, height / 2 * 0.92

    items: list[GalleryItem] = []
    for sqar_val, color, desc in zip(SQAR_MASTERS, _SQAR_COLORS, _SQAR_DESCRIPTIONS):
        n = sqar_to_n(float(sqar_val))
        svg_path = superellipse_to_svg_path(cx, cy, rx, ry, n, svg_height=height)
        svg_doc = paths_to_svg(
            [svg_path],
            fill=color,
            viewbox_width=width,
            viewbox_height=height,
            svg_width=200,
            svg_height=200,
        )
        items.append(
            GalleryItem(
                src=svg_to_data_uri(svg_doc),
                title=f"SQAR {sqar_val}",
                caption=f"n = {n:.1f} · {desc}",
            )
        )

    return GalleryContent(
        title="Squareness Comparison — SQAR Masters",
        items=items,
    )


# ---------------------------------------------------------------------------
# Tool 4: build_proof_glyph  →  font view
# ---------------------------------------------------------------------------


def _ensure_glyphs_loaded() -> None:
    """Dynamically import all glyph modules in the glyphs package.

    Uses pkgutil.iter_modules so any new glyph added to the package is
    automatically discovered without touching this file.
    """
    import importlib
    import pkgutil

    import chrishayuk_font.glyphs as _glyphs_pkg

    for module_info in pkgutil.iter_modules(_glyphs_pkg.__path__):
        importlib.import_module(f"chrishayuk_font.glyphs.{module_info.name}")


@font_tool(
    mcp,
    "build_proof_glyph",
    description=(
        "Render any registered glyph with typographic guide lines. "
        "Phase 0 glyphs: H, O, M, K, S, n, o, a, g, s. "
        "Phase 1 glyphs are available automatically as they are added to the pipeline. "
        "Adjust sqar (200–500), trap (0–100), and weight (100–900) to explore the design space. "
        "Shows baseline, x-height, cap-height, and advance-width markers."
    ),
    read_only_hint=True,
)
async def build_proof_glyph(
    glyph_name: str = "O",
    sqar: float = 380.0,
    trap: float = 50.0,
    weight: float = 400.0,
) -> FontContent:
    """Render a named glyph with typographic guide lines.

    Args:
        glyph_name: any registered glyph name (e.g. H, O, n, b, d, ...)
        sqar:   Squareness 200–500 (default 380)
        trap:   Ink trap depth 0–100 (default 50)
        weight: CSS weight 100–900 (default 400)
    """
    from chrishayuk_font.glyphs import GLYPH_REGISTRY
    from chrishayuk_font.metrics import FontParams

    sqar = validate_sqar(sqar)
    trap = validate_trap(trap)
    weight = validate_weight(weight)

    _ensure_glyphs_loaded()
    glyph_name = validate_glyph_name(glyph_name)

    _, advance_width, draw_fn = GLYPH_REGISTRY[glyph_name]
    params = FontParams(weight=weight, sqar=sqar, trap=trap)
    glyph = glyph_to_font_content(draw_fn, params, glyph_name, advance_width)

    return FontContent(
        title=f"Proof Glyph — {glyph_name}",
        glyphs=[glyph],
        show_metrics=True,
    )


# ---------------------------------------------------------------------------
# Tool 5: build_text_proof  →  font view
# ---------------------------------------------------------------------------


@font_tool(
    mcp,
    "build_text_proof",
    description=(
        "Render a word or short string as a sequence of glyphs. "
        "Characters not yet implemented are silently skipped. "
        "Use this to check spacing and how glyphs work together in context. "
        "Example: 'Hans' shows H, a, n, s in sequence with guide lines."
    ),
    read_only_hint=True,
)
async def build_text_proof(
    text: str = "Hans",
    sqar: float = 380.0,
    trap: float = 50.0,
    weight: float = 400.0,
) -> FontContent:
    """Render a word or phrase as a sequence of glyphs.

    Args:
        text:   String to render — unregistered characters are skipped (max 30)
        sqar:   Squareness axis 200–500 (default 380)
        trap:   Ink trap depth 0–100 (default 50)
        weight: CSS weight 100–900 (default 400)
    """
    from chrishayuk_font.glyphs import GLYPH_REGISTRY
    from chrishayuk_font.metrics import FontParams

    if not text:
        raise ValueError("text must not be empty.")
    if len(text) > 30:
        raise ValueError("text must be 30 characters or fewer.")

    sqar = validate_sqar(sqar)
    trap = validate_trap(trap)
    weight = validate_weight(weight)

    _ensure_glyphs_loaded()

    params = FontParams(weight=weight, sqar=sqar, trap=trap)
    glyphs = []
    skipped: list[str] = []

    for char in text:
        if char in GLYPH_REGISTRY:
            _, advance_width, draw_fn = GLYPH_REGISTRY[char]
            glyphs.append(glyph_to_font_content(draw_fn, params, char, advance_width))
        elif char != " ":
            skipped.append(char)

    if not glyphs:
        registered = sorted(GLYPH_REGISTRY.keys())
        raise ValueError(f"No registered glyphs found in {text!r}. Available: {registered}")

    title = f'Text Proof — "{text}"'
    if skipped:
        title += f" (skipped: {', '.join(repr(c) for c in skipped)})"

    return FontContent(
        title=title,
        glyphs=glyphs,
        show_metrics=True,
    )


# ---------------------------------------------------------------------------
# Tool 6: generate_proof_sheet  →  font view
# ---------------------------------------------------------------------------


@font_tool(
    mcp,
    "generate_proof_sheet",
    description=(
        "Render all registered glyphs in a typographic proof sheet, grouped by category "
        "(uppercase, lowercase, numerals, punctuation). "
        "Each glyph is shown with typographic guide lines (baseline, x-height, cap-height). "
        "Use this to inspect overall proportions and spacing consistency across the full charset."
    ),
    read_only_hint=True,
)
async def generate_proof_sheet(
    sqar: float = 380.0,
    trap: float = 50.0,
    weight: float = 400.0,
) -> FontContent:
    """Render all registered glyphs grouped by category.

    Args:
        sqar:   Squareness axis 200–500 (default 380)
        trap:   Ink trap depth 0–100 (default 50)
        weight: CSS weight 100–900 (default 400 = Regular)
    """
    from chrishayuk_font.glyphs import GLYPH_REGISTRY
    from chrishayuk_font.metrics import FontParams

    sqar = validate_sqar(sqar)
    trap = validate_trap(trap)
    weight = validate_weight(weight)

    _ensure_glyphs_loaded()

    params = FontParams(weight=weight, sqar=sqar, trap=trap)
    glyphs = []
    seen: set[str] = set()

    # Render in category order, then any remaining glyphs alphabetically
    for category_members in GLYPH_CATEGORIES.values():
        for name in category_members:
            if name in GLYPH_REGISTRY and name not in seen:
                _, advance_width, draw_fn = GLYPH_REGISTRY[name]
                glyphs.append(glyph_to_font_content(draw_fn, params, name, advance_width))
                seen.add(name)

    for name in sorted(GLYPH_REGISTRY):
        if name not in seen:
            _, advance_width, draw_fn = GLYPH_REGISTRY[name]
            glyphs.append(glyph_to_font_content(draw_fn, params, name, advance_width))

    return FontContent(
        title=f"Proof Sheet — {len(glyphs)} glyphs · SQAR {sqar:.0f} · TRAP {trap:.0f} · wght {weight:.0f}",
        glyphs=glyphs,
        show_metrics=True,
    )


# ---------------------------------------------------------------------------
# Tool 7: compile_to_ufo  →  detail view
# ---------------------------------------------------------------------------


@detail_tool(
    mcp,
    "compile_to_ufo",
    description=(
        "Run the full parametric pipeline and compile a UFO font source file. "
        "FontParams → glyph draw functions → fontParts RFont → UFO on disk. "
        "Returns compilation details including the UFO path and glyph count."
    ),
)
async def compile_to_ufo(
    weight: float = 400.0,
    sqar: float = 380.0,
    trap: float = 50.0,
    output_dir: str = "sources",
) -> DetailContent:
    """Generate a UFO from the parametric pipeline.

    Args:
        weight:     CSS weight 100–900 (default 400)
        sqar:       Squareness 200–500 (default 380)
        trap:       Ink trap depth 0–100 (default 50)
        output_dir: Directory to write the .ufo package (default "sources")
    """
    from chrishayuk_font.builder import create_font, save_ufo
    from chrishayuk_font.glyphs import GLYPH_REGISTRY, build_all_glyphs
    from chrishayuk_font.metrics import FontParams

    weight = validate_weight(weight)
    sqar = validate_sqar(sqar)
    trap = validate_trap(trap)

    _ensure_glyphs_loaded()

    params = FontParams(weight=weight, sqar=sqar, trap=trap)
    font = create_font(params)
    build_all_glyphs(font, params)
    ufo_path = save_ufo(font, output_dir)

    glyph_count = len(GLYPH_REGISTRY)
    n = round(params.n, 4)

    return DetailContent(
        title="UFO Compiled Successfully",
        subtitle=f"{glyph_count} glyphs · SQAR {sqar:.0f} · wght {weight:.0f}",
        fields=[
            DetailField(label="UFO Path", value=str(ufo_path)),
            DetailField(label="Glyph Count", value=str(glyph_count)),
            DetailField(label="Glyphs", value=", ".join(sorted(GLYPH_REGISTRY.keys()))),
            DetailField(label="Family", value=font.info.familyName or ""),
            DetailField(label="Style", value=font.info.styleName or ""),
            DetailField(label="UPM", value=str(font.info.unitsPerEm)),
            DetailField(label="Weight", value=str(weight)),
            DetailField(label="SQAR", value=str(sqar)),
            DetailField(label="TRAP", value=str(trap)),
            DetailField(label="n (exponent)", value=str(n)),
        ],
    )


# ---------------------------------------------------------------------------
# Tool 8: list_glyphs  →  JSON view
# ---------------------------------------------------------------------------


@json_tool(
    mcp,
    "list_glyphs",
    description=(
        "List all available glyphs with unicode values, advance widths, and phase. "
        "Phase 0: H O M K S n o a g s. "
        "Phase 1 adds: i v t u r m b e f. "
        "Use this to discover available glyphs before calling build_proof_glyph."
    ),
    read_only_hint=True,
)
async def list_glyphs() -> JsonContent:
    """List all registered glyphs with metadata."""
    from chrishayuk_font.glyphs import GLYPH_REGISTRY

    _ensure_glyphs_loaded()

    glyphs_data: dict[str, dict] = {}
    for name, (unicode_val, advance_width, _) in sorted(GLYPH_REGISTRY.items()):
        phase = "Phase 0" if name in PHASE_0_GLYPHS else "Phase 1"
        category = next(
            (cat for cat, members in GLYPH_CATEGORIES.items() if name in members),
            "other",
        )
        glyphs_data[name] = {
            "unicode": hex(unicode_val),
            "unicode_char": chr(unicode_val),
            "advance_width": advance_width,
            "phase": phase,
            "category": category,
        }

    return JsonContent(
        title=f"Registered Glyphs ({len(glyphs_data)} total)",
        data={
            "glyph_count": len(glyphs_data),
            "glyphs": glyphs_data,
            "categories": GLYPH_CATEGORIES,
        },
        expand_depth=2,
        searchable=True,
    )


# ---------------------------------------------------------------------------
# Tool 9: compare_axis  →  font view
# ---------------------------------------------------------------------------

_AXIS_STEPS: dict[str, list[float]] = {
    "sqar": [200.0, 300.0, 380.0, 450.0, 500.0],
    "trap": [0.0, 25.0, 50.0, 75.0, 100.0],
    "weight": [300.0, 400.0, 500.0, 700.0, 900.0],
}


@font_tool(
    mcp,
    "compare_axis",
    description=(
        "Render a single glyph at multiple axis values side by side. "
        "axis='sqar' shows SQAR 200/300/380/450/500. "
        "axis='trap' shows TRAP 0/25/50/75/100. "
        "axis='weight' shows wght 300/400/500/700/900. "
        "steps controls how many positions to render (2–5, default 5)."
    ),
    read_only_hint=True,
)
async def compare_axis(
    glyph_name: str = "n",
    axis: str = "sqar",
    steps: int = 5,
) -> FontContent:
    """Render a glyph at multiple positions along a design axis.

    Args:
        glyph_name: any registered glyph name
        axis:  'sqar', 'trap', or 'weight'
        steps: number of axis positions to render (2–5)
    """
    from chrishayuk_font.glyphs import GLYPH_REGISTRY
    from chrishayuk_font.metrics import FontParams

    axis = axis.lower()
    if axis not in _AXIS_STEPS:
        raise ValueError(f"axis must be one of {list(_AXIS_STEPS)}, got {axis!r}")
    if not (2 <= steps <= 5):
        raise ValueError(f"steps must be between 2 and 5, got {steps}")

    _ensure_glyphs_loaded()
    glyph_name = validate_glyph_name(glyph_name)

    _, advance_width, draw_fn = GLYPH_REGISTRY[glyph_name]
    positions = _AXIS_STEPS[axis][:steps]

    glyphs = []
    for val in positions:
        if axis == "sqar":
            params = FontParams(sqar=val)
        elif axis == "trap":
            params = FontParams(trap=val)
        else:
            params = FontParams(weight=val)
        glyphs.append(glyph_to_font_content(draw_fn, params, glyph_name, advance_width))

    axis_label = axis.upper() if axis != "weight" else "wght"
    pos_str = "/".join(str(int(p)) for p in positions)

    return FontContent(
        title=f"Axis Comparison — {glyph_name}  {axis_label} [{pos_str}]",
        glyphs=glyphs,
        show_metrics=True,
    )


# ---------------------------------------------------------------------------
# Tool 10: compile_to_otf  →  detail view
# ---------------------------------------------------------------------------


@detail_tool(
    mcp,
    "compile_to_otf",
    description=(
        "Compile the full parametric pipeline directly to an OpenType (.otf) font file. "
        "Builds all registered glyphs at the given axis params, calls ufo2ft.compileOTF(), "
        "and saves the result. Returns the output path, glyph count, file size, and compile time."
    ),
)
async def compile_to_otf(
    weight: float = 400.0,
    sqar: float = 380.0,
    trap: float = 50.0,
    output_dir: str = "build",
) -> DetailContent:
    """Compile all registered glyphs to an OpenType font file.

    Args:
        weight:     CSS weight 100–900 (default 400)
        sqar:       Squareness 200–500 (default 380)
        trap:       Ink trap depth 0–100 (default 50)
        output_dir: Directory to write the .otf file (default "build")
    """
    from chrishayuk_font.metrics import FontParams

    weight = validate_weight(weight)
    sqar = validate_sqar(sqar)
    trap = validate_trap(trap)

    _ensure_glyphs_loaded()

    params = FontParams(weight=weight, sqar=sqar, trap=trap)
    info = compile_font_to_otf(params, output_dir)

    return DetailContent(
        title="OTF Compiled Successfully",
        subtitle=f"{info['glyph_count']} glyphs · {info['file_size_kb']} KB · {info['compile_time_s']}s",
        fields=[
            DetailField(label="OTF Path", value=info["otf_path"]),
            DetailField(label="Glyph Count", value=str(info["glyph_count"])),
            DetailField(label="File Size (KB)", value=str(info["file_size_kb"])),
            DetailField(label="Compile Time (s)", value=str(info["compile_time_s"])),
            DetailField(label="Weight", value=str(weight)),
            DetailField(label="SQAR", value=str(sqar)),
            DetailField(label="TRAP", value=str(trap)),
        ],
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    """Run the chuk-mcp-font server."""
    use_stdio = True

    if len(sys.argv) > 1 and sys.argv[1] in ("http", "--http"):
        use_stdio = False
        logger.warning("Starting chuk-mcp-font in HTTP mode")

    if use_stdio:
        logging.getLogger("chuk_mcp_server").setLevel(logging.ERROR)
        logging.getLogger("chuk_mcp_server.core").setLevel(logging.ERROR)
        logging.getLogger("chuk_mcp_server.stdio_transport").setLevel(logging.ERROR)

    mcp.run(stdio=use_stdio)


if __name__ == "__main__":
    main()
