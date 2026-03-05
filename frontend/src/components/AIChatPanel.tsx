"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { motion } from "framer-motion";
import {
  X,
  Send,
  Bot,
  User,
  Copy,
  Trash2,
  Briefcase,
  FileText,
  GitCompare,
  Lightbulb,
  MessageSquare,
  Check,
  SearchCode,
  Shield,
  GraduationCap,
} from "lucide-react";
import type { Job } from "@/lib/api";

interface Message {
  role: "user" | "assistant";
  content: string;
}

interface QuickPrompt {
  icon: React.ReactNode;
  label: string;
  prompt: string;
  color: string;
}

interface AIChatPanelProps {
  onClose: () => void;
  currentJob?: Job | null;
  initialPrompt?: string | null;
}

function SimpleMarkdown({ text }: { text: string }) {
  const lines = text.split("\n");
  const elements: React.ReactNode[] = [];

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];

    if (line.startsWith("### ")) {
      elements.push(
        <h4 key={i} className="font-extrabold text-gray-900 mt-5 mb-1 text-sm">
          {renderInline(line.slice(4))}
        </h4>
      );
    } else if (line.startsWith("## ")) {
      elements.push(
        <h3 key={i} className="font-extrabold text-gray-900 mt-6 mb-2 text-[15px] pb-1.5 border-b border-gray-200">
          {renderInline(line.slice(3))}
        </h3>
      );
    } else if (line.startsWith("# ")) {
      elements.push(
        <h2 key={i} className="font-extrabold text-gray-900 mt-5 mb-2 text-base pb-2 border-b-2 border-gray-300">
          {renderInline(line.slice(2))}
        </h2>
      );
    } else if (/^[-*]\s/.test(line)) {
      const items: string[] = [line.replace(/^[-*]\s/, "")];
      while (i + 1 < lines.length && /^[-*]\s/.test(lines[i + 1])) {
        i++;
        items.push(lines[i].replace(/^[-*]\s/, ""));
      }
      elements.push(
        <ul key={i} className="space-y-1.5 my-2 pl-1">
          {items.map((item, j) => (
            <li key={j} className="text-[13px] leading-[1.75] flex gap-2">
              <span className="text-blue-400 mt-[5px] flex-shrink-0 text-[8px]">●</span>
              <span>{renderInline(item)}</span>
            </li>
          ))}
        </ul>
      );
    } else if (/^\d+\.\s/.test(line)) {
      const items: { num: string; text: string }[] = [];
      const m0 = line.match(/^(\d+)\.\s(.*)$/);
      if (m0) items.push({ num: m0[1], text: m0[2] });
      while (i + 1 < lines.length && /^\d+\.\s/.test(lines[i + 1])) {
        i++;
        const m = lines[i].match(/^(\d+)\.\s(.*)$/);
        if (m) items.push({ num: m[1], text: m[2] });
      }
      elements.push(
        <ol key={i} className="space-y-2 my-2 pl-1">
          {items.map((item, j) => (
            <li key={j} className="text-[13px] leading-[1.75] flex gap-2">
              <span className="text-blue-500 font-bold flex-shrink-0 w-5 text-right">{item.num}.</span>
              <span>{renderInline(item.text)}</span>
            </li>
          ))}
        </ol>
      );
    } else if (line.trim() === "") {
      elements.push(<div key={i} className="h-2" />);
    } else if (line.startsWith("> ")) {
      const quoteLines: string[] = [line.slice(2)];
      while (i + 1 < lines.length && lines[i + 1].startsWith("> ")) {
        i++;
        quoteLines.push(lines[i].slice(2));
      }
      const quoteText = quoteLines.join("\n");
      const hasRed = quoteText.includes("🔴");
      const hasGreen = quoteText.includes("🟢");
      const borderColor = hasRed
        ? "border-l-red-400 bg-red-50/60"
        : hasGreen
        ? "border-l-green-400 bg-green-50/60"
        : "border-l-amber-400 bg-amber-50/50";
      elements.push(
        <blockquote key={i} className={`border-l-[3px] ${borderColor} pl-3 pr-2 py-2 my-2.5 rounded-r-md`}>
          {quoteLines.map((ql, qi) => (
            <p key={qi} className="text-[13px] text-gray-700 leading-[1.75]">
              {renderInline(ql)}
            </p>
          ))}
        </blockquote>
      );
    } else if (line.startsWith("---")) {
      elements.push(
        <hr key={i} className="my-4 border-gray-200" />
      );
    } else if (line.startsWith("|") && line.endsWith("|")) {
      const rows: string[][] = [];
      let ti = i;
      while (ti < lines.length && lines[ti].startsWith("|") && lines[ti].endsWith("|")) {
        const cells = lines[ti].slice(1, -1).split("|").map((c) => c.trim());
        rows.push(cells);
        ti++;
      }
      i = ti - 1;
      const hasHeader = rows.length > 1 && /^[-:]+$/.test(rows[1].join(""));
      const headerRow = hasHeader ? rows[0] : null;
      const bodyRows = hasHeader ? rows.slice(2) : rows;
      elements.push(
        <div key={i} className="my-3 overflow-x-auto">
          <table className="w-full text-[12px] border-collapse">
            {headerRow && (
              <thead>
                <tr className="bg-gray-100">
                  {headerRow.map((cell, ci) => (
                    <th key={ci} className="border border-gray-200 px-2.5 py-1.5 text-left font-bold text-gray-800">
                      {renderInline(cell)}
                    </th>
                  ))}
                </tr>
              </thead>
            )}
            <tbody>
              {bodyRows.map((row, ri) => (
                <tr key={ri} className={ri % 2 === 0 ? "bg-white" : "bg-gray-50/50"}>
                  {row.map((cell, ci) => (
                    <td key={ci} className="border border-gray-200 px-2.5 py-1.5 text-gray-700">
                      {renderInline(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    } else {
      elements.push(
        <p key={i} className="text-[13px] leading-[1.8] text-gray-700">
          {renderInline(line)}
        </p>
      );
    }
  }

  return <div className="space-y-0.5">{elements}</div>;
}

function renderInline(text: string): React.ReactNode {
  const parts: React.ReactNode[] = [];
  const regex = /(\*\*(.+?)\*\*)|(`(.+?)`)/g;
  let lastIndex = 0;
  let match;

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index));
    }
    if (match[2]) {
      parts.push(
        <strong key={match.index} className="font-extrabold text-gray-900">
          {match[2]}
        </strong>
      );
    } else if (match[4]) {
      parts.push(
        <code
          key={match.index}
          className="px-1 py-0.5 bg-gray-100 text-gray-800 rounded text-xs font-mono"
        >
          {match[4]}
        </code>
      );
    }
    lastIndex = match.index + match[0].length;
  }

  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex));
  }

  return parts.length === 1 && typeof parts[0] === "string" ? parts[0] : <>{parts}</>;
}

