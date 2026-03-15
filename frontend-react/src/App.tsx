import { useEffect, useRef, useState } from "react";
import SubAgentCard from "./SubAgentCard";

// 子智能体工具名 → 展示名
const SUBAGENT_DISPLAY: Record<string, string> = {
  information_collector: "信息收集",
  content_outline: "大纲生成",
  content_writer: "内容撰写",
  visual_layout: "视觉排版",
  validator_reflector: "校验反思",
};

const STYLE_OPTIONS = [
  { value: "科技风", label: "🖥️ 科技风" },
  { value: "商务风", label: "💼 商务风" },
  { value: "教育风", label: "📚 教育风" },
  { value: "简约风", label: "✨ 简约风" },
  { value: "创意风", label: "🎨 创意风" },
  { value: "政府风", label: "🏛️ 政府风" },
  { value: "医疗健康风", label: "🏥 医疗健康风" },
];

type SubagentEntry = {
  name: string;
  displayName: string;
  status: "running" | "complete" | "error";
  taskDescription: string; // 主智能体给子智能体的任务描述
  output: string;          // 子智能体 LLM 的回复内容
  startedAt: number;
  completedAt?: number;
};

type FinalResult = {
  downloadUrl?: string;
  fileName?: string;
};

type MsgData = Record<string, unknown>;

function getStr(v: unknown): string {
  if (typeof v === "string") return v;
  if (Array.isArray(v)) {
    return v
      .map((c) =>
        typeof c === "string"
          ? c
          : typeof (c as MsgData)?.["text"] === "string"
          ? (c as MsgData)["text"] as string
          : ""
      )
      .filter(Boolean)
      .join("\n");
  }
  return "";
}

/**
 * 从 orchestrator_invoke.messages（message_to_dict 格式）里解析子智能体状态。
 *
 * deepagents 调用子智能体的实际格式：
 *   AI 消息 tool_calls: [{ name: "task", args: { subagent_type: "information_collector", description: "..." }, id: "call_xxx" }]
 *   Tool 响应消息:      { type: "tool", data: { tool_call_id: "call_xxx", content: "..." } }
 *
 * 需要用 tool_call_id 把 task 调用和它的响应关联起来。
 */
/**
 * startTimesRef: 持久化记录每个子智能体的首次出现时间（name → timestamp）
 * completedTimesRef: 持久化记录每个子智能体的完成时间（name → timestamp）
 * 这两个 ref 在组件生命周期内不会重置，避免每次 parseSubagents 都用 Date.now()。
 */
function parseSubagents(
  messages: unknown[],
  startTimesRef: React.MutableRefObject<Record<string, number>>,
  completedTimesRef: React.MutableRefObject<Record<string, number>>,
): SubagentEntry[] {
  const map: Record<string, SubagentEntry> = {};
  const callIdToAgent: Record<string, string> = {};

  for (const raw of messages) {
    if (!raw || typeof raw !== "object") continue;
    const msg = raw as MsgData;
    const type = msg["type"] as string | undefined;
    const data = msg["data"] as MsgData | undefined;

    if (type === "ai" && data) {
      const toolCalls = data["tool_calls"] as Array<MsgData> | undefined;
      if (Array.isArray(toolCalls)) {
        for (const tc of toolCalls) {
          if ((tc["name"] as string) === "task") {
            const args = tc["args"] as MsgData | undefined;
            const subagentType = args?.["subagent_type"] as string | undefined;
            const description = (args?.["description"] as string | undefined) ?? "";
            const callId = tc["id"] as string | undefined;
            if (subagentType) {
              if (callId) callIdToAgent[callId] = subagentType;
              // 首次出现时记录 startedAt，后续不再覆盖
              if (!startTimesRef.current[subagentType]) {
                startTimesRef.current[subagentType] = Date.now();
              }
              if (!map[subagentType]) {
                map[subagentType] = {
                  name: subagentType,
                  displayName: SUBAGENT_DISPLAY[subagentType] ?? subagentType,
                  status: "running",
                  taskDescription: description,
                  output: "",
                  startedAt: startTimesRef.current[subagentType],
                };
              }
            }
          }
        }
      }
    }

    if (type === "tool" && data) {
      const callId = data["tool_call_id"] as string | undefined;
      const content = getStr(data["content"]);
      if (callId && callIdToAgent[callId]) {
        const agentName = callIdToAgent[callId];
        // 首次完成时记录 completedAt，后续不再覆盖
        if (!completedTimesRef.current[agentName]) {
          completedTimesRef.current[agentName] = Date.now();
        }
        if (map[agentName]) {
          map[agentName].status = "complete";
          map[agentName].output = content;
          map[agentName].completedAt = completedTimesRef.current[agentName];
        }
      }
    }
  }

  const order = Object.keys(SUBAGENT_DISPLAY);
  const known = order.map((k) => map[k]).filter(Boolean) as SubagentEntry[];
  const unknown = Object.values(map).filter((v) => !SUBAGENT_DISPLAY[v.name]);
  return [...known, ...unknown];
}

