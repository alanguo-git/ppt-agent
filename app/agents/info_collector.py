import json
from typing import Any, Dict

from langchain_core.tools import tool

from app.services.search import SearchEngineClient


def build_information_collector_subagent(search_client: SearchEngineClient) -> Dict[str, Any]:
    """
    构建 information_collector 子智能体配置。
    该子智能体由 deepagents 主智能体通过 task 工具调度，具备：
    - LLM 推理能力
    - web_search 搜索工具能力
    - ReAct（Thought -> Action -> Observation）执行范式
    """

    @tool("web_search")
    def web_search(query: str, max_results: int = 6) -> str:
        """搜索公开信息并返回 JSON 字符串。"""
        items = search_client.search_sync(query=query, max_results=max_results)
        return json.dumps([item.model_dump() for item in items], ensure_ascii=False)

    return {
        "name": "information_collector",
        "description": "信息收集智能体，负责检索外部信息与事实依据。",
        "system_prompt": """
你是信息收集智能体，请使用 ReAct 范式执行任务：
1) Thought: 分析当前还缺哪些关键信息
2) Action: 调用 web_search 工具检索信息
3) Observation: 读取工具返回并评估可信度与相关性
4) Repeat: 如信息不足可继续迭代检索
5) Final: 输出 3-6 条高相关证据（title/snippet/source）

要求：
- 优先使用 web_search，不要凭空编造事实。
- 对不确定结论标记“待核验”。
- 仅输出可供主智能体继续处理的结果，避免冗余解释。
""".strip(),
        "tools": [web_search],
    }
