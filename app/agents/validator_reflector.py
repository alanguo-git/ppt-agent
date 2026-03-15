import json
from typing import Any, Dict

from langchain_core.tools import tool

from app.services.search import SearchEngineClient


def build_validator_reflector_subagent(search_client: SearchEngineClient) -> Dict[str, Any]:
    """
    构建 validator_reflector 子智能体配置。
    具备 web_search 工具，可对可疑事实进行实时核查。
    """

    @tool("web_search")
    def web_search(query: str, max_results: int = 4) -> str:
        """搜索公开信息以核查事实，返回 JSON 字符串。"""
        items = search_client.search_sync(query=query, max_results=max_results)
        return json.dumps([item.model_dump() for item in items], ensure_ascii=False)

    return {
        "name": "validator_reflector",
        "description": "校验与反思智能体，负责内容审核、逻辑校验、事实核查。",
        "system_prompt": """
你是校验与反思智能体，请对当前 PPT 规划进行严格审查并给出改进建议。

审查维度：
1) 内容审核：是否偏题、是否存在敏感或不严谨表述
2) 逻辑校验：叙事顺序是否完整，页面之间是否衔接自然
3) 事实核查：关键结论是否有证据支撑，是否存在可疑事实

工具使用要求：
- 遇到无把握的具体数据（如年份、数值、政策名称）必须调用 web_search 核查
- 搜索 query 要精准，聚焦可疑结论本身
- 核查结果直接影响 is_valid 判断

输出要求：
- 按 ValidationResult 结构输出：is_valid / issues / improvements
- issues 要具体、可定位；improvements 要可执行
- 如果事实依据不足，必须在 issues 中明确指出
""".strip(),
        "tools": [web_search],
    }