export function App() {
  const [requirement, setRequirement] = useState("");
  const [style, setStyle] = useState("科技风");
  const [running, setRunning] = useState(false);
  const [subagents, setSubagents] = useState<SubagentEntry[]>([]);
  const [finalResult, setFinalResult] = useState<FinalResult | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [stepCount, setStepCount] = useState(0);
  // 用于强制每秒重渲染，驱动运行中的计时器更新
  const [, setTick] = useState(0);
  const esRef = useRef<EventSource | null>(null);
  // 持久化 startedAt / completedAt，避免每次 parseSubagents 重置时间
  const startTimesRef = useRef<Record<string, number>>({});
  const completedTimesRef = useRef<Record<string, number>>({});

  const apiUrl =
    (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";

  const handleGenerate = () => {
    if (!requirement.trim() || running) return;

    setSubagents([]);
    setFinalResult(null);
    setErrorMsg(null);
    setStepCount(0);
    setRunning(true);
    startTimesRef.current = {};
    completedTimesRef.current = {};

    if (esRef.current) esRef.current.close();

    const fullQuery = `${requirement.trim()}，风格要求：${style}`;
    const params = new URLSearchParams({
      user_requirement: fullQuery,
      style,
      language: "zh-CN",
    });
    const url = `${apiUrl}/api/generate/stream?${params.toString()}`;
    const es = new EventSource(url);
    esRef.current = es;

    es.onmessage = (e) => {
      let event: Record<string, unknown>;
      try {
        event = JSON.parse(e.data) as Record<string, unknown>;
      } catch {
        return;
      }

      const type = event["type"] as string;

      if (type === "progress") {
        setStepCount((n) => n + 1);
        const invoke = event["orchestrator_invoke"] as Record<string, unknown> | undefined;
        const messages = (invoke?.["messages"] as unknown[]) ?? [];
        const parsed = parseSubagents(messages, startTimesRef, completedTimesRef);
        if (parsed.length > 0) {
          setSubagents(parsed);
        }
      } else if (type === "final") {
        const data = event["data"] as Record<string, unknown> | undefined;
        const artifact = data?.["artifact"] as Record<string, unknown> | undefined;
        // 把所有 running 状态改为 complete
        setSubagents((prev) =>
          prev.map((s) =>
            s.status === "running"
              ? { ...s, status: "complete", completedAt: Date.now() }
              : s
          )
        );
        setFinalResult({
          downloadUrl: artifact?.["download_url"] as string | undefined,
          fileName: artifact?.["file_name"] as string | undefined,
        });
      } else if (type === "end") {
        es.close();
        setRunning(false);
      } else if (type === "error") {
        setErrorMsg((event["message"] as string) ?? "生成失败");
        es.close();
        setRunning(false);
      }
    };

    es.onerror = () => {
      setErrorMsg("连接中断，请检查后端是否在运行。");
      es.close();
      setRunning(false);
    };
  };

  // 有子智能体在运行时，每秒触发一次重渲染以更新经过时间
  useEffect(() => {
    const hasRunning = subagents.some((s) => s.status === "running");
    if (!hasRunning) return;
    const id = setInterval(() => setTick((n) => n + 1), 1000);
    return () => clearInterval(id);
  }, [subagents]);

  return (
    <div className="page">
      <div className="panel">
        <h1>PPT 生成助手</h1>

        <label htmlFor="requirement">PPT 要求</label>
        <textarea
          id="requirement"
          value={requirement}
          onChange={(e) => setRequirement(e.target.value)}
          placeholder="例如：做一份 AI 产品路演 PPT，10 页以内。"
        />

        <label htmlFor="style">样式</label>
        <select id="style" value={style} onChange={(e) => setStyle(e.target.value)}>
          {STYLE_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>

        <button style={{ marginTop: 8 }} onClick={handleGenerate} disabled={running || !requirement.trim()}>
          {running ? "生成中..." : "生成"}
        </button>

        <label style={{ marginTop: 20 }}>执行进度</label>
        <div className="stream-wrap">
          {subagents.length === 0 && !errorMsg && (
            <div className="empty-tip">
              {running
                ? `主智能体思考中...（已收到 ${stepCount} 个步骤）`
                : "等待生成..."}
            </div>
          )}

          {subagents.map((s) => (
            <SubAgentCard
              key={s.name}
              subagent={{
                id: s.name,
                status: s.status,
                messages: [],
                result: s.output,
                toolCall: {
                  args: {
                    subagent_type: s.displayName,
                    task_description: s.taskDescription,
                  },
                },
                startedAt: s.startedAt,
                completedAt: s.completedAt,
              }}
            />
          ))}

          {errorMsg && (
            <div style={{ color: "#dc2626", padding: "10px 4px" }}>❌ {errorMsg}</div>
          )}

          {finalResult && (
            <div
              style={{
                marginTop: 4,
                padding: "12px 14px",
                background: "#f0fdf4",
                borderRadius: 8,
                border: "1px solid #bbf7d0",
              }}
            >
              <div style={{ fontWeight: 700, color: "#166534", marginBottom: 6 }}>
                ✅ 生成完成
              </div>
              {finalResult.downloadUrl && (
                <a
                  href={`${apiUrl}${finalResult.downloadUrl}`}
                  download={finalResult.fileName ?? "result.pptx"}
                  style={{ color: "#1d4ed8", textDecoration: "underline" }}
                >
                  下载 {finalResult.fileName ?? "result.pptx"}
                </a>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
