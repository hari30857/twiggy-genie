"use client";

import { useEffect, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { OrderPreview, ToolTrace } from "@/lib/types";
import { CartPanel } from "./CartPanel";

interface UIMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_traces?: ToolTrace[];
}

const SUGGESTED_PROMPTS = [
  "Show me top-rated open restaurants near me",
  "Find something spicy under ₹300 that arrives quickly",
  "What's in my cart right now?",
  "Preview my order",
];

export function ChatWorkspace() {
  const { isAuthenticated, profile, sessionId, setSessionId, setCart } = useAuth();
  const [messages, setMessages] = useState<UIMessage[]>([]);
  const [traces, setTraces] = useState<ToolTrace[]>([]);
  const [pendingConfirmation, setPendingConfirmation] =
    useState<OrderPreview | null>(null);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!isAuthenticated || !sessionId) return;
    api
      .getChatHistory(sessionId)
      .then((res) => {
        const mapped: UIMessage[] = res.messages.map((m) => ({
          id: m.id,
          role: m.role,
          content: m.content,
          tool_traces: m.tool_traces,
        }));
        setMessages(mapped);
        const allTraces = res.messages.flatMap((m) => m.tool_traces || []);
        setTraces(allTraces.slice(-20));
        const lastAssistant = [...res.messages]
          .reverse()
          .find((m) => m.role === "assistant");
        if (lastAssistant?.metadata?.pending_confirmation) {
          setPendingConfirmation(lastAssistant.metadata.pending_confirmation);
        } else {
          setPendingConfirmation(null);
        }
      })
      .catch(() => {
        // Fresh session fallback
      });
  }, [isAuthenticated, sessionId]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const sendMessage = async (textToSend?: string) => {
    const content = (textToSend ?? input).trim();
    if (!isAuthenticated || !content || sending) return;

    setError(null);
    setInput("");
    const localId = `local-${messages.length}-${content.slice(0, 8)}`;
    const userMsg: UIMessage = {
      id: localId,
      role: "user",
      content,
    };
    setMessages((prev) => [...prev, userMsg]);
    setSending(true);

    try {
      const res = await api.sendChat(content, sessionId);
      setSessionId(res.session_id);
      setCart(res.cart);
      setPendingConfirmation(res.pending_confirmation);
      setMessages((prev) => [
        ...prev,
        {
          id: `asst-${prev.length}-${res.session_id.slice(0, 6)}`,
          role: "assistant",
          content: res.reply,
          tool_traces: res.tool_traces,
        },
      ]);
      if (res.tool_traces.length > 0) {
        setTraces((prev) => [...prev, ...res.tool_traces].slice(-25));
      }
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Could not reach Genie agent."
      );
    } finally {
      setSending(false);
    }
  };

  const startNewChat = () => {
    setSessionId(null);
    setMessages([]);
    setTraces([]);
    setPendingConfirmation(null);
    setError(null);
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      {/* Main Chat Column */}
      <section className="lg:col-span-8 card-surface flex flex-col h-[calc(100vh-8rem)] min-h-[520px]">
        <div className="px-5 py-3.5 border-b border-orange-100 flex items-center justify-between gap-3">
          <div>
            <h1 className="font-bold text-stone-900">Genie AI Ordering Agent</h1>
            <p className="text-xs text-stone-500">
              {profile
                ? `Guardrails active: ${profile.city} • ${profile.diet}${
                    profile.allergens.length
                      ? ` • blocking ${profile.allergens.join(", ")}`
                      : ""
                  }`
                : "Authenticated MCP tool orchestration"}
            </p>
          </div>
          <button
            onClick={startNewChat}
            className="text-xs font-medium px-3 py-1.5 rounded-lg border border-stone-300 text-stone-700 hover:bg-stone-50"
          >
            New Chat
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-4">
          {messages.length === 0 && (
            <div className="py-10 text-center space-y-4">
              <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-orange-100 text-orange-700 font-bold text-lg">
                TG
              </div>
              <div>
                <h2 className="text-lg font-bold text-stone-900">
                  What are you craving today?
                </h2>
                <p className="text-sm text-stone-500 mt-1 max-w-md mx-auto">
                  Every dish is checked against your diet, allergens, city, and
                  budget through verified MCP tools.
                </p>
              </div>
              <div className="flex flex-wrap justify-center gap-2 pt-2">
                {SUGGESTED_PROMPTS.map((p) => (
                  <button
                    key={p}
                    onClick={() => sendMessage(p)}
                    className="text-xs px-3.5 py-2 rounded-full border border-orange-200 bg-orange-50 text-orange-800 hover:bg-orange-100 transition"
                  >
                    {p}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex ${
                msg.role === "user" ? "justify-end" : "justify-start"
              }`}
            >
              <div
                className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap leading-relaxed ${
                  msg.role === "user"
                    ? "bg-orange-600 text-white"
                    : "bg-stone-100 text-stone-900"
                }`}
              >
                {msg.content}
                {msg.tool_traces && msg.tool_traces.length > 0 && (
                  <div className="mt-2 pt-2 border-t border-stone-200/80 flex flex-wrap gap-1.5">
                    {msg.tool_traces.map((t, idx) => (
                      <span
                        key={idx}
                        className={`text-[10px] font-mono px-2 py-0.5 rounded-full ${
                          t.status === "success"
                            ? "bg-emerald-100 text-emerald-800"
                            : t.status === "blocked"
                            ? "bg-amber-100 text-amber-800"
                            : "bg-red-100 text-red-800"
                        }`}
                      >
                        {t.tool_name} ({t.duration_ms}ms)
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}

          {pendingConfirmation && (
            <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm">
              <div className="font-bold text-amber-950">
                {pendingConfirmation.stage === "awaiting_second_confirm"
                  ? "Second Explicit Confirmation Required (> ₹2,000)"
                  : "Order Ready for Confirmation"}
              </div>
              <div className="text-xs text-amber-900 mt-1">
                Total: <strong>₹{pendingConfirmation.total_amount}</strong> • ETA
                ~{pendingConfirmation.eta_minutes} mins
                {pendingConfirmation.requires_high_value_confirm
                  ? " • High-value safety check active"
                  : ""}
              </div>
              <div className="flex gap-2 mt-3">
                <button
                  disabled={sending}
                  onClick={() => sendMessage("Yes, confirm and place the order.")}
                  className="px-3.5 py-1.5 rounded-lg bg-orange-600 text-white text-xs font-semibold hover:bg-orange-700 disabled:opacity-60"
                >
                  {pendingConfirmation.stage === "awaiting_second_confirm"
                    ? "Confirm High-Value Order"
                    : "Yes, Confirm Order"}
                </button>
                <button
                  disabled={sending}
                  onClick={() => sendMessage("No, hold on, do not place the order.")}
                  className="px-3.5 py-1.5 rounded-lg border border-stone-300 bg-white text-stone-700 text-xs font-medium hover:bg-stone-50"
                >
                  Wait / Cancel
                </button>
              </div>
            </div>
          )}

          {sending && (
            <div className="flex justify-start">
              <div className="bg-stone-100 text-stone-600 rounded-2xl px-4 py-3 text-sm animate-pulse">
                Genie is calling MCP tools...
              </div>
            </div>
          )}

          <div ref={endRef} />
        </div>

        {error && (
          <div className="mx-5 mb-2 rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">
            {error}
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage();
          }}
          className="p-4 border-t border-orange-100 flex gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask for biryani, jain lunch, allergen-safe dishes..."
            className="flex-1 rounded-xl border border-stone-300 px-4 py-2.5 text-sm focus:border-orange-500 focus:outline-none focus:ring-2 focus:ring-orange-100"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="px-5 py-2.5 rounded-xl bg-orange-600 text-white text-sm font-semibold hover:bg-orange-700 disabled:opacity-50 transition"
          >
            Send
          </button>
        </form>
      </section>

      {/* Right Column: Active Cart + Live Tool Execution Trace */}
      <aside className="lg:col-span-4 space-y-5">
        <CartPanel />

        <div className="card-surface p-4">
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-bold text-stone-900 text-sm">
              Live MCP Tool Trace
            </h2>
            <span className="text-[11px] font-mono text-stone-500">
              {traces.length} calls
            </span>
          </div>

          {traces.length === 0 ? (
            <div className="text-xs text-stone-500 text-center py-5 border border-dashed border-stone-200 rounded-xl">
              Tool calls invoked by Genie appear here in real time.
            </div>
          ) : (
            <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
              {[...traces].reverse().map((t, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-stone-200 bg-stone-50 p-2.5 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-stone-900">
                      {t.tool_name}
                    </span>
                    <span
                      className={`text-[10px] px-2 py-0.5 rounded-full font-medium ${
                        t.status === "success"
                          ? "bg-emerald-100 text-emerald-700"
                          : t.status === "blocked"
                          ? "bg-amber-100 text-amber-800"
                          : "bg-red-100 text-red-700"
                      }`}
                    >
                      {t.status} • {t.duration_ms}ms
                    </span>
                  </div>
                  <div className="text-stone-600 mt-1">{t.result_summary}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
