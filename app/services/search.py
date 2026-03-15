import asyncio
import logging
import time
from typing import List

import httpx

from app.schemas import SearchEvidence

logger = logging.getLogger(__name__)


class SearchEngineClient:
    """简单搜索客户端：使用 DuckDuckGo Instant Answer API 作为可用示例。"""

    BASE_URL = "https://api.duckduckgo.com/"

    @staticmethod
    def _parse_payload(payload: dict, max_results: int) -> List[SearchEvidence]:
        evidences: List[SearchEvidence] = []
        abstract = payload.get("AbstractText", "").strip()
        abstract_url = payload.get("AbstractURL", "").strip()
        heading = payload.get("Heading", "").strip() or "搜索摘要"

        if abstract:
            evidences.append(
                SearchEvidence(
                    title=heading,
                    snippet=abstract,
                    source=abstract_url or "https://duckduckgo.com/",
                )
            )

        for topic in payload.get("RelatedTopics", []):
            if len(evidences) >= max_results:
                break

            if isinstance(topic, dict) and "Text" in topic:
                text = topic.get("Text", "").strip()
                first_url = topic.get("FirstURL", "").strip() or "https://duckduckgo.com/"
                if text:
                    evidences.append(
                        SearchEvidence(
                            title=text[:40],
                            snippet=text,
                            source=first_url,
                        )
                    )

            if isinstance(topic, dict) and "Topics" in topic:
                for nested in topic.get("Topics", []):
                    if len(evidences) >= max_results:
                        break
                    text = nested.get("Text", "").strip()
                    first_url = nested.get("FirstURL", "").strip() or "https://duckduckgo.com/"
                    if text:
                        evidences.append(
                            SearchEvidence(
                                title=text[:40],
                                snippet=text,
                                source=first_url,
                            )
                        )

        return evidences[:max_results]

    async def search_async(self, query: str, max_results: int = 5) -> List[SearchEvidence]:
        params = {
            "q": query,
            "format": "json",
            "no_html": "1",
            "skip_disambig": "1",
        }
        last_error: Exception | None = None
        for attempt in range(1, 4):
            try:
                async with httpx.AsyncClient(timeout=12.0, http2=False) as client:
                    response = await client.get(self.BASE_URL, params=params)
                    response.raise_for_status()
                    payload = response.json()
                return self._parse_payload(payload, max_results)
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPError) as exc:
                last_error = exc
                logger.warning(
                    "DuckDuckGo async search failed attempt=%s query=%s error=%s",
                    attempt,
                    query[:120],
                    repr(exc),
                )
                if attempt < 3:
                    await asyncio.sleep(0.6 * attempt)
        raise RuntimeError(f"DuckDuckGo async search failed after retries: {last_error}") from last_error

    def search_sync(self, query: str, max_results: int = 5) -> List[SearchEvidence]:
        params = {
            "q": query,
            "format": "json",
            "no_html": "1",
            "skip_disambig": "1",
        }
        last_error: Exception | None = None
        for attempt in range(1, 4):
            try:
                with httpx.Client(timeout=12.0, http2=False) as client:
                    response = client.get(self.BASE_URL, params=params)
                    response.raise_for_status()
                    payload = response.json()
                return self._parse_payload(payload, max_results)
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPError) as exc:
                last_error = exc
                logger.warning(
                    "DuckDuckGo sync search failed attempt=%s query=%s error=%s",
                    attempt,
                    query[:120],
                    repr(exc),
                )
                if attempt < 3:
                    time.sleep(0.6 * attempt)
        raise RuntimeError(f"DuckDuckGo sync search failed after retries: {last_error}") from last_error
