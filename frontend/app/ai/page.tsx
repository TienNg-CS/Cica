"use client";

// Giao diện mẫu cho trợ lý AI. Chưa nối với RAG: câu trả lời hiện là nội dung cố định.
// Khi nối RAG, thay hàm `mockReply` bằng lời gọi API của trợ lý; trợ lý có thể tạo khung
// routine qua POST /frames rồi đưa người dùng tới builder_path (xem docs/schema.md).

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { Disclaimer } from "@/components/SiteChrome";

interface Message {
  id: number;
  role: "user" | "assistant";
  text: string;
}

const SUGGESTIONS = [
  "Da mình dầu, hay nổi mụn ở trán, nên bắt đầu từ đâu?",
  "Mình muốn mờ thâm mụn với ngân sách 1 triệu",
  "Dùng retinol chung với BHA được không?",
  "Routine tối giản cho người mới",
];

const CONVERSATIONS = ["Routine cho da dầu mụn", "Hỏi về retinol", "Kem chống nắng nâng tông"];

const WELCOME: Message = {
  id: 0,
  role: "assistant",
  text: "Chào bạn! Mình là trợ lý chăm sóc da. Hãy kể về làn da, mối lo và ngân sách của bạn, mình sẽ gợi ý khung routine phù hợp.",
};

function mockReply(): string {
  return "Trợ lý AI đang được phát triển. Khi hoàn thiện, mình sẽ phân tích câu hỏi của bạn và gợi ý khung routine để bạn mở thẳng trong công cụ build.";
}

export default function AiPage() {
  const [messages, setMessages] = useState<Message[]>([WELCOME]);
  const [input, setInput] = useState("");
  const [thinking, setThinking] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, thinking]);

  const send = (text: string) => {
    const content = text.trim();
    if (!content || thinking) return;
    setMessages((m) => [...m, { id: Date.now(), role: "user", text: content }]);
    setInput("");
    setThinking(true);
    setTimeout(() => {
      setMessages((m) => [...m, { id: Date.now() + 1, role: "assistant", text: mockReply() }]);
      setThinking(false);
    }, 700);
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    send(input);
  };

  const fresh = messages.length === 1;

  return (
    <div className="ai-layout">
      <aside className="ai-sidebar card" aria-label="Cuộc trò chuyện">
        <button type="button" className="btn btn-primary" onClick={() => setMessages([WELCOME])}>
          + Cuộc trò chuyện mới
        </button>
        <p className="small muted" style={{ margin: "8px 0 4px" }}>
          Gần đây
        </p>
        <ul className="ai-history">
          {CONVERSATIONS.map((c) => (
            <li key={c}>
              <button type="button" disabled title="Giao diện mẫu">
                {c}
              </button>
            </li>
          ))}
        </ul>
        <div className="ai-sidebar-foot small muted">
          Khung routine trợ lý gợi ý sẽ mở được trong <Link href="/builder">Build routine</Link>.
        </div>
      </aside>

      <section className="ai-chat card" aria-label="Trợ lý AI">
        <header className="ai-chat-head">
          <div className="ai-avatar" aria-hidden="true">
            ✦
          </div>
          <div>
            <strong>Trợ lý chăm sóc da</strong>
            <div className="small muted">Giao diện mẫu · chưa kết nối AI</div>
          </div>
        </header>

        <div className="ai-messages" aria-live="polite">
          {messages.map((m) => (
            <div key={m.id} className={`bubble bubble-${m.role}`}>
              {m.text}
            </div>
          ))}
          {thinking && (
            <div className="bubble bubble-assistant typing" aria-label="Trợ lý đang trả lời">
              <i />
              <i />
              <i />
            </div>
          )}
          {fresh && (
            <div className="chips ai-suggestions">
              {SUGGESTIONS.map((s) => (
                <button key={s} type="button" className="chip" onClick={() => send(s)}>
                  {s}
                </button>
              ))}
            </div>
          )}
          <div ref={endRef} />
        </div>

        <form className="ai-input" onSubmit={submit}>
          <textarea
            className="input"
            rows={1}
            placeholder="Nhập câu hỏi của bạn..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send(input);
              }
            }}
            aria-label="Tin nhắn"
          />
          <button type="submit" className="btn btn-primary" disabled={!input.trim() || thinking}>
            Gửi
          </button>
        </form>
        <div className="ai-disclaimer">
          <Disclaimer />
        </div>
      </section>
    </div>
  );
}
