from pathlib import Path
from typing import Any, Dict
import os
import logging
import json

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from dotenv import load_dotenv

from app.agents.orchestrator import MainOrchestratorAgent
from app.schemas import GeneratePPTRequest
from app.services.pptx_builder import build_pptx_file

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

app = FastAPI(title="PPT 生成助手", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator: MainOrchestratorAgent | None = None
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"


@app.get("/api/health")
async def health() -> Dict[str, str]:
    return {
        "status": "ok",
        "deepseek_configured": "yes" if os.getenv("DEEPSEEK_API_KEY") else "no",
    }


@app.get("/api/generate/stream")
def generate_ppt_plan_stream(
    user_requirement: str = Query(...),
    style: str = Query("科技风"),
    language: str = Query("zh-CN"),
) -> StreamingResponse:
    global orchestrator

    if not user_requirement.strip():
        raise HTTPException(status_code=400, detail="user_requirement 不能为空")

    if orchestrator is None:
        orchestrator = MainOrchestratorAgent()

    payload = GeneratePPTRequest(
        user_requirement=user_requirement,
        style=style,
        language=language,
    )

    def sse_event(data: Dict[str, Any]) -> str:
        return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

    def event_stream():
        try:
            for event in orchestrator.run_stream(payload):
                if event.get("type") == "final":
                    final_data = event.get("data", {})
                    pptx_path = build_pptx_file(
                        result_payload=final_data,
                        user_requirement=payload.user_requirement,
                        style=payload.style,
                        output_dir=OUTPUT_DIR,
                    )
                    if isinstance(final_data, dict):
                        final_data["artifact"] = {
                            "saved_locally": "yes",
                            "file_name": pptx_path.name,
                            "file_path": str(pptx_path),
                            "download_url": f"/api/download/{pptx_path.name}",
                        }
                    yield sse_event({"type": "final", "data": final_data})
                else:
                    yield sse_event(event)
            yield sse_event({"type": "end"})
        except Exception as exc:
            logger.exception("SSE stream generation failed")
            yield sse_event({"type": "error", "message": str(exc)})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/download/{file_name}")
async def download_pptx(file_name: str) -> FileResponse:
    safe_name = Path(file_name).name
    file_path = OUTPUT_DIR / safe_name
    if not file_path.exists() or file_path.suffix.lower() != ".pptx":
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(
        path=file_path,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        filename=safe_name,
    )
