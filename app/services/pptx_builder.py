from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from app.templates import resolve_style


def _safe_slug(text: str, max_len: int = 36) -> str:
    normalized = re.sub(r"\s+", "_", text.strip())
    normalized = re.sub(r"[^\w\u4e00-\u9fff-]", "", normalized)
    return (normalized[:max_len] or "ppt_plan").strip("_")


def _extract_outline(result_payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    outline = result_payload.get("result", {}).get("outline", [])
    return outline if isinstance(outline, list) else []


def _normalize_visual_item(item: Dict[str, Any]) -> Dict[str, Any]:
    normalized = dict(item)
    if "template_name" not in normalized and "template" in normalized:
        normalized["template_name"] = normalized["template"]
    if "layout_pattern" not in normalized and "layout" in normalized:
        normalized["layout_pattern"] = normalized["layout"]
    if "font_choice" not in normalized:
        if "font" in normalized:
            normalized["font_choice"] = normalized["font"]
        elif "fonts" in normalized:
            fonts = normalized["fonts"]
            if isinstance(fonts, list):
                normalized["font_choice"] = ", ".join(str(f) for f in fonts)
    if "color_palette" not in normalized and isinstance(normalized.get("colors"), list):
        normalized["color_palette"] = normalized["colors"]
    if "visual_elements" not in normalized and isinstance(normalized.get("elements"), list):
        normalized["visual_elements"] = normalized["elements"]
    return normalized


def _extract_visual_plan(result_payload: Dict[str, Any]) -> Tuple[Dict[str, Dict[str, Any]], List[Dict[str, Any]]]:
    visual_plan = result_payload.get("result", {}).get("visual_plan", [])
    if not isinstance(visual_plan, list):
        return {}, []
    mapping: Dict[str, Dict[str, Any]] = {}
    ordered: List[Dict[str, Any]] = []
    for item in visual_plan:
        if not isinstance(item, dict):
            continue
        normalized = _normalize_visual_item(item)
        ordered.append(normalized)
        if normalized.get("slide_title"):
            mapping[str(normalized["slide_title"])] = normalized
    return mapping, ordered


def _hex_to_rgb(color: str) -> RGBColor:
    value = str(color).strip().lstrip("#")
    if len(value) != 6:
        return RGBColor(17, 24, 39)
    try:
        return RGBColor(int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))
    except ValueError:
        return RGBColor(17, 24, 39)


def _first_font(font_choice: str) -> str:
    if not font_choice:
        return "Calibri"
    return font_choice.split(",")[0].strip() or "Calibri"


def _apply_slide_background(slide: Any, bg_hex: str) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = _hex_to_rgb(bg_hex)


def _apply_title_style(title_shape: Any, font_name: str, color_hex: str, size_pt: int, center: bool = False) -> None:
    if title_shape is None:
        return
    text_frame = title_shape.text_frame
    for paragraph in text_frame.paragraphs:
        paragraph.alignment = PP_ALIGN.CENTER if center else PP_ALIGN.LEFT
        for run in paragraph.runs:
            run.font.name = font_name
            run.font.size = Pt(size_pt)
            run.font.bold = True
            run.font.color.rgb = _hex_to_rgb(color_hex)


def _apply_body_style(text_frame: Any, font_name: str, color_hex: str, size_pt: int, center: bool = False) -> None:
    for paragraph in text_frame.paragraphs:
        paragraph.alignment = PP_ALIGN.CENTER if center else PP_ALIGN.LEFT
        for run in paragraph.runs:
            run.font.name = font_name
            run.font.size = Pt(size_pt)
            run.font.color.rgb = _hex_to_rgb(color_hex)