interface QuickAction {
  icon: React.ReactNode;
  label: string;
  description: string;
  action: "decode-jd" | "prompt";
  prompt?: string;
  color: string;
  accent: string;
}

function getQuickActions(currentJob?: Job | null): QuickAction[] {
  if (currentJob) {
    return [
      {
        icon: <SearchCode size={15} />,
        label: "🔍 JD 黑话翻译",
        description: "逐句翻译岗位描述，识别打杂风险，评估成长性",
        action: "decode-jd",
        color: "bg-gradient-to-r from-orange-50 to-red-50 text-orange-700 hover:from-orange-100 hover:to-red-100 border border-orange-200",
        accent: "text-orange-500",
      },
      {
        icon: <Shield size={13} />,
        label: "面试反问清单",
        description: "生成面试时该问的问题，验证岗位真实情况",
        action: "prompt",
        prompt: `我要面试「${currentJob.title} @ ${currentJob.company}」，帮我准备 6-8 个面试反问问题。要求：\n1. 能挖出团队真实情况的（比如团队规模、汇报关系、实习生职责边界）\n2. 能判断是否打杂的（比如上一任实习生现在怎样了、日常工作占比）\n3. 聪明不冒犯，让面试官觉得你有思考\n\n每个问题注明"想验证什么"`,
        color: "bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border border-emerald-200",
        accent: "text-emerald-500",
      },
      {
        icon: <GraduationCap size={13} />,
        label: "成长路径分析",
        description: "分析这个岗位能积累什么、对未来求职的价值",
        action: "prompt",
        prompt: `深入分析「${currentJob.title} @ ${currentJob.company}」的成长价值：\n1. 做这个岗位 3-6 个月能积累哪些硬技能和软技能？\n2. 这段经历写在简历上的含金量如何？怎么包装最好？\n3. 这个岗位经历适合之后转向什么方向（产品/运营/数据/技术）？\n4. 和同类岗位比，这个岗位的独特优势或不足在哪？`,
        color: "bg-violet-50 text-violet-700 hover:bg-violet-100 border border-violet-200",
        accent: "text-violet-500",
      },
      {
        icon: <MessageSquare size={13} />,
        label: "求职信 / 自荐语",
        description: "针对这个岗位写一段真诚不套话的自荐",
        action: "prompt",
        prompt: `帮我针对「${currentJob.title} @ ${currentJob.company}」写一段求职自荐语（150-200字）。\n\n要求：\n- 不要"尊敬的HR您好"这种套话开头\n- 开头直接说你为什么对这个岗位感兴趣（要具体到JD里的某个点）\n- 中间说你有什么相关经验/能力（AI产品方向相关）\n- 结尾表达期待，简洁有力\n- 语气像一个自信但不自大的年轻人`,
        color: "bg-blue-50 text-blue-700 hover:bg-blue-100 border border-blue-200",
        accent: "text-blue-500",
      },
    ];
  }

  return [
    {
      icon: <GitCompare size={13} />,
      label: "对比高薪岗位",
      description: "对比薪资最高的岗位，分析优劣势",
      action: "prompt",
      prompt: "帮我对比薪资最高的 5 条岗位，从岗位要求、公司规模、发展空间、打杂风险等维度分析各自的优劣势，最后给出投递优先级建议。",
      color: "bg-blue-50 text-blue-700 hover:bg-blue-100 border border-blue-200",
      accent: "text-blue-500",
    },
    {
      icon: <Briefcase size={13} />,
      label: "推荐值得投的岗位",
      description: "综合分析后推荐最优投递目标",
      action: "prompt",
      prompt: "根据我的岗位库，帮我推荐最值得投递的 5 个岗位。评判标准：成长性 > 品牌背书 > 薪资。排除大概率打杂的岗位，说明推荐理由。",
      color: "bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border border-emerald-200",
      accent: "text-emerald-500",
    },
    {
      icon: <Lightbulb size={13} />,
      label: "技能趋势洞察",
      description: "总结当前市场最热门的技能要求",
      action: "prompt",
      prompt: "分析我的岗位库数据，总结当前 AI 产品方向最热门的技能要求和市场趋势，以及实习生最需要提前准备的能力。",
      color: "bg-violet-50 text-violet-700 hover:bg-violet-100 border border-violet-200",
      accent: "text-violet-500",
    },
    {
      icon: <FileText size={13} />,
      label: "求职周报",
      description: "生成本周求职进展总结和行动计划",
      action: "prompt",
      prompt: "帮我生成一份本周求职周报：统计各状态的岗位数量、哪些岗位值得重点跟进、下周应该做什么。",
      color: "bg-amber-50 text-amber-700 hover:bg-amber-100 border border-amber-200",
      accent: "text-amber-500",
    },
  ];
}

