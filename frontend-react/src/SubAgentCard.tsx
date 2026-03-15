import { useState } from "react";

type SubagentStatus = "pending" | "running" | "complete" | "error";

type SubagentData = {
  id: string;
  status: SubagentStatus;
  messages: Array<{ type?: string; content?: unknown }>;
  result?: string;
  toolCall?: {
    id?: string;
    name?: string;
    args?: {
      description?: string;
      subagent_type?: string;
      task_description?: string;
      [key: string]: unknown;
    };
  };
  startedAt?: number;
  completedAt?: number;
};

type Props = {
  subagent: SubagentData;
};

function getElapsedTime(startedAt?: number, completedAt?: number): string | null {
  if (!startedAt) return null;
  const end = completedAt ?? Date.now();
  const seconds = Math.max(0, Math.round((end - startedAt) / 1000));
  if (seconds < 60) return `${seconds}s`;
  return `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
}

function StatusIcon({ status }: { status: SubagentStatus }) {
  if (status === "pending") return <span style={{ color: "#9ca3af" }}>○</span>;
  if (status === "running") return <span style={{ color: "#2563eb" }}>◉</span>;
  if (status === "complete") return <span style={{ color: "#16a34a" }}>✓</span>;
  return <span style={{ color: "#dc2626" }}>✕</span>;
}

function StatusBadge({ status }: { status: SubagentStatus }) {
  const styles: Record<SubagentStatus, React.CSSProperties> = {
    pending: { background: "#f3f4f6", color: "#4b5563" },
    running: { background: "#dbeafe", color: "#1d4ed8" },
    complete: { background: "#dcfce7", color: "#166534" },
    error: { background: "#fee2e2", color: "#991b1b" },
  };
  return (
    <span
      style={{
        ...styles[status],
        borderRadius: 999,
        padding: "2px 8px",
        fontSize: 12,
        fontWeight: 600,
      }}
    >
      {status}
    </span>
  );
}

export default function SubAgentCard({ subagent }: Props) {
  const [expanded, setExpanded] = useState(true);
  const [taskExpanded, setTaskExpanded] = useState(false);

  const title =
    String(subagent.toolCall?.args?.subagent_type ?? "").trim() ||
    `subagent-${subagent.id?.slice(0, 6) ?? "unknown"}`;

  const taskDescription = String(subagent.toolCall?.args?.task_description ?? "").trim();
  const reply = String(subagent.result ?? "").trim();
  const elapsed = getElapsedTime(subagent.startedAt, subagent.completedAt);

  return (
    <div
      style={{
        border: "1px solid #e5e7eb",
        borderRadius: 10,
        background: "#fff",
        overflow: "hidden",
      }}
    >
      {/* 标题栏 */}
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        style={{
          width: "100%",
          border: 0,
          background: "transparent",
          cursor: "pointer",
          textAlign: "left",
          padding: "12px 14px",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 12,
        }}
      >
        <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
          <StatusIcon status={subagent.status} />
          <span style={{ fontWeight: 700, fontSize: 14 }}>{title}</span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          {elapsed ? <span style={{ fontSize: 12, color: "#9ca3af" }}>{elapsed}</span> : null}
          <StatusBadge status={subagent.status} />
          <span style={{ fontSize: 12, color: "#9ca3af" }}>{expanded ? "▲" : "▼"}</span>
        </div>
      </button>

      {expanded && (
        <div style={{ borderTop: "1px solid #f3f4f6" }}>

          {/* 任务指令区域（可折叠） */}
          {taskDescription ? (
            <div style={{ borderBottom: "1px solid #f3f4f6" }}>
              <button
                type="button"
                onClick={() => setTaskExpanded((v) => !v)}
                style={{
                  width: "100%",
                  border: 0,
                  background: "#f9fafb",
                  cursor: "pointer",
                  textAlign: "left",
                  padding: "6px 14px",
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                  fontSize: 12,
                  color: "#6b7280",
                }}
              >
                <span>{taskExpanded ? "▾" : "▸"}</span>
                <span>任务指令</span>
              </button>
              {taskExpanded && (
                <div
                  style={{
                    padding: "8px 14px 10px",
                    fontSize: 12,
                    color: "#6b7280",
                    whiteSpace: "pre-wrap",
                    lineHeight: 1.6,
                    background: "#f9fafb",
                  }}
                >
                  {taskDescription}
                </div>
              )}
            </div>
          ) : null}

          {/* 回复内容区域 */}
          <div style={{ padding: "10px 14px" }}>
            {subagent.status === "running" && !reply ? (
              <div style={{ fontSize: 13, color: "#9ca3af", fontStyle: "italic" }}>
                处理中<span style={{ marginLeft: 2 }}>▌</span>
              </div>
            ) : reply ? (
              <div
                style={{
                  fontSize: 13,
                  color: "#1f2937",
                  whiteSpace: "pre-wrap",
                  lineHeight: 1.7,
                }}
              >
                {reply}
                {subagent.status === "running" ? (
                  <span style={{ marginLeft: 4 }}>▌</span>
                ) : null}
              </div>
            ) : null}
          </div>

        </div>
      )}
    </div>
  );
}