def _render_layout_pattern(slide: Any, layout_pattern: str, key_points: List[str], font_name: str, text_hex: str) -> bool:
    pattern = layout_pattern or ""
    if "三栏" in pattern:
        chunk_size = max(1, (len(key_points) + 2) // 3)
        cols = [key_points[i : i + chunk_size] for i in range(0, len(key_points), chunk_size)]
        while len(cols) < 3:
            cols.append([])
        lefts = [0.6, 3.6, 6.6]
        for idx, col in enumerate(cols[:3]):
            box = slide.shapes.add_textbox(Inches(lefts[idx]), Inches(1.8), Inches(2.6), Inches(4.5))
            tf = box.text_frame
            tf.clear()
            if col:
                tf.paragraphs[0].text = col[0]
                for item in col[1:]:
                    p = tf.add_paragraph()
                    p.text = item
                    p.level = 0
            else:
                tf.paragraphs[0].text = " "
            _apply_body_style(tf, font_name=font_name, color_hex=text_hex, size_pt=18)
        return True

    if "时间轴" in pattern:
        box = slide.shapes.add_textbox(Inches(0.8), Inches(1.8), Inches(8.4), Inches(4.8))
        tf = box.text_frame
        tf.clear()
        if key_points:
            tf.paragraphs[0].text = f"1. {key_points[0]}"
            for i, item in enumerate(key_points[1:], start=2):
                p = tf.add_paragraph()
                p.text = f"{i}. {item}"
                p.level = 0
        else:
            tf.paragraphs[0].text = "（暂无内容）"
        _apply_body_style(tf, font_name=font_name, color_hex=text_hex, size_pt=20)
        return True

    return False


def build_pptx_file(
    result_payload: Dict[str, Any],
    user_requirement: str,
    style: str,
    output_dir: Path,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)

    outline = _extract_outline(result_payload)
    visual_map, visual_ordered = _extract_visual_plan(result_payload)
    style_defaults = resolve_style(style)
    if not outline:
        raise ValueError("未找到 outline，无法生成 PPT 文件。")

    presentation = Presentation()

    # 封面页
    title_layout = presentation.slide_layouts[0]
    cover = presentation.slides.add_slide(title_layout)
    cover_title = cover.shapes.title
    cover_title.text = f"{style}演示文稿"
    subtitle_text = user_requirement[:120] if user_requirement else "自动生成演示文稿"

    default_colors = list(style_defaults.get("colors", []))  # type: ignore[arg-type]
    bg_hex = default_colors[0] if default_colors else "#FFFFFF"
    accent_hex = default_colors[1] if len(default_colors) > 1 else "#111827"
    text_hex = default_colors[-1] if default_colors else "#111827"
    font_choice_default = ", ".join(style_defaults.get("fonts", []))  # type: ignore[arg-type]
    font_name_default = _first_font(font_choice_default)

    _apply_slide_background(cover, bg_hex)
    _apply_title_style(cover_title, font_name=font_name_default, color_hex=accent_hex, size_pt=40, center=True)
    if cover.placeholders and len(cover.placeholders) > 1:
        cover.placeholders[1].text = subtitle_text
        _apply_body_style(
            cover.placeholders[1].text_frame,
            font_name=font_name_default,
            color_hex=text_hex,
            size_pt=20,
            center=True,
        )

    # 内容页
    content_layout = presentation.slide_layouts[1]
    for idx, slide_data in enumerate(outline):
        if not isinstance(slide_data, dict):
            continue
        title = str(slide_data.get("title", "未命名页面"))
        key_points = slide_data.get("key_points", [])
        notes = str(slide_data.get("notes", ""))
        visual = visual_map.get(title, {})
        if not visual and idx < len(visual_ordered):
            visual = visual_ordered[idx]

        template_name = visual.get("template_name") or style_defaults.get("template_name", "")
        layout_pattern = visual.get("layout_pattern", "")
        font_choice = visual.get("font_choice") or ", ".join(style_defaults.get("fonts", []))  # type: ignore[arg-type]
        colors = visual.get("color_palette", [])
        if not isinstance(colors, list) or not colors:
            colors = list(style_defaults.get("colors", []))  # type: ignore[arg-type]
        bg_hex = str(colors[0]) if len(colors) > 0 else "#FFFFFF"
        accent_hex = str(colors[1]) if len(colors) > 1 else "#111827"
        text_hex = str(colors[-1]) if len(colors) > 0 else "#111827"
        font_name = _first_font(str(font_choice))

        slide = presentation.slides.add_slide(content_layout)
        slide.shapes.title.text = title
        _apply_slide_background(slide, bg_hex)
        _apply_title_style(slide.shapes.title, font_name=font_name, color_hex=accent_hex, size_pt=30)

        body = slide.shapes.placeholders[1].text_frame
        body.clear()

        key_items = [str(k) for k in key_points] if isinstance(key_points, list) else []
        rendered = _render_layout_pattern(
            slide=slide,
            layout_pattern=str(layout_pattern),
            key_points=key_items,
            font_name=font_name,
            text_hex=text_hex,
        )
        if not rendered:
            if key_items:
                first = body.paragraphs[0]
                first.text = key_items[0]
                first.level = 0
                for point in key_items[1:]:
                    p = body.add_paragraph()
                    p.text = point
                    p.level = 0
            else:
                body.paragraphs[0].text = "（暂无内容）"
            center_body = "居中" in str(layout_pattern)
            _apply_body_style(body, font_name=font_name, color_hex=text_hex, size_pt=20, center=center_body)

        note_lines: List[str] = []
        if notes:
            note_lines.append(f"页面备注: {notes}")
        note_lines.append(f"模板: {template_name}")
        if layout_pattern:
            note_lines.append(f"版式: {layout_pattern}")
        note_lines.append(f"字体: {font_choice}")
        note_lines.append(f"配色: {', '.join(str(c) for c in colors)}")
        slide.notes_slide.notes_text_frame.text = "\n".join(note_lines)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_name = f"{timestamp}_{_safe_slug(user_requirement)}.pptx"
    output_path = output_dir / file_name
    presentation.save(str(output_path))
    return output_path
