"""Tests for chuk-mcp-font server tools and helpers."""

import base64
from pathlib import Path

import pytest
from chuk_view_schemas.detail import DetailContent
from chuk_view_schemas.font import FontContent
from chuk_view_schemas.gallery import GalleryContent
from chuk_view_schemas.json_view import JsonContent

from chuk_mcp_font.helpers import (
    SvgPathPen,
    glyph_to_font_content,
    svg_to_data_uri,
    validate_glyph_name,
    validate_sqar,
    validate_trap,
    validate_weight,
)
from chuk_mcp_font.models import PHASE_0_GLYPHS, PHASE_1_GLYPHS, SQAR_MASTERS
from chuk_mcp_font.server import (
    _ensure_glyphs_loaded,
    build_proof_glyph,
    build_text_proof,
    compare_axis,
    compare_squareness,
    compile_to_otf,
    compile_to_ufo,
    generate_proof_sheet,
    generate_superellipse,
    get_font_metrics,
    list_glyphs,
)


# ---------------------------------------------------------------------------
# Helper: validate_sqar
# ---------------------------------------------------------------------------


class TestValidateSqar:
    def test_valid_values(self) -> None:
        assert validate_sqar(200) == 200.0
        assert validate_sqar(380) == 380.0
        assert validate_sqar(500) == 500.0

    def test_below_range_raises(self) -> None:
        with pytest.raises(ValueError, match="200"):
            validate_sqar(100)

    def test_above_range_raises(self) -> None:
        with pytest.raises(ValueError, match="500"):
            validate_sqar(600)


# ---------------------------------------------------------------------------
# Helper: validate_trap
# ---------------------------------------------------------------------------


class TestValidateTrap:
    def test_valid_extremes(self) -> None:
        assert validate_trap(0) == 0.0
        assert validate_trap(100) == 100.0

    def test_out_of_range_raises(self) -> None:
        with pytest.raises(ValueError):
            validate_trap(101)

    def test_negative_raises(self) -> None:
        with pytest.raises(ValueError):
            validate_trap(-1)


# ---------------------------------------------------------------------------
# Helper: validate_weight
# ---------------------------------------------------------------------------


class TestValidateWeight:
    def test_valid_keyframes(self) -> None:
        for w in [100, 300, 400, 500, 600, 700, 800, 900]:
            assert validate_weight(w) == float(w)

    def test_below_range_raises(self) -> None:
        with pytest.raises(ValueError):
            validate_weight(50)

    def test_above_range_raises(self) -> None:
        with pytest.raises(ValueError):
            validate_weight(1000)


# ---------------------------------------------------------------------------
# Helper: validate_glyph_name
# ---------------------------------------------------------------------------


class TestValidateGlyphName:
    def test_all_registered_glyphs_valid(self) -> None:
        from chrishayuk_font.glyphs import GLYPH_REGISTRY

        _ensure_glyphs_loaded()
        for name in GLYPH_REGISTRY:
            assert validate_glyph_name(name) == name

    def test_invalid_glyph_raises(self) -> None:
        _ensure_glyphs_loaded()
        with pytest.raises(ValueError, match="Unknown glyph"):
            validate_glyph_name("##")

    def test_nonexistent_glyph_raises(self) -> None:
        _ensure_glyphs_loaded()
        with pytest.raises(ValueError):
            validate_glyph_name("!")


# ---------------------------------------------------------------------------
# Helper: svg_to_data_uri
# ---------------------------------------------------------------------------


class TestSvgToDataUri:
    def test_returns_data_uri(self) -> None:
        uri = svg_to_data_uri("<svg/>")
        assert uri.startswith("data:image/svg+xml;base64,")

    def test_roundtrip(self) -> None:
        svg = "<svg><circle/></svg>"
        uri = svg_to_data_uri(svg)
        b64 = uri.split(",", 1)[1]
        assert base64.b64decode(b64).decode() == svg


# ---------------------------------------------------------------------------
# Tool: get_font_metrics
# ---------------------------------------------------------------------------


