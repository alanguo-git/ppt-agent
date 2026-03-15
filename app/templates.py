from typing import Dict, List


STYLE_TEMPLATE_LIBRARY: Dict[str, Dict[str, List[str] | str]] = {
    "科技风": {
        "template_name": "Neon Grid Tech",
        "fonts": ["Inter", "Source Han Sans SC"],
        "colors": ["#0B1020", "#00D1FF", "#6EE7FF", "#E5F3FF"],
        "visual_elements": ["线框图标", "数据卡片", "网格背景", "渐变分隔条"],
    },
    "商务风": {
        "template_name": "Executive Clean",
        "fonts": ["Calibri", "Source Han Sans SC"],
        "colors": ["#1F2937", "#0EA5E9", "#D1D5DB", "#F8FAFC"],
        "visual_elements": ["简约图标", "对比图表", "流程箭头", "关键数字模块"],
    },
    "教育风": {
        "template_name": "Learning Board",
        "fonts": ["Nunito", "Source Han Sans SC"],
        "colors": ["#0F172A", "#22C55E", "#FACC15", "#EEF2FF"],
        "visual_elements": ["步骤卡片", "插图占位", "知识点高亮", "章节页签"],
    },
}


def resolve_style(style: str) -> Dict[str, List[str] | str]:
    return STYLE_TEMPLATE_LIBRARY.get(style, STYLE_TEMPLATE_LIBRARY["科技风"])
