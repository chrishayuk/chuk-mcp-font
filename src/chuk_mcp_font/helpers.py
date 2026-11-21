"""Pure helper functions for chuk-mcp-font — no I/O, fully unit-testable.

Responsibilities:
  - Input validation (raises ValueError on bad input)
  - SVG generation and base64 encoding
  - Font metrics to Pydantic model conversion
  - Glyph path collection via a minimal PointPen adapter
"""

from __future__ import annotations

import base64
from typing import Any

from chuk_mcp_font.models import (
    BACKGROUND_DARK,
    CHUK_TEAL,
    AxisDef,
    CurrentParams,
    FontAxes,
    FontInfo,
    FontMetrics,
)

# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------


def validate_sqar(sqar: float) -> float:
    """Validate SQAR is in [200, 500] and return as float."""
    if not (200.0 <= sqar <= 500.0):
        raise ValueError(f"sqar must be between 200 and 500, got {sqar}")
    return float(sqar)


def validate_trap(trap: float) -> float:
    """Validate TRAP is in [0, 100] and return as float."""
    if not (0.0 <= trap <= 100.0):
        raise ValueError(f"trap must be between 0 and 100, got {trap}")
    return float(trap)


def validate_weight(weight: float) -> float:
    """Validate CSS weight is in [100, 900] and return as float."""
    if not (100.0 <= weight <= 900.0):
        raise ValueError(f"weight must be between 100 and 900, got {weight}")
    return float(weight)


def validate_glyph_name(name: str) -> str:
    """Validate that glyph_name is a registered glyph.

    Must be called after glyph modules are loaded (_ensure_glyphs_loaded).
    """
    from chrishayuk_font.glyphs import GLYPH_REGISTRY

    if name not in GLYPH_REGISTRY:
        registered = sorted(GLYPH_REGISTRY.keys())
        raise ValueError(f"Unknown glyph {name!r}. Registered glyphs: {registered}")
    return name


# ---------------------------------------------------------------------------
# SVG helpers
# ---------------------------------------------------------------------------

_SVG_TEMPLATE = """\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" width="{w}" height="{h}">
  <rect width="{w}" height="{h}" fill="{bg}"/>
  {paths}
</svg>"""


def paths_to_svg(
    path_strings: list[str],
    fill: str = CHUK_TEAL,
    viewbox_width: float = 740,
    viewbox_height: float = 800,
    svg_width: int = 300,
    svg_height: int = 300,
) -> str:
    """Wrap SVG path strings in a complete document with y-axis flip transform.

    Font coordinates have y=0 at baseline increasing upward. SVG has y=0 at top,
    so a translate+scale transform is applied to all paths.
    """
    transform = f"translate(0 {viewbox_height}) scale(1 -1)"
    path_els = "\n  ".join(
        f'<path d="{d}" fill="{fill}" fill-rule="nonzero"/>' for d in path_strings
    )
    content = f'<g transform="{transform}">\n  {path_els}\n</g>'
    vb = f"0 0 {viewbox_width} {viewbox_height}"
    return _SVG_TEMPLATE.format(vb=vb, w=svg_width, h=svg_height, paths=content, bg=BACKGROUND_DARK)


def svg_to_data_uri(svg: str) -> str:
    """Encode an SVG string as a base64 data URI suitable for img src attributes."""
    b64 = base64.b64encode(svg.encode()).decode()
    return f"data:image/svg+xml;base64,{b64}"


# ---------------------------------------------------------------------------
# Font metrics → Pydantic model
# ---------------------------------------------------------------------------


def build_font_metrics(params: Any, advance_width: int | None = None) -> FontMetrics:
    """Convert a FontParams instance to a FontMetrics Pydantic model."""
    from chrishayuk_font.metrics import (
        ASCENDER,
        CAP_HEIGHT,
        CORNER_RADIUS,
        DESCENDER,
        SQAR_DEFAULT,
        SQAR_MAX,
        SQAR_MIN,
        TRAP_DEFAULT,
        TRAP_MAX,
        TRAP_MIN,
        TYPO_ASCENDER,
        TYPO_DESCENDER,
        UPM,
        WIN_ASCENT,
        WIN_DESCENT,
        X_HEIGHT,
    )

    font_info = FontInfo(
        family="chrishayuk sans",
        upm=UPM,
        ascender=ASCENDER,
        descender=DESCENDER,
        cap_height=CAP_HEIGHT,
        x_height=X_HEIGHT,
        x_height_ratio=round(X_HEIGHT / CAP_HEIGHT, 4),
        typo_ascender=TYPO_ASCENDER,
        typo_descender=TYPO_DESCENDER,
        win_ascent=WIN_ASCENT,
        win_descent=WIN_DESCENT,
        corner_radius=CORNER_RADIUS,
    )

    axes = FontAxes(
        wght=AxisDef(min=100, max=900, default=400),
        SQAR=AxisDef(
            min=SQAR_MIN,
            max=SQAR_MAX,
            default=SQAR_DEFAULT,
            note="superellipse exponent × 100",
        ),
        TRAP=AxisDef(
            min=TRAP_MIN,
            max=TRAP_MAX,
            default=TRAP_DEFAULT,
            note="ink trap depth 0=none 100=maximum",
        ),
        opsz=AxisDef(min=8, max=72, default=14),
    )

    current = CurrentParams(
        weight=params.weight,
        sqar=params.sqar,
        trap=params.trap,
        opsz=params.opsz,
        n=round(params.n, 4),
        stroke_width=round(params.stroke_width, 2),
        ink_trap_depth=round(params.ink_trap_depth, 4),
        advance_width=advance_width,
    )

    return FontMetrics(font=font_info, axes=axes, current_params=current)


