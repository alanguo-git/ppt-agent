from dataclasses import dataclass, field
from typing import Any, Dict, List

from app.schemas import SearchEvidence


@dataclass
class AgentContext:
    user_requirement: str
    style: str
    language: str
    memory: Dict[str, Any] = field(default_factory=dict)
    evidence_pool: List[SearchEvidence] = field(default_factory=list)


class DeepAgent:
    """深度智能体最小抽象，便于扩展为真实 deep agents SDK。"""

    name: str = "base-agent"

    async def run(self, context: AgentContext) -> Dict[str, Any]:
        raise NotImplementedError("Sub-agent must implement run().")