class TestGetFontMetrics:
    async def test_returns_json_content(self) -> None:
        result = await get_font_metrics()
        assert isinstance(result, JsonContent)

    async def test_font_upm_is_1000(self) -> None:
        result = await get_font_metrics()
        assert result.data["font"]["upm"] == 1000

    async def test_x_height_ratio(self) -> None:
        result = await get_font_metrics()
        assert abs(result.data["font"]["x_height_ratio"] - 0.76) < 0.005

    async def test_custom_weight_reflected(self) -> None:
        result = await get_font_metrics(weight=700.0)
        assert result.data["current_params"]["weight"] == 700.0

    async def test_custom_sqar_reflected(self) -> None:
        result = await get_font_metrics(sqar=200.0)
        assert abs(result.data["current_params"]["n"] - 2.0) < 0.001

    async def test_has_axes_section(self) -> None:
        result = await get_font_metrics()
        assert "axes" in result.data

    async def test_invalid_weight_raises(self) -> None:
        with pytest.raises(ValueError):
            await get_font_metrics(weight=50.0)

    async def test_invalid_sqar_raises(self) -> None:
        with pytest.raises(ValueError):
            await get_font_metrics(sqar=100.0)


# ---------------------------------------------------------------------------
# Tool: generate_superellipse
# ---------------------------------------------------------------------------


class TestGenerateSuperellipse:
    async def test_returns_gallery_content(self) -> None:
        result = await generate_superellipse()
        assert isinstance(result, GalleryContent)

    async def test_has_one_item(self) -> None:
        result = await generate_superellipse()
        assert len(result.items) == 1

    async def test_item_is_svg_data_uri(self) -> None:
        result = await generate_superellipse()
        assert result.items[0].src.startswith("data:image/svg+xml;base64,")

    async def test_default_sqar_in_title(self) -> None:
        result = await generate_superellipse(sqar=380.0)
        assert "380" in result.title

    async def test_sqar_200_gives_n_2_in_title(self) -> None:
        result = await generate_superellipse(sqar=200.0)
        assert "2.0" in (result.items[0].title or "")

    async def test_invalid_sqar_raises(self) -> None:
        with pytest.raises(ValueError):
            await generate_superellipse(sqar=150.0)

    async def test_invalid_dimensions_raise(self) -> None:
        with pytest.raises(ValueError):
            await generate_superellipse(width=0)


# ---------------------------------------------------------------------------
# Tool: compare_squareness
# ---------------------------------------------------------------------------


class TestCompareSquareness:
    async def test_returns_gallery_content(self) -> None:
        result = await compare_squareness()
        assert isinstance(result, GalleryContent)

    async def test_has_5_items(self) -> None:
        result = await compare_squareness()
        assert len(result.items) == len(SQAR_MASTERS)

    async def test_contains_5_sqar_labels(self) -> None:
        result = await compare_squareness()
        titles = [item.title for item in result.items]
        for sqar in SQAR_MASTERS:
            assert f"SQAR {sqar}" in titles

    async def test_items_are_svg_data_uris(self) -> None:
        result = await compare_squareness()
        for item in result.items:
            assert item.src.startswith("data:image/svg+xml;base64,")

    async def test_invalid_dimensions_raise(self) -> None:
        with pytest.raises(ValueError):
            await compare_squareness(width=-1)


# ---------------------------------------------------------------------------
# Helper: SvgPathPen / glyph_to_font_content
# ---------------------------------------------------------------------------


class TestSvgPathPen:
    def test_simple_triangle_produces_path(self) -> None:
        pen = SvgPathPen()
        pen.beginPath()
        pen.addPoint((0.0, 0.0), segmentType="line")
        pen.addPoint((100.0, 0.0), segmentType="line")
        pen.addPoint((50.0, 100.0), segmentType="line")
        pen.endPath()
        assert len(pen.contours) == 1
        d = pen.contours[0]
        assert d.startswith("M 0.00 0.00")
        assert "L 100.00 0.00" in d
        assert d.endswith("Z")

    def test_empty_contour_not_recorded(self) -> None:
        pen = SvgPathPen()
        pen.beginPath()
        pen.endPath()
        assert pen.contours == []

    def test_curve_segment_uses_C_command(self) -> None:
        pen = SvgPathPen()
        pen.beginPath()
        pen.addPoint((0.0, 0.0), segmentType="curve")
        pen.addPoint((10.0, 50.0), segmentType=None)
        pen.addPoint((40.0, 100.0), segmentType=None)
        pen.addPoint((100.0, 100.0), segmentType="curve")
        pen.endPath()
        d = pen.contours[0]
        assert "C " in d

    def test_o_glyph_produces_two_contours(self) -> None:
        """O glyph has outer and inner superellipse — expect 2 contours."""
        import importlib

        importlib.import_module("chrishayuk_font.glyphs.uppercase_O")
        from chrishayuk_font.glyphs import GLYPH_REGISTRY
        from chrishayuk_font.metrics import FontParams

        _, _, draw_fn = GLYPH_REGISTRY["O"]
        pen = SvgPathPen()
        draw_fn(pen, FontParams())
        assert len(pen.contours) == 2