# ---------------------------------------------------------------------------
# Glyph path collection — polygon approximation (legacy, used by gallery tools)
# ---------------------------------------------------------------------------


class RecordingPen:
    """Minimal PointPen that records contour points for SVG polygon conversion."""

    def __init__(self) -> None:
        self.paths: list[list[tuple[Any, ...]]] = []
        self._current: list[tuple[Any, ...]] = []

    def beginPath(self, **kwargs: Any) -> None:  # noqa: N802
        self._current = []

    def addPoint(  # noqa: N802
        self,
        pt: tuple[float, float],
        segmentType: str | None = None,  # noqa: N803
        smooth: bool = False,
        name: str | None = None,
        **kwargs: Any,
    ) -> None:
        self._current.append((pt, segmentType))

    def endPath(self) -> None:  # noqa: N802
        self.paths.append(list(self._current))


def collect_glyph_paths(draw_fn: Any, params: Any) -> list[list[tuple[float, float]]]:
    """Run a glyph draw function and return on-curve polygon paths.

    Only line and curve on-curve points are included; off-curve control points
    are omitted to give a reasonable polygon approximation for SVG rendering.
    """
    pen = RecordingPen()
    draw_fn(pen, params)
    result: list[list[tuple[float, float]]] = []
    for path in pen.paths:
        xy: list[tuple[float, float]] = [p[0] for p in path if p[1] in ("line", "curve")]
        if len(xy) >= 3:
            result.append(xy)
    return result


# ---------------------------------------------------------------------------
# SVG path pen — cubic bezier paths for the font view
# ---------------------------------------------------------------------------


def _pts_to_svg_d(
    pts: list[tuple[tuple[float, float], str | None]],
) -> str | None:
    """Convert a closed PointPen contour to an SVG path `d` string.

    Font coordinate system (y-up). The caller is responsible for applying a
    y-flip transform in the SVG element.

    Handles:
    - ``segmentType = "line"``  → ``L``
    - ``segmentType = "curve"`` with 2 off-curve predecessors → ``C``
    - Trailing off-curves that "wrap" from the last on-curve back to M
    """
    n = len(pts)
    if n == 0:
        return None

    # Locate the first on-curve point to use as the M anchor.
    start = next(
        (i for i, (_, st) in enumerate(pts) if st in ("line", "curve")),
        None,
    )
    if start is None:
        return None  # all off-curve — shouldn't happen in a valid glyph

    # Rotate so the first on-curve is at index 0.
    pts = pts[start:] + pts[:start]

    # Separate trailing off-curves: these belong to the close segment
    # (last on-curve → M).  They live after the last on-curve.
    trail_end = n
    trail_off: list[tuple[float, float]] = []
    while trail_end > 1 and pts[trail_end - 1][1] is None:
        trail_off.insert(0, pts[trail_end - 1][0])
        trail_end -= 1

    fx, fy = pts[0][0]
    cmds: list[str] = [f"M {fx:.2f} {fy:.2f}"]

    i = 1
    while i < trail_end:
        off: list[tuple[float, float]] = []
        while i < trail_end and pts[i][1] is None:
            off.append(pts[i][0])
            i += 1
        if i >= trail_end:
            break
        (ex, ey), st = pts[i]
        if len(off) == 2:
            c1x, c1y = off[0]
            c2x, c2y = off[1]
            cmds.append(f"C {c1x:.2f} {c1y:.2f} {c2x:.2f} {c2y:.2f} {ex:.2f} {ey:.2f}")
        else:
            cmds.append(f"L {ex:.2f} {ey:.2f}")
        i += 1

    # Emit close segment with any trailing off-curves back to M.
    if len(trail_off) == 2:
        c1x, c1y = trail_off[0]
        c2x, c2y = trail_off[1]
        cmds.append(f"C {c1x:.2f} {c1y:.2f} {c2x:.2f} {c2y:.2f} {fx:.2f} {fy:.2f}")

    cmds.append("Z")
    return " ".join(cmds)


