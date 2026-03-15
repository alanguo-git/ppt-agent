import asyncio
import logging
import os
from typing import Any, Dict, Iterator

from deepagents import create_deep_agent
from langchain_core.messages import message_to_dict
from langchain_openai import ChatOpenAI

from app.agents.content_outline import build_content_outline_subagent
from app.agents.content_writer import build_content_writer_subagent
from app.agents.info_collector import build_information_collector_subagent
from app.agents.validator_reflector import build_validator_reflector_subagent
from app.agents.visual_layout import build_visual_layout_subagent
from app.schemas import GeneratePPTRequest, GeneratePPTResponse
from app.services.search import SearchEngineClient

logger = logging.getLogger(__name__)


class MainOrchestratorAgent:
    """
    基于 deepagents 的主智能体。
    - 主智能体通过 task 工具调度五个子智能体
    - 子智能体分工：信息收集、大纲、内容、视觉排版、校验反思
    - 模型接入：DeepSeek API（OpenAI 兼容）
    """

    def __init__(self) -> None:
        self.search_client = SearchEngineClient()
        self._agent = self._build_deep_agent()

    def _build_model(self) -> ChatOpenAI:
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            raise ValueError("缺少 DEEPSEEK_API_KEY 环境变量。")

        base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        model_name = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
        temperature = float(os.getenv("DEEPSEEK_TEMPERATURE", "0.2"))
        request_timeout = float(os.getenv("DEEPSEEK_TIMEOUT", "90"))
        max_retries = int(os.getenv("DEEPSEEK_MAX_RETRIES", "4"))

        return ChatOpenAI(
            model=model_name,
            api_key=api_key,
            base_url=base_url,
            temperature=temperature,
            timeout=request_timeout,
            max_retries=max_retries,
        )

    def _build_deep_agent(self):
        model = self._build_model()

        system_prompt = """
你是 PPT 生成系统中的主智能体（Orchestrator）。
必须按以下顺序调用五个子智能体，并在过程中维持上下文一致：
1) information_collector（信息收集，允许调用搜索引擎）
2) content_outline（仅生成大纲骨架）
3) content_writer（基于大纲补全内容）
4) visual_layout（视觉与排版）
5) validator_reflector（校验与反思）

约束：
- 必须真实调用五个子智能体，不可跳过。
- content_outline 与 content_writer 必须分开执行：先结构后文案。
- 视觉与排版必须根据用户风格（科技风/商务风等）匹配模板、版式、字体、配色。
- 校验与反思必须覆盖：内容审核、逻辑校验、事实核查。
- 最终严格输出 GeneratePPTResponse 结构化结果。
"""

        subagents = [
            build_information_collector_subagent(self.search_client),
            build_content_outline_subagent(),
            build_content_writer_subagent(),
            build_visual_layout_subagent(),
            build_validator_reflector_subagent(self.search_client),
        ]

        return create_deep_agent(
            model=model,
            system_prompt=system_prompt.strip(),
            subagents=subagents,
            response_format=GeneratePPTResponse,
        )

    @staticmethod
    def _to_jsonable(value: Any) -> Any:
        if isinstance(value, GeneratePPTResponse):
            return value.model_dump()
        if isinstance(value, dict):
            return {k: MainOrchestratorAgent._to_jsonable(v) for k, v in value.items()}
        if isinstance(value, list):
            return [MainOrchestratorAgent._to_jsonable(v) for v in value]
        if isinstance(value, tuple):
            return [MainOrchestratorAgent._to_jsonable(v) for v in value]
        if hasattr(value, "type") and hasattr(value, "content"):
            try:
                return message_to_dict(value)
            except Exception:
                return str(value)
        return value

    def run_stream(self, request: GeneratePPTRequest) -> Iterator[Dict[str, Any]]:
        """
        SSE 用：流式输出主智能体执行状态。
        - progress: 每一步 state 快照（invoke 序列化结果）
        - final: 最终结构化结果
        """
        logger.info(
            "[orchestrator] 开始流式生成: style=%s requirement_preview=%s",
            request.style,
            request.user_requirement[:120],
        )
        prompt = f"""
请根据以下输入生成 PPT 规划，并按结构化格式返回：
- 用户需求：{request.user_requirement}
- 风格：{request.style}
- 语言：{request.language}
"""

        last_state: Dict[str, Any] | None = None
        for step, state in enumerate(
            self._agent.stream(
                {"messages": [{"role": "user", "content": prompt.strip()}]},
                stream_mode="values",
            ),
            start=1,
        ):
            if isinstance(state, dict):
                last_state = state
                jsonable = self._to_jsonable(state)
                yield {
                    "type": "progress",
                    "step": step,
                    "orchestrator_invoke": jsonable,
                }

        if last_state is None:
            raise ValueError("deepagents 流式执行未返回任何状态。")

        structured = last_state.get("structured_response")
        if isinstance(structured, GeneratePPTResponse):
            result = structured.model_dump()
        elif isinstance(structured, dict):
            result = structured
        else:
            raise ValueError("deepagents 流式执行未返回结构化输出，请检查模型与提示词。")

        final_payload = {
            "framework": "deepagents",
            "model_provider": "deepseek",
            "model_name": os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
            "orchestrator_invoke": self._to_jsonable(last_state),
            "result": result,
        }
        yield {"type": "final", "data": final_payload}
