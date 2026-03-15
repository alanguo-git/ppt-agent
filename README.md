# PPT 生成助手（FastAPI + deepagents + DeepSeek）
![alt text](image.png)

## 功能

- 基于 `deepagents` 实现主智能体调度
- 子智能体分工：
  - 信息收集智能体（可调用搜索引擎）
  - 大纲智能体（先生成页结构）
  - 内容智能体（再补全文案）
  - 视觉与排版智能体（模板/版式/字体/配色）
  - 校验与反思智能体（内容审核、逻辑校验、事实核查）
- 大模型使用 `DeepSeek API`（OpenAI 兼容接口）
- 前端使用原生 HTML，支持输入文本需求、查看结果并下载生成的 `.pptx`

## 运行方式

建议 Python 版本：`3.11` 或 `3.12`（`3.14` 下部分上游依赖会出现兼容性告警）。

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env 填入 DEEPSEEK_API_KEY
uvicorn app.main:app --reload
```

浏览器打开：`http://127.0.0.1:8000`

## 环境变量

```bash
DEEPSEEK_API_KEY=your_key_here
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
DEEPSEEK_TEMPERATURE=0.2
```

## API

- `GET /api/health`
- `POST /api/generate`
- `GET /api/download/{file_name}` 下载本地生成的 PPT

请求示例：

```json
{
  "user_requirement": "做一份 AI 产品路演 PPT，目标是融资，时长 10 分钟",
  "style": "商务风",
  "language": "zh-CN"
}
```

返回体包含：
- `framework`: 固定为 `deepagents`
- `model_provider`: 固定为 `deepseek`
- `model_name`: 当前使用模型
- `result`: 结构化 PPT 方案（大纲、视觉方案、校验建议等）
- `artifact`: 本地文件信息（`file_path`、`download_url`）

### 文件保存位置

- 生成后的 PPT 默认保存到项目根目录下的 `output/` 目录
- 文件名格式：`YYYYMMDD_HHMMSS_需求摘要.pptx`

## 目录结构

```text
app/
  agents/
    orchestrator.py
    info_collector.py
    content_outline.py
    content_writer.py
    visual_layout.py
    validator_reflector.py
  services/
    search.py
    pptx_builder.py
  main.py
  schemas.py
frontend/
  index.html
```

## 下一步建议

1. 将搜索源扩展为多引擎并做去重与可信度排序
2. 增强版式渲染（图表、图片占位、母版主题）
3. 加入任务队列与会话记忆，支持复杂长流程生成