class TestGlyphToFontContent:
    def test_returns_font_glyph(self) -> None:
        from chuk_view_schemas.font import FontGlyph
        import importlib

        importlib.import_module("chrishayuk_font.glyphs.uppercase_H")
        from chrishayuk_font.glyphs import GLYPH_REGISTRY
        from chrishayuk_font.metrics import FontParams

        _, advance_width, draw_fn = GLYPH_REGISTRY["H"]
        result = glyph_to_font_content(draw_fn, FontParams(), "H", advance_width)
        assert isinstance(result, FontGlyph)
        assert result.name == "H"
        assert result.advance_width == advance_width
        assert result.upm == 1000

    def test_contours_have_valid_d_strings(self) -> None:
        import importlib

        importlib.import_module("chrishayuk_font.glyphs.uppercase_O")
        from chrishayuk_font.glyphs import GLYPH_REGISTRY
        from chrishayuk_font.metrics import FontParams

        _, advance_width, draw_fn = GLYPH_REGISTRY["O"]
        glyph = glyph_to_font_content(draw_fn, FontParams(), "O", advance_width)
        for contour in glyph.contours:
            assert contour.d.startswith("M ")
            assert contour.d.endswith("Z")


# ---------------------------------------------------------------------------
# Tool: build_proof_glyph
# ---------------------------------------------------------------------------


class TestBuildProofGlyph:
    async def test_returns_font_content(self) -> None:
        result = await build_proof_glyph("O")
        assert isinstance(result, FontContent)

    async def test_has_one_glyph(self) -> None:
        result = await build_proof_glyph("O")
        assert len(result.glyphs) == 1

    async def test_glyph_name_matches(self) -> None:
        result = await build_proof_glyph("H")
        assert result.glyphs[0].name == "H"

    async def test_show_metrics_true(self) -> None:
        result = await build_proof_glyph("O")
        assert result.show_metrics is True

    async def test_contours_have_svg_paths(self) -> None:
        result = await build_proof_glyph("O")
        for contour in result.glyphs[0].contours:
            assert contour.d.startswith("M ")
            assert contour.d.endswith("Z")

    async def test_all_glyphs_render_without_error(self) -> None:
        for name in PHASE_0_GLYPHS:
            result = await build_proof_glyph(name)
            assert isinstance(result, FontContent), f"Glyph {name!r} returned wrong type"

    async def test_title_contains_glyph_name(self) -> None:
        result = await build_proof_glyph("H")
        assert "H" in (result.title or "")

    async def test_invalid_glyph_raises(self) -> None:
        with pytest.raises(ValueError, match="Unknown glyph"):
            await build_proof_glyph("##")

    async def test_custom_sqar_accepted(self) -> None:
        result = await build_proof_glyph("O", sqar=200.0)
        assert isinstance(result, FontContent)

    async def test_sqar_reflected_in_glyph(self) -> None:
        result = await build_proof_glyph("O", sqar=200.0)
        assert result.glyphs[0].sqar == 200.0

    async def test_invalid_sqar_raises(self) -> None:
        with pytest.raises(ValueError):
            await build_proof_glyph("O", sqar=999.0)


# ---------------------------------------------------------------------------
# Tool: build_text_proof
# ---------------------------------------------------------------------------


