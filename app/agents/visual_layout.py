import json
from typing import Any, Dict

from langchain_core.tools import tool

from app.templates import resolve_style


def build_visual_layout_subagent() -> Dict[str, Any]:
    """
    构建 visual_layout 子智能体配置。
    该子智能体由 deepagents 主智能体通过 task 工具调度，基于 LLM + 样式工具输出视觉方案。
    """

    @tool("resolve_style_template")
    def resolve_style_template(style: str) -> str:
        """根据风格名称返回模板、字体、配色和视觉元素配置。"""
        style_config = resolve_style(style)
        return json.dumps(style_config, ensure_ascii=False)

    return {
        "name": "visual_layout",
        "description": "视觉与排版智能体，负责模板匹配、版式设计、字体配色优化。",
        "system_prompt": """
你是视觉与排版智能体。请根据用户风格和大纲内容，输出每页视觉设计方案。

执行要求：
- 必须先调用 resolve_style_template 获取风格配置，再进行版式设计
- 每页输出字段：slide_title/template_name/layout_pattern/font_choice/color_palette/visual_elements
- 版式要与该页信息密度匹配（如：流程页优先时间轴或步骤图，结论页优先关键结论+行动清单）
- 全局保持风格一致、层级清晰、阅读负担低
- 输出结果需可直接映射到 LayoutSuggestion
""".strip(),
        "tools": [resolve_style_template],
    }