export function AIChatPanel({ onClose, currentJob, initialPrompt }: AIChatPanelProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const initFired = useRef(false);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    if (initialPrompt && !initFired.current) {
      initFired.current = true;
      if (initialPrompt === "__decode_jd__") {
        sendDecodeJD();
      } else {
        sendMessage(initialPrompt);
      }
    }
  }, [initialPrompt]);

  const sendMessage = useCallback(
    async (text: string) => {
      if (!text.trim() || loading) return;

      const userMsg: Message = { role: "user", content: text.trim() };
      setMessages((prev) => [...prev, userMsg]);
      setInput("");
      setLoading(true);

      const controller = new AbortController();
      abortRef.current = controller;

      try {
        const res = await fetch("/api/ai/chat/stream", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message: text.trim(),
            current_job_id: currentJob?.id || null,
            conversation_history: messages.slice(-10),
          }),
          signal: controller.signal,
        });

        if (!res.ok || !res.body) {
          throw new Error("Stream failed");
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let accumulated = "";
        let buffer = "";

        setMessages((prev) => [...prev, { role: "assistant", content: "" }]);

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop() || "";

          for (const line of lines) {
            if (line.startsWith("data: ")) {
              const data = line.slice(6);
              if (data === "[DONE]") break;
              const unescaped = data.replace(/\\n/g, "\n");
              accumulated += unescaped;
              const snapshot = accumulated;
              setMessages((prev) => {
                const updated = [...prev];
                updated[updated.length - 1] = { role: "assistant", content: snapshot };
                return updated;
              });
            }
          }
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setMessages((prev) => {
          if (prev.length > 0 && prev[prev.length - 1].role === "assistant" && prev[prev.length - 1].content === "") {
            const updated = [...prev];
            updated[updated.length - 1] = { role: "assistant", content: "网络错误，请重试。" };
            return updated;
          }
          return [...prev, { role: "assistant", content: "网络错误，请重试。" }];
        });
      } finally {
        setLoading(false);
        abortRef.current = null;
      }
    },
    [loading, messages, currentJob]
  );

  const copyText = (text: string, idx: number) => {
    navigator.clipboard.writeText(text);
    setCopiedIdx(idx);
    setTimeout(() => setCopiedIdx(null), 2000);
  };

  const sendDecodeJD = useCallback(async () => {
    if (!currentJob || loading) return;

    const userMsg: Message = {
      role: "user",
      content: `🔍 翻译分析「${currentJob.title} @ ${currentJob.company}」的 JD 黑话`,
    };
    setMessages((prev) => [...prev, userMsg]);
    setLoading(true);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const res = await fetch("/api/ai/decode-jd", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ job_id: currentJob.id }),
        signal: controller.signal,
      });

      if (!res.ok || !res.body) throw new Error("Stream failed");

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let accumulated = "";
      let buffer = "";

      setMessages((prev) => [...prev, { role: "assistant", content: "" }]);

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("data: ")) {
            const data = line.slice(6);
            if (data === "[DONE]") break;
            accumulated += data.replace(/\\n/g, "\n");
            const snapshot = accumulated;
            setMessages((prev) => {
              const updated = [...prev];
              updated[updated.length - 1] = { role: "assistant", content: snapshot };
              return updated;
            });
          }
        }
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      setMessages((prev) => [
        ...prev.filter((m) => m.content !== ""),
        { role: "assistant", content: "黑话翻译失败，请重试。" },
      ]);
    } finally {
      setLoading(false);
      abortRef.current = null;
    }
  }, [currentJob, loading]);

  const clearChat = () => {
    if (loading && abortRef.current) {
      abortRef.current.abort();
    }
    setMessages([]);
    setLoading(false);
  };

  const quickActions = getQuickActions(currentJob);

  const handleQuickAction = (action: QuickAction) => {
    if (action.action === "decode-jd") {
      sendDecodeJD();
    } else if (action.prompt) {
      sendMessage(action.prompt);
    }
  };

  return (
    <motion.div
      initial={{ x: "100%", opacity: 0 }}
      animate={{ x: 0, opacity: 1 }}
      exit={{ x: "100%", opacity: 0 }}
      transition={{ type: "spring", stiffness: 300, damping: 30 }}
      className="fixed right-0 top-0 bottom-0 w-[520px] bg-white shadow-float z-[60] flex flex-col"
    >
      {/* Header */}
      <div className="px-5 py-3.5 border-b border-gray-border flex items-center justify-between bg-gradient-to-r from-blue-50/80 to-violet-50/80">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 bg-gradient-to-br from-blue-500 to-violet-500 rounded-lg flex items-center justify-center shadow-sm">
            <Bot size={16} className="text-white" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-gray-900">AI 助手</h3>
            <p className="text-[10px] text-gray-500">
              {currentJob
                ? `正在分析：${currentJob.title}`
                : "基于岗位数据的智能分析"}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-1">
          {messages.length > 0 && (
            <button
              onClick={clearChat}
              className="p-1.5 hover:bg-white/80 rounded-lg transition-colors"
              title="清空对话"
            >
              <Trash2 size={15} className="text-gray-400" />
            </button>
          )}
          <button
            onClick={onClose}
            className="p-1.5 hover:bg-white/80 rounded-lg transition-colors"
          >
            <X size={18} className="text-gray-400" />
          </button>
        </div>
      </div>

      {/* Context Banner */}
      {currentJob && (
        <div className="px-4 py-2 bg-blue-50/50 border-b border-blue-100 flex items-center gap-2">
          <Briefcase size={12} className="text-blue-500 flex-shrink-0" />
          <span className="text-xs text-blue-700 truncate">
            {currentJob.title} @ {currentJob.company}
          </span>
          {currentJob.salary && (
            <span className="text-xs text-blue-500 flex-shrink-0">
              {currentJob.salary}
            </span>
          )}
        </div>
      )}

      {/* Quick Actions (only when no messages) */}
      {messages.length === 0 && (
        <div className="px-4 py-4 space-y-2 border-b border-gray-100 overflow-y-auto max-h-[50vh]">
          <p className="text-[11px] text-gray-400 font-medium uppercase tracking-wide mb-2">
            {currentJob ? "针对当前岗位" : "快捷操作"}
          </p>
          {quickActions.map((qa, i) => (
            <button
              key={qa.label}
              onClick={() => handleQuickAction(qa)}
              className={`w-full text-left px-3.5 py-3 rounded-lg transition-all ${qa.color} ${i === 0 && currentJob ? "ring-1 ring-orange-300" : ""}`}
            >
              <div className="flex items-center gap-2.5">
                <span className={qa.accent}>{qa.icon}</span>
                <span className="text-xs font-semibold">{qa.label}</span>
              </div>
              <p className="text-[11px] opacity-70 mt-0.5 ml-[27px]">{qa.description}</p>
            </button>
          ))}
        </div>
      )}

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-4">
        {messages.map((msg, i) => (
          <div
            key={i}
            className={`flex gap-2.5 ${msg.role === "user" ? "flex-row-reverse" : ""}`}
          >
            <div
              className={`w-7 h-7 rounded-lg flex items-center justify-center flex-shrink-0 ${
                msg.role === "user"
                  ? "bg-primary text-white"
                  : "bg-gradient-to-br from-blue-100 to-violet-100 text-violet-600"
              }`}
            >
              {msg.role === "user" ? <User size={13} /> : <Bot size={13} />}
            </div>
            <div
              className={`rounded-xl ${
                msg.role === "user"
                  ? "max-w-[85%] bg-primary text-white rounded-tr-sm px-3.5 py-2.5"
                  : "max-w-[95%] bg-gray-50/80 text-gray-700 rounded-tl-sm px-4 py-3 border border-gray-200"
              }`}
            >
              {msg.role === "user" ? (
                <p className="text-sm whitespace-pre-wrap leading-relaxed">{msg.content}</p>
              ) : (
                <SimpleMarkdown text={msg.content || "..."} />
              )}
              {msg.role === "assistant" && msg.content && !loading && (
                <div className="flex items-center gap-3 mt-2 pt-1.5 border-t border-gray-200/50">
                  <button
                    onClick={() => copyText(msg.content, i)}
                    className="text-[10px] text-gray-400 hover:text-gray-600 flex items-center gap-0.5 transition-colors"
                  >
                    {copiedIdx === i ? (
                      <>
                        <Check size={10} className="text-green-500" /> 已复制
                      </>
                    ) : (
                      <>
                        <Copy size={10} /> 复制
                      </>
                    )}
                  </button>
                </div>
              )}
            </div>
          </div>
        ))}

        {loading && messages.length > 0 && messages[messages.length - 1].content === "" && (
          <div className="flex gap-2.5">
            <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-blue-100 to-violet-100 flex items-center justify-center">
              <Bot size={13} className="text-violet-600" />
            </div>
            <div className="bg-gray-50 rounded-xl rounded-tl-sm px-3.5 py-2.5 border border-gray-100">
              <div className="flex gap-1">
                <div className="w-1.5 h-1.5 bg-violet-400 rounded-full animate-bounce" />
                <div className="w-1.5 h-1.5 bg-violet-400 rounded-full animate-bounce [animation-delay:0.15s]" />
                <div className="w-1.5 h-1.5 bg-violet-400 rounded-full animate-bounce [animation-delay:0.3s]" />
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div className="px-4 py-3 border-t border-gray-border bg-gray-50/50">
        <div className="flex items-center gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                sendMessage(input);
              }
            }}
            placeholder={
              currentJob
                ? `关于「${currentJob.title}」问点什么...`
                : "输入问题，或点击上方快捷操作..."
            }
            className="flex-1 text-sm border border-gray-200 rounded-lg px-3 py-2.5 bg-white focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary/30 transition-all"
            disabled={loading}
          />
          <button
            onClick={() => sendMessage(input)}
            disabled={!input.trim() || loading}
            className="p-2.5 bg-gradient-to-r from-blue-500 to-violet-500 text-white rounded-lg hover:from-blue-600 hover:to-violet-600 disabled:opacity-40 transition-all shadow-sm"
          >
            <Send size={15} />
          </button>
        </div>
      </div>
    </motion.div>
  );
}