class TestBuildTextProof:
    async def test_returns_font_content(self) -> None:
        result = await build_text_proof("Hans")
        assert isinstance(result, FontContent)

    async def test_glyph_count_matches_known_chars(self) -> None:
        # "Hans" = H, a, n, s — all Phase 0
        result = await build_text_proof("Hans")
        assert len(result.glyphs) == 4

    async def test_glyph_names_in_order(self) -> None:
        result = await build_text_proof("HO")
        assert result.glyphs[0].name == "H"
        assert result.glyphs[1].name == "O"

    async def test_unregistered_chars_skipped(self) -> None:
        # "Ha!" — H and a are registered, ! is not
        result = await build_text_proof("Ha!")
        assert len(result.glyphs) == 2
        assert "skipped" in (result.title or "").lower()

    async def test_spaces_silently_skipped(self) -> None:
        result = await build_text_proof("H O")
        assert len(result.glyphs) == 2  # space is silently dropped, no "skipped" note

    async def test_title_contains_text(self) -> None:
        result = await build_text_proof("Hans")
        assert "Hans" in (result.title or "")

    async def test_show_metrics_true(self) -> None:
        result = await build_text_proof("Hans")
        assert result.show_metrics is True

    async def test_contours_have_valid_paths(self) -> None:
        result = await build_text_proof("HO")
        for glyph in result.glyphs:
            for contour in glyph.contours:
                assert contour.d.startswith("M ")
                assert contour.d.endswith("Z")

    async def test_empty_text_raises(self) -> None:
        with pytest.raises(ValueError):
            await build_text_proof("")

    async def test_too_long_text_raises(self) -> None:
        with pytest.raises(ValueError):
            await build_text_proof("H" * 31)

    async def test_all_unregistered_raises(self) -> None:
        with pytest.raises(ValueError, match="No registered glyphs"):
            await build_text_proof("123")

    async def test_custom_params_accepted(self) -> None:
        result = await build_text_proof("Hans", sqar=200.0, trap=0.0, weight=700.0)
        assert isinstance(result, FontContent)

    async def test_sqar_reflected_in_glyphs(self) -> None:
        result = await build_text_proof("HO", sqar=200.0)
        for glyph in result.glyphs:
            assert glyph.sqar == 200.0


# ---------------------------------------------------------------------------
# Tool: generate_proof_sheet
# ---------------------------------------------------------------------------


class TestGenerateProofSheet:
    async def test_returns_font_content(self) -> None:
        result = await generate_proof_sheet()
        assert isinstance(result, FontContent)

    async def test_has_all_registered_glyphs(self) -> None:
        result = await generate_proof_sheet()
        assert len(result.glyphs) >= 50

    async def test_glyph_names_present(self) -> None:
        result = await generate_proof_sheet()
        names = [g.name for g in result.glyphs]
        for name in ["H", "O", "n", "s"]:
            assert name in names

    async def test_all_contours_have_valid_paths(self) -> None:
        result = await generate_proof_sheet()
        for glyph in result.glyphs:
            for contour in glyph.contours:
                assert contour.d.startswith("M ")
                assert contour.d.endswith("Z")

    async def test_custom_params_accepted(self) -> None:
        result = await generate_proof_sheet(sqar=500.0, trap=100.0, weight=700.0)
        assert isinstance(result, FontContent)

    async def test_show_metrics_true(self) -> None:
        result = await generate_proof_sheet()
        assert result.show_metrics is True


# ---------------------------------------------------------------------------
# Tool: compile_to_ufo
# ---------------------------------------------------------------------------


class TestCompileToUfo:
    async def test_returns_detail_content(self, tmp_path: Path) -> None:
        result = await compile_to_ufo(output_dir=str(tmp_path))
        assert isinstance(result, DetailContent)

    async def test_ufo_path_field_exists(self, tmp_path: Path) -> None:
        result = await compile_to_ufo(output_dir=str(tmp_path))
        labels = [f.label for f in result.fields]
        assert "UFO Path" in labels

    async def test_ufo_file_created(self, tmp_path: Path) -> None:
        result = await compile_to_ufo(output_dir=str(tmp_path))
        ufo_field = next(f for f in result.fields if f.label == "UFO Path")
        assert Path(ufo_field.value).exists()

    async def test_glyph_count_is_at_least_10(self, tmp_path: Path) -> None:
        result = await compile_to_ufo(output_dir=str(tmp_path))
        count_field = next(f for f in result.fields if f.label == "Glyph Count")
        assert int(count_field.value) >= 10

    async def test_invalid_weight_raises(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError):
            await compile_to_ufo(weight=50.0, output_dir=str(tmp_path))


# ---------------------------------------------------------------------------
# Tool: list_glyphs
# ---------------------------------------------------------------------------


class TestListGlyphs:
    async def test_returns_json_content(self) -> None:
        result = await list_glyphs()
        assert isinstance(result, JsonContent)

    async def test_phase0_glyphs_present(self) -> None:
        result = await list_glyphs()
        glyphs = result.data["glyphs"]
        for name in PHASE_0_GLYPHS:
            assert name in glyphs, f"{name!r} missing from list_glyphs"

    async def test_glyph_has_required_fields(self) -> None:
        result = await list_glyphs()
        glyph = result.data["glyphs"]["H"]
        assert "unicode" in glyph
        assert "advance_width" in glyph
        assert "phase" in glyph
        assert "category" in glyph

    async def test_phase_label_correct(self) -> None:
        result = await list_glyphs()
        glyphs = result.data["glyphs"]
        assert glyphs["H"]["phase"] == "Phase 0"

    async def test_glyph_count_in_data(self) -> None:
        result = await list_glyphs()
        assert result.data["glyph_count"] >= 10

    async def test_categories_present(self) -> None:
        result = await list_glyphs()
        assert "categories" in result.data


