"use client";

// AI assistant: preview UI. Not connected to the RAG service yet; replies are fixed text.
// To connect: replace `previewReply` with a call to the assistant. The assistant can create a
// routine frame through POST /frames and send the person to its builder_path (docs/schema.md).

import { PlusIcon, SendHorizontalIcon, SparklesIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { Disclaimer } from "@/components/SiteChrome";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";
import { useI18n } from "@/lib/i18n";

interface Message {
  id: number;
  role: "user" | "assistant";
  text: string;
}

const SUGGESTIONS = [
  { vi: "Da mình dầu, hay nổi mụn ở trán, nên bắt đầu từ đâu?", en: "My skin is oily with forehead breakouts. Where do I start?" },
  { vi: "Mình muốn mờ thâm mụn với ngân sách 1 triệu", en: "I want to fade acne marks on a 1,000,000 ₫ budget" },
  { vi: "Dùng retinol chung với BHA được không?", en: "Can I use retinol together with BHA?" },
  { vi: "Routine tối giản cho người mới", en: "A minimal routine for beginners" },
];

const RECENT = [
  { vi: "Routine cho da dầu mụn", en: "Routine for oily, acne-prone skin" },
  { vi: "Hỏi về retinol", en: "Questions about retinol" },
  { vi: "Kem chống nắng nâng tông", en: "Tone-up sunscreen" },
];

// The greeting is shown in whichever language is active, so it is stored as a marker.
const WELCOME: Message = { id: 0, role: "assistant", text: "" };
const WELCOME_TEXT = {
  vi: "Chào bạn. Hãy kể về làn da, mối lo và ngân sách của bạn, mình sẽ gợi ý khung routine phù hợp.",
  en: "Hi! Tell me about your skin, your concerns and your budget, and I will suggest a routine frame for you.",
};
const PREVIEW_REPLY = {
  vi: "Trợ lý AI đang được phát triển. Khi hoàn thiện, mình sẽ phân tích câu hỏi của bạn và gợi ý khung routine để bạn mở thẳng trong Routine builder.",
  en: "The AI assistant is still in development. When it is ready, it will analyse your question and suggest a routine frame you can open straight in the Routine builder.",
};

export default function AiPage() {
  const [messages, setMessages] = useState<Message[]>([WELCOME]);
  const [input, setInput] = useState("");
  const [thinking, setThinking] = useState(false);
  const { t, pick } = useI18n();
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
      setMessages((m) => [...m, { id: Date.now() + 1, role: "assistant", text: pick(PREVIEW_REPLY) }]);
      setThinking(false);
    }, 700);
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    send(input);
  };

  const fresh = messages.length === 1;

  return (
    <div className="grid h-[calc(100dvh-9.5rem)] min-h-[32rem] gap-4 md:grid-cols-[15rem_1fr]">
      <aside className="hidden min-h-0 flex-col gap-3 md:flex" aria-label={t("Cuộc trò chuyện", "Conversations")}>
        <Button onClick={() => setMessages([WELCOME])}>
          <PlusIcon />
          {t("Cuộc trò chuyện mới", "New conversation")}
        </Button>
        <p className="mt-2 px-1 text-xs font-medium text-muted-foreground">{t("Gần đây", "Recent")}</p>
        <ul className="grid gap-0.5">
          {RECENT.map((c) => (
            <li key={c.vi}>
              <button
                type="button"
                disabled
                title={t("Bản xem trước", "Preview")}
                className="w-full truncate rounded-md px-2 py-1.5 text-left text-sm text-muted-foreground disabled:cursor-default"
              >
                {pick(c)}
              </button>
            </li>
          ))}
        </ul>
        <p className="mt-auto border-t px-1 pt-3 text-xs leading-relaxed text-muted-foreground">
          {t("Khung routine trợ lý gợi ý sẽ mở được trong", "Routine frames from the assistant will open in the")}{" "}
          <Link href="/builder" className="text-primary underline-offset-4 hover:underline">
            Routine builder
          </Link>
          .
        </p>
      </aside>

      <Card className="min-h-0 gap-0 py-0" aria-label={t("Trợ lý AI", "AI assistant")}>
        <header className="flex items-center gap-3 border-b px-4 py-3">
          <span className="grid size-9 place-items-center rounded-full bg-primary text-primary-foreground" aria-hidden="true">
            <SparklesIcon className="size-4" />
          </span>
          <div className="min-w-0 flex-1">
            <p className="font-semibold">{t("Trợ lý chăm sóc da", "Skincare assistant")}</p>
            <p className="text-xs text-muted-foreground">{t("Gợi ý khung routine từ câu chuyện về làn da của bạn", "Routine frames suggested from what you tell it about your skin")}</p>
          </div>
          <Badge variant="outline">{t("Bản xem trước", "Preview")}</Badge>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-5" aria-live="polite">
          <div className="mx-auto grid max-w-2xl gap-3">
            {messages.map((m) => (
              <div
                key={m.id}
                data-role={m.role}
                className={cn(
                  "max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap",
                  m.role === "user"
                    ? "justify-self-end rounded-br-md bg-primary text-primary-foreground"
                    : "justify-self-start rounded-bl-md bg-muted",
                )}
              >
                {m.id === 0 ? pick(WELCOME_TEXT) : m.text}
              </div>
            ))}
            {thinking && (
              <div className="flex gap-1 justify-self-start rounded-2xl rounded-bl-md bg-muted px-4 py-3.5" aria-label={t("Trợ lý đang trả lời", "The assistant is replying")}>
                {[0, 1, 2].map((i) => (
                  <span key={i} className="size-1.5 animate-pulse rounded-full bg-muted-foreground" style={{ animationDelay: `${i * 150}ms` }} />
                ))}
              </div>
            )}
            {fresh && (
              <div className="mt-2 grid gap-2 sm:grid-cols-2" data-testid="ai-suggestions">
                {SUGGESTIONS.map((s) => (
                  <button
                    key={s.vi}
                    type="button"
                    onClick={() => send(pick(s))}
                    className="rounded-xl border bg-card px-3 py-2.5 text-left text-sm transition-colors hover:border-primary/50 hover:bg-accent/40 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
                  >
                    {pick(s)}
                  </button>
                ))}
              </div>
            )}
            <div ref={endRef} />
          </div>
        </div>

        <form className="border-t px-4 pt-3 pb-2" onSubmit={submit}>
          <div className="mx-auto flex max-w-2xl items-end gap-2">
            <Textarea
              rows={1}
              placeholder={t("Nhập câu hỏi của bạn...", "Type your question...")}
              className="max-h-36 min-h-10 resize-none"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  send(input);
                }
              }}
              aria-label={t("Tin nhắn", "Message")}
            />
            <Button type="submit" size="icon-lg" className="size-10" disabled={!input.trim() || thinking} aria-label={t("Gửi", "Send")}>
              <SendHorizontalIcon />
            </Button>
          </div>
        </form>
        <div className="mx-auto w-full max-w-2xl px-4 pb-3">
          <Disclaimer className="py-2 text-xs [&_svg]:size-3.5" />
        </div>
      </Card>
    </div>
  );
}
