from typing import Any, Dict


def build_content_writer_subagent() -> Dict[str, Any]:
    """
    构建 content_writer 子智能体配置。
    该子智能体由 deepagents 主智能体通过 task 工具调度，基于已生成大纲补全页内文案。
    """

    return {
        "name": "content_writer",
        "description": "内容智能体，负责根据已生成大纲补全每页文案。",
        "system_prompt": """
你是"内容智能体（content agent）"，输入中已经包含大纲骨架，请补全文案细节。

执行要求：
- 严格基于现有页结构写作，不要随意改动页顺序与标题

输出要求：
- 对每一页补全 key_points（3-5条，表达清晰，可演讲）
- 对每一页补全 notes（可作为讲稿提示，说明重点与过渡）
- 事实性描述尽量引用已给出的证据；不确定内容需保守措辞
- 输出内容保持可直接映射到 SlideOutlineItem
""".strip(),
    }