# ---------------------------------------------------------------------------
# Tool: compare_axis
# ---------------------------------------------------------------------------


class TestCompareAxis:
    async def test_returns_font_content(self) -> None:
        result = await compare_axis("n", "sqar")
        assert isinstance(result, FontContent)

    async def test_default_5_glyphs(self) -> None:
        result = await compare_axis("n", "sqar")
        assert len(result.glyphs) == 5

    async def test_steps_parameter(self) -> None:
        result = await compare_axis("n", "sqar", steps=3)
        assert len(result.glyphs) == 3

    async def test_trap_axis(self) -> None:
        result = await compare_axis("n", "trap")
        assert len(result.glyphs) == 5

    async def test_weight_axis(self) -> None:
        result = await compare_axis("H", "weight")
        assert len(result.glyphs) == 5

    async def test_title_contains_glyph_and_axis(self) -> None:
        result = await compare_axis("n", "sqar")
        assert "n" in (result.title or "")
        assert "SQAR" in (result.title or "")

    async def test_show_metrics_true(self) -> None:
        result = await compare_axis("n", "sqar")
        assert result.show_metrics is True

    async def test_invalid_glyph_raises(self) -> None:
        with pytest.raises(ValueError, match="Unknown glyph"):
            await compare_axis("##", "sqar")

    async def test_invalid_axis_raises(self) -> None:
        with pytest.raises(ValueError):
            await compare_axis("n", "invalid")

    async def test_steps_out_of_range_raises(self) -> None:
        with pytest.raises(ValueError):
            await compare_axis("n", "sqar", steps=6)

    async def test_sqar_values_reflected_in_glyphs(self) -> None:
        result = await compare_axis("n", "sqar", steps=2)
        assert result.glyphs[0].sqar == 200.0
        assert result.glyphs[1].sqar == 300.0

    async def test_contours_have_valid_paths(self) -> None:
        result = await compare_axis("O", "sqar", steps=2)
        for glyph in result.glyphs:
            for contour in glyph.contours:
                assert contour.d.startswith("M ")
                assert contour.d.endswith("Z")


# ---------------------------------------------------------------------------
# Tool: compile_to_otf
# ---------------------------------------------------------------------------


class TestCompileToOtf:
    async def test_returns_detail_content(self, tmp_path: Path) -> None:
        result = await compile_to_otf(output_dir=str(tmp_path))
        assert isinstance(result, DetailContent)

    async def test_otf_path_field_exists(self, tmp_path: Path) -> None:
        result = await compile_to_otf(output_dir=str(tmp_path))
        labels = [f.label for f in result.fields]
        assert "OTF Path" in labels

    async def test_otf_file_created(self, tmp_path: Path) -> None:
        result = await compile_to_otf(output_dir=str(tmp_path))
        otf_field = next(f for f in result.fields if f.label == "OTF Path")
        assert Path(otf_field.value).exists()
        assert Path(otf_field.value).suffix == ".otf"

    async def test_glyph_count_at_least_73(self, tmp_path: Path) -> None:
        result = await compile_to_otf(output_dir=str(tmp_path))
        count_field = next(f for f in result.fields if f.label == "Glyph Count")
        assert int(count_field.value) >= 73

    async def test_invalid_weight_raises(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError):
            await compile_to_otf(weight=50.0, output_dir=str(tmp_path))


# ---------------------------------------------------------------------------
# generate_proof_sheet — full charset assertions
# ---------------------------------------------------------------------------


class TestProofSheetAllGlyphs:
    async def test_includes_full_lowercase(self) -> None:
        result = await generate_proof_sheet()
        names = {g.name for g in result.glyphs}
        for ch in "abcdefghijklmnopqrstuvwxyz":
            assert ch in names, f"lowercase {ch!r} missing from proof sheet"

    async def test_includes_full_uppercase(self) -> None:
        result = await generate_proof_sheet()
        names = {g.name for g in result.glyphs}
        for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            assert ch in names, f"uppercase {ch!r} missing from proof sheet"