class SvgPathPen:
    """PointPen adapter that records closed contours as SVG path ``d`` strings.

    Produces proper cubic bezier paths (``C`` commands) rather than the
    polygon approximation used by the legacy ``RecordingPen``.
    """

    def __init__(self) -> None:
        self.contours: list[str] = []
        self._pts: list[tuple[tuple[float, float], str | None]] = []

    def beginPath(self, **kwargs: Any) -> None:  # noqa: N802
        self._pts = []

    def addPoint(  # noqa: N802
        self,
        pt: tuple[float, float],
        segmentType: str | None = None,  # noqa: N803
        smooth: bool = False,
        name: str | None = None,
        **kwargs: Any,
    ) -> None:
        self._pts.append((pt, segmentType))

    def endPath(self) -> None:  # noqa: N802
        d = _pts_to_svg_d(self._pts)
        if d:
            self.contours.append(d)


def glyph_to_font_content(
    draw_fn: Any,
    params: Any,
    glyph_name: str,
    advance_width: int,
) -> Any:
    """Run a glyph draw function and return a ``FontGlyph`` Pydantic model.

    Uses ``SvgPathPen`` to capture proper cubic bezier contours rather than
    the polygon approximation used for gallery views.
    """
    from chuk_view_schemas.font import FontContour, FontGlyph
    from chrishayuk_font.metrics import ASCENDER, CAP_HEIGHT, DESCENDER, UPM, X_HEIGHT

    pen = SvgPathPen()
    draw_fn(pen, params)
    contours = [FontContour(d=d) for d in pen.contours]

    return FontGlyph(
        name=glyph_name,
        contours=contours,
        advance_width=advance_width,
        upm=UPM,
        ascender=ASCENDER,
        descender=DESCENDER,
        cap_height=CAP_HEIGHT,
        x_height=X_HEIGHT,
        sqar=float(params.sqar),
        trap=float(params.trap),
        weight=float(params.weight),
    )


def compile_font_to_otf(params: Any, output_dir: str) -> dict:
    """Build the parametric font and compile it to an OpenType (.otf) file.

    Steps: create RFont → add all glyphs → compile to OTF via ufo2ft → save.

    Returns a dict with keys:
        otf_path        — absolute path to the compiled .otf file
        glyph_count     — number of registered glyphs
        file_size_kb    — on-disk size of the OTF in kilobytes
        compile_time_s  — ufo2ft compilation time in seconds
    """
    import time
    from pathlib import Path

    import ufo2ft

    from chrishayuk_font.builder import create_font
    from chrishayuk_font.glyphs import GLYPH_REGISTRY, build_all_glyphs

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    font = create_font(params)
    build_all_glyphs(font, params)

    style = font.info.styleName or "Regular"
    otf_name = f"ChrishayukSans-{style.replace(' ', '')}.otf"
    otf_path = output_path / otf_name

    t0 = time.perf_counter()
    otf_font = ufo2ft.compileOTF(font.naked())
    elapsed = time.perf_counter() - t0

    otf_font.save(str(otf_path))

    return {
        "otf_path": str(otf_path),
        "glyph_count": len(GLYPH_REGISTRY),
        "file_size_kb": round(otf_path.stat().st_size / 1024, 1),
        "compile_time_s": round(elapsed, 3),
    }


def glyph_to_svg_doc(
    paths: list[list[tuple[float, float]]],
    advance_width: int,
    svg_width: int = 400,
    svg_height: int = 500,
) -> str:
    """Convert collected glyph paths to a complete SVG document.

    Applies y-axis flip so font coordinates (y up) render correctly in SVG (y down).
    """
    from chrishayuk_font.metrics import ASCENDER, DESCENDER

    total_h = ASCENDER - DESCENDER  # 1000 units
    margin = 20

    parts: list[str] = []
    for xy in paths:
        if len(xy) < 3:
            continue
        pts_str = " ".join(f"{p[0]:.1f},{total_h - p[1]:.1f}" for p in xy)
        parts.append(f'<polygon points="{pts_str}" fill="{CHUK_TEAL}" fill-opacity="0.85"/>')

    body = "\n  ".join(parts)
    vb = f"-{margin} 0 {advance_width + margin * 2} {total_h}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="{vb}" width="{svg_width}" height="{svg_height}">\n'
        f'  <rect x="-{margin}" y="0" width="{advance_width + margin * 2}" '
        f'height="{total_h}" fill="{BACKGROUND_DARK}"/>\n'
        f"  {body}\n"
        f"</svg>"
    )
