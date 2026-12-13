"use client";

import {
  AlertTriangleIcon,
  ArrowRightIcon,
  BookOpenIcon,
  CheckIcon,
  ChevronDownIcon,
  ClipboardListIcon,
  ExternalLinkIcon,
  FlaskConicalIcon,
  HistoryIcon,
  Loader2Icon,
  MessageSquareIcon,
  PencilIcon,
  PlusIcon,
  SendHorizontalIcon,
  ShieldCheckIcon,
  ShoppingBagIcon,
  SlidersHorizontalIcon,
  SparklesIcon,
  StethoscopeIcon,
  ThumbsDownIcon,
  ThumbsUpIcon,
  Trash2Icon,
  UserCheckIcon,
  XIcon,
  ZapIcon,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { toast } from "sonner";

import { AiProductCards } from "@/components/AiProductCards";
import { AiRoutineCard } from "@/components/AiRoutineCard";
import { AiSkinQuizDialog } from "@/components/AiSkinQuizDialog";
import { CicaFloatingCompanion } from "@/components/CicaFloatingCompanion";
import { Disclaimer } from "@/components/SiteChrome";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { deriveCicaMood } from "@/lib/cicaState";
import { useI18n } from "@/lib/i18n";
import { useMeta } from "@/lib/meta";
import { useNow } from "@/lib/useNow";
import { parseInline } from "@/lib/inlineMarkdown";
import { loadProfile, loadRoutine, saveProfile } from "@/lib/storage";
import type {
  AiChatStoredMessage,
  AiChatSummary,
  AiCitation,
  AiFeedbackReason,
  AiMeta,
  Profile,
  Routine,
} from "@/lib/types";
import { cn } from "@/lib/utils";

type Message = AiChatStoredMessage;

const SUGGESTIONS = [
  {
    tag: { vi: "Tìm sản phẩm", en: "Product search" },
    vi: "Gợi ý sữa rửa mặt cho da dầu không hương liệu dưới 300k",
    en: "Recommend a fragrance-free cleanser for oily skin under 300k",
  },
  {
    tag: { vi: "So sánh sản phẩm", en: "Compare products" },
    vi: "So sánh kem chống nắng Anessa với La Roche-Posay",
    en: "Compare Anessa vs La Roche-Posay sunscreens",
  },
  {
    tag: { vi: "Kiểm tra tương khắc", en: "Interaction check" },
    vi: "Dùng retinol chung với BHA được không?",
    en: "Can I use retinol together with BHA?",
  },
  {
    tag: { vi: "Phân biệt tình trạng", en: "Skin signals" },
    vi: "Phân biệt đẩy mụn Purging với kích ứng Breakout?",
    en: "How do I tell Purging apart from Irritation?",
  },
  {
    tag: { vi: "Soi bảng INCI", en: "Full INCI audit" },
    vi: "Review bảng thành phần Paula's Choice BHA 2%",
    en: "Audit the Full INCI of Paula's Choice BHA 2%",
  },
  {
    tag: { vi: "Làm sạch & Lỗ chân lông", en: "Cleansing science" },
    vi: "Cách nhũ hóa dầu tẩy trang chuẩn để không bị bùng mụn ẩn?",
    en: "How do I emulsify cleansing oil properly to avoid clogged pores?",
  },
];

const WELCOME: Message = { id: 0, role: "assistant", text: "" };
const welcomeText = (catalogCount: number) => ({
  vi: `Hỏi mọi kiến thức skincare chuẩn PubMed, tìm & so sánh ${catalogCount} sản phẩm theo Full INCI, kiểm tra tương khắc 55 hoạt chất, hoặc làm Skin Quiz nhanh để cá nhân hóa theo nền da của bạn.`,
  en: `Ask PubMed-backed skincare questions, search & compare ${catalogCount} verified SKUs by Full INCI, check 55-active conflicts, or take the Skin Quiz to personalize answers for your skin.`,
});

function relationStyle(rel: string): string {
  if (rel.startsWith("X")) return "border-danger/35 bg-danger-soft/75 text-foreground";
  if (rel.startsWith("!")) return "border-warning/35 bg-warning-soft/75 text-foreground";
  if (rel.startsWith("++")) return "border-good/35 bg-good-soft/75 text-foreground";
  return "border-border bg-card text-foreground";
}

function relationBadgeStyle(rel: string): string {
  if (rel.startsWith("X")) return "border-danger/40 bg-danger/10 text-danger";
  if (rel.startsWith("!")) return "border-warning/40 bg-warning/10 text-warning";
  if (rel.startsWith("++")) return "border-good/40 bg-good/10 text-good";
  return "border-border text-muted-foreground";
}

// "6 phút trước" depends on the browser's clock, so it is only shown once the page runs in the
// browser (now is null while rendering on the server), or React reports a hydration mismatch.
function formatChatTime(iso: string, now: Date | null, locale: string, t: (vi: string, en: string) => string): string {
  // Timestamps without a zone are UTC (older backends on SQLite sent them that way).
  const ts = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`).getTime();
  if (Number.isNaN(ts) || !now) return "";
  const diffSec = Math.max(0, Math.floor((now.getTime() - ts) / 1000));
  if (diffSec < 60) return t("Vừa xong", "Just now");
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return t(`${diffMin} phút trước`, `${diffMin}m ago`);
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return t(`${diffHr} giờ trước`, `${diffHr}h ago`);
  const diffDay = Math.floor(diffHr / 24);
  if (diffDay === 1) return t("Hôm qua", "Yesterday");
  if (diffDay < 7) return t(`${diffDay} ngày trước`, `${diffDay}d ago`);
  return new Intl.DateTimeFormat(locale, { day: "numeric", month: "short" }).format(new Date(ts));
}

export function AiClient({
  initialAiMeta = null,
  initialProfile = null,
  initialRoutine = null,
  initialChats = [],
}: {
  initialAiMeta?: AiMeta | null;
  initialProfile?: Profile | null;
  initialRoutine?: Routine | null;
  initialChats?: AiChatSummary[];
}) {
  const [messages, setMessages] = useState<Message[]>([WELCOME]);
  const [chats, setChats] = useState<AiChatSummary[]>(initialChats);
  const [activeChatId, setActiveChatId] = useState<string | null>(null);
  const [loadingChatId, setLoadingChatId] = useState<string | null>(null);
  const [editingChatId, setEditingChatId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState("");
  const [input, setInput] = useState("");
  const [thinking, setThinking] = useState(false);
  const [statusLabel, setStatusLabel] = useState<string | null>(null);
  const [streamingMsgId, setStreamingMsgId] = useState<number | null>(null);
  const [activeCitationKey, setActiveCitationKey] = useState<string | null>(null);
  const [feedbackMap, setFeedbackMap] = useState<Record<number, { rating: 1 | -1; reason?: AiFeedbackReason }>>({});
  const [profile, setProfile] = useState<Profile | null>(initialProfile);
  const [routine, setRoutine] = useState<Routine | null>(initialRoutine);
  const [aiMeta, setAiMeta] = useState<AiMeta | null>(initialAiMeta);
  const catalogCount = aiMeta?.catalog_count ?? 978;
  const [quizOpen, setQuizOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [justReplied, setJustReplied] = useState(false);
  const [celebrationNonce, setCelebrationNonce] = useState(0);
  const [cicaVisible, setCicaVisible] = useState(true);
  const { t, pick, locale } = useI18n();
  const now = useNow();
  const { label } = useMeta();
  const { status } = useAuth();
  const signedIn = status === "signed-in";
  const endRef = useRef<HTMLDivElement>(null);
  // The request in flight; "New conversation" or switching chats aborts it so its reply never lands in the wrong chat.
  const chatRequestRef = useRef<AbortController | null>(null);
  const loadChatRef = useRef<AbortController | null>(null);
  const activeChatIdRef = useRef<string | null>(null);
  const replyTimerRef = useRef<number | null>(null);

  useEffect(() => {
    activeChatIdRef.current = activeChatId;
  }, [activeChatId]);

  useEffect(() => () => {
    chatRequestRef.current?.abort();
    loadChatRef.current?.abort();
  }, []);

  const persistConversation = async (allMessages: Message[], expectedChatId: string | null) => {
    if (!signedIn) return;
    const storable = allMessages.filter((m) => m.id !== 0);
    if (storable.length === 0) return;
    try {
      const saved = expectedChatId
        ? await api.updateAiChat(expectedChatId, storable)
        : await api.createAiChat(storable);
      const summary: AiChatSummary = {
        id: saved.id,
        title: saved.title,
        message_count: saved.message_count,
        created_at: saved.created_at,
        updated_at: saved.updated_at,
      };
      setChats((prev) => [summary, ...prev.filter((c) => c.id !== summary.id)]);
      if (activeChatIdRef.current === expectedChatId) {
        activeChatIdRef.current = saved.id;
        setActiveChatId(saved.id);
      }
    } catch {
      // Saving history is best-effort; the live chat stays usable.
    }
  };

  const resetReplyHighlight = () => {
    if (replyTimerRef.current !== null) {
      window.clearTimeout(replyTimerRef.current);
      replyTimerRef.current = null;
    }
    setJustReplied(false);
  };

  const markReplied = (isHardStop = false) => {
    resetReplyHighlight();
    if (isHardStop) return;
    setJustReplied(true);
    replyTimerRef.current = window.setTimeout(() => {
      replyTimerRef.current = null;
      setJustReplied(false);
    }, 4200);
  };

  useEffect(() => {
    return () => {
      if (replyTimerRef.current !== null) {
        window.clearTimeout(replyTimerRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (!initialAiMeta) {
      api.aiMeta().then(setAiMeta).catch(() => undefined);
    }
    if (!initialRoutine) {
      const localRoutine = loadRoutine();
      if (localRoutine && (localRoutine.am.length > 0 || localRoutine.pm.length > 0)) {
        setRoutine(localRoutine);
      }
    }
    const local = loadProfile();
    if (!initialProfile && local) setProfile(local);
    if (!signedIn) return;
    api
      .getState()
      .then((st) => {
        if (st.profile) setProfile(st.profile);
        else if (local) setProfile(local);
        if (st.routine) setRoutine(st.routine);
      })
      .catch(() => undefined);
  }, [initialAiMeta, initialProfile, initialRoutine, signedIn]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, thinking]);

  const send = async (text: string) => {
    const content = text.trim();
    if (!content || thinking || loadingChatId) return;

    const targetChatId = activeChatIdRef.current;
    const history = messages
      .filter((m) => m.id !== 0)
      .slice(-10)
      .map((m) => ({
        role: m.role,
        text: m.text,
        ...(m.products?.length ? { product_ids: m.products.map((p) => p.id).slice(0, 10) } : {}),
      }));

    const userMsg: Message = { id: Date.now(), role: "user", text: content };
    const afterUser = [...messages, userMsg];
    setMessages(afterUser);
    setInput("");
    resetReplyHighlight();
    setThinking(true);
    setStatusLabel(null);

    const controller = new AbortController();
    chatRequestRef.current = controller;
    const assistantId = Date.now() + 1;
    let streamedText = "";
    let startedStreaming = false;

    const formatStageLabel = (stage: string, tool?: string) => {
      if (stage === "tool_call" && tool) {
        const toolName =
          tool === "check_active_interaction"
            ? t("Kiểm tra tương khắc 55×55", "55×55 Interaction Matrix")
            : tool === "search_pubmed_rag"
              ? "PubMed RAG"
              : tool === "search_products"
                ? t(`Kho ${catalogCount} SKU`, `${catalogCount}-SKU Catalog`)
                : tool === "find_ml_dupes"
                  ? "ML Dupe Finder"
                  : tool === "audit_saved_routine"
                    ? "Routine Doctor"
                    : tool;
        return t(`Đang gọi công cụ: ${toolName}...`, `Running tool: ${toolName}...`);
      }
      if (stage === "generating") {
        return t("Đang tổng hợp câu trả lời...", "Generating response...");
      }
      return t("Đang tìm kiếm tài liệu & phân tích hoạt chất...", "Searching PubMed & analyzing actives...");
    };

    try {
      const res = await api.aiChatStream(
        {
          message: content,
          history,
          profile,
          routine,
        },
        {
          onStatus: (stage, tool) => {
            if (!controller.signal.aborted) setStatusLabel(formatStageLabel(stage, tool));
          },
          onDelta: (chunk) => {
            if (controller.signal.aborted) return;
            streamedText += chunk;
            if (!startedStreaming) {
              startedStreaming = true;
              setStreamingMsgId(assistantId);
            }
            const partialMsg: Message = {
              id: assistantId,
              role: "assistant",
              text: streamedText,
            };
            setMessages([...afterUser, partialMsg]);
          },
        },
        controller.signal,
      );
      if (controller.signal.aborted) return;
      setStreamingMsgId(null);
      const assistantMsg: Message = {
        id: assistantId,
        role: "assistant",
        text: res.reply,
        hardStop: res.hard_stop,
        routineCard: res.routine_card,
        frame: res.frame,
        builderHandoffUrl: res.builder_handoff_url,
        interactions: res.interactions,
        citations: res.citations,
        products: res.products,
        inlinePrompt: res.inline_prompt,
        toolsUsed: res.tools_used,
      };
      const nextMessages = [...afterUser, assistantMsg];
      setMessages(nextMessages);
      markReplied(Boolean(res.hard_stop));
      void persistConversation(nextMessages, targetChatId);
      if (res.intent === "skin_quiz") {
        setQuizOpen(true);
      }
    } catch (err) {
      if (controller.signal.aborted) return;
      setStreamingMsgId(null);
      const errorMsg: Message = {
        id: assistantId,
        role: "assistant",
        text: errorMessage(err, t("Không thể kết nối tới trợ lý AI. Hãy kiểm tra backend đang chạy.", "Could not reach the AI assistant.")),
      };
      setMessages([...afterUser, errorMsg]);
    } finally {
      if (chatRequestRef.current === controller) {
        chatRequestRef.current = null;
        setStreamingMsgId(null);
        setStatusLabel(null);
        setThinking(false);
      }
    }
  };

  // The profile in a few words, from the same labels the rest of the app uses.
  const profileSummary = (p: Profile) =>
    [
      label("skin_types", p.skin_type),
      label("sensitivities", p.sensitivity),
      ...p.concerns.map((c) => label("concerns", c)),
    ].join(" · ");

  const handleQuizComplete = (next: Profile) => {
    setProfile(next);
    saveProfile(next);
    if (signedIn) {
      api.putProfile(next).catch(() => undefined);
    }
    const summaryText = profileSummary(next);
    const targetChatId = activeChatIdRef.current;
    const nextMessages: Message[] = [
      ...messages,
      {
        id: Date.now(),
        role: "user",
        text: t(`Đã hoàn thành Skin Quiz: ${summaryText}`, `Completed Skin Quiz: ${summaryText}`),
      },
      {
        id: Date.now() + 1,
        role: "assistant",
        text: t(
          `Mình đã lưu hồ sơ làn da của bạn (**${summaryText}**). Từ giờ cả phần **tìm/review ${catalogCount} sản phẩm** lẫn **giải đáp kiến thức hoạt chất & xử lý sự cố** đều sẽ được mình tự động cá nhân hóa theo loại da, độ nhạy cảm và chất cần tránh của bạn. Bạn muốn hỏi gì trước?`,
          `Saved your skin profile (**${summaryText}**). From now on, both **searching/auditing our ${catalogCount}-product catalog** and **skincare knowledge & troubleshooting answers** will be automatically personalized to your skin type, sensitivity, and allergens. What would you like to ask first?`,
        ),
        inlinePrompt: {
          question: "",
          field: "quiz_next",
          options: [
            {
              label: t("Gợi ý sữa rửa mặt hợp da mình", "Recommend a cleanser for my skin"),
              value: t("Gợi ý sữa rửa mặt dịu nhẹ phù hợp với hồ sơ da của mình", "Recommend a gentle cleanser for my skin profile"),
            },
            {
              label: t("Thứ tự thoa chuẩn cho các loại sản phẩm", "Proper layering order for products"),
              value: t("Thứ tự bôi skincare chuẩn 7 tầng là gì?", "What is the proper skincare layering order?"),
            },
            {
              label: t("Lộ trình làm quen hoạt chất & Patch Test", "Safe onboarding & Patch Test"),
              value: t("Cách làm quen hoạt chất mới và Patch Test an toàn?", "How should I safely patch test and onboard new actives?"),
            },
          ],
        },
      },
    ];
    setMessages(nextMessages);
    markReplied(false);
    setCelebrationNonce((n) => n + 1);
    void persistConversation(nextMessages, targetChatId);
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    void send(input);
  };

  const resetChat = () => {
    chatRequestRef.current?.abort();
    chatRequestRef.current = null;
    loadChatRef.current?.abort();
    loadChatRef.current = null;
    setThinking(false);
    setStreamingMsgId(null);
    setActiveCitationKey(null);
    setFeedbackMap({});
    setLoadingChatId(null);
    resetReplyHighlight();
    activeChatIdRef.current = null;
    setActiveChatId(null);
    setMessages([WELCOME]);
    setDrawerOpen(false);
  };

  const openChat = async (id: string) => {
    if (id === activeChatId && messages.length > 1) {
      setDrawerOpen(false);
      return;
    }
    chatRequestRef.current?.abort();
    chatRequestRef.current = null;
    loadChatRef.current?.abort();
    const controller = new AbortController();
    loadChatRef.current = controller;
    setThinking(false);
    setStreamingMsgId(null);
    setActiveCitationKey(null);
    setFeedbackMap({});
    resetReplyHighlight();
    setLoadingChatId(id);
    setDrawerOpen(false);
    try {
      const detail = await api.aiChatDetail(id, controller.signal);
      if (controller.signal.aborted) return;
      activeChatIdRef.current = detail.id;
      setActiveChatId(detail.id);
      setMessages([WELCOME, ...detail.messages]);
    } catch (err) {
      if (controller.signal.aborted) return;
      toast.error(errorMessage(err, t("Không tải được đoạn chat này.", "Could not load this conversation.")));
    } finally {
      if (loadChatRef.current === controller) {
        loadChatRef.current = null;
        setLoadingChatId(null);
      }
    }
  };

  const startRename = (chat: AiChatSummary) => {
    setEditingChatId(chat.id);
    setEditingTitle(chat.title);
  };

  const saveRename = async (id: string) => {
    const trimmed = editingTitle.trim();
    setEditingChatId(null);
    if (!trimmed) return;
    const prev = chats.find((c) => c.id === id);
    if (prev && prev.title === trimmed) return;
    try {
      const updated = await api.renameAiChat(id, trimmed);
      setChats((list) => list.map((c) => (c.id === id ? updated : c)));
    } catch (err) {
      toast.error(errorMessage(err, t("Không đổi được tên đoạn chat.", "Could not rename conversation.")));
    }
  };

  const removeChat = async (id: string) => {
    try {
      await api.deleteAiChat(id);
      setChats((list) => list.filter((c) => c.id !== id));
      if (activeChatIdRef.current === id) {
        activeChatIdRef.current = null;
        setActiveChatId(null);
        setMessages([WELCOME]);
      }
      toast.success(t("Đã xoá đoạn chat.", "Conversation deleted."));
    } catch (err) {
      toast.error(errorMessage(err, t("Không xoá được đoạn chat.", "Could not delete conversation.")));
    }
  };

  const submitFeedback = (msg: Message, prevUserText: string, rating: 1 | -1, reason?: AiFeedbackReason) => {
    setFeedbackMap((prev) => ({ ...prev, [msg.id]: { rating, reason } }));
    void api
      .aiFeedback({
        rating,
        chat_id: activeChatIdRef.current,
        message_id: String(msg.id),
        user_message: prevUserText,
        assistant_reply: msg.text,
        reason: reason ?? null,
      })
      .catch(() => undefined);
  };

  const fresh = messages.length === 1;
  const lastMessage = messages[messages.length - 1];
  const lastAssistantHardStop = lastMessage?.role === "assistant" && Boolean(lastMessage.hardStop);
  const cicaMood = deriveCicaMood({
    thinking,
    messageCount: messages.length,
    lastAssistantHardStop,
    justReplied,
  });
  const isUserTyping = input.trim().length > 0;

  const controlsPanel = (
    <div className="flex h-full flex-col gap-3">
      <Button onClick={resetChat} className="h-10 w-full justify-center shadow-xs">
        <PlusIcon className="size-4" />
        {t("Cuộc trò chuyện mới", "New conversation")}
      </Button>

      <div className="grid gap-2.5 rounded-xl border border-border/80 bg-card/90 p-3.5 text-xs shadow-2xs">
        <div className="flex items-center gap-2 font-semibold text-foreground">
          <UserCheckIcon className="size-3.5 text-primary" />
          <span>{t("Hồ sơ làn da & Skin Quiz", "Skin Profile & Quiz")}</span>
        </div>
        {profile ? (
          <p className="leading-relaxed text-muted-foreground" data-testid="ai-profile-summary">
            <strong className="text-foreground">{profileSummary(profile)}</strong>
          </p>
        ) : (
          <p className="leading-relaxed text-muted-foreground">
            {t("Làm nhanh Skin Quiz 1 phút để AI cá nhân hóa & lọc dị ứng sát hơn.", "Take the 1-min Skin Quiz for tailored advice & allergen filtering.")}
          </p>
        )}
        <Button
          type="button"
          size="sm"
          variant="secondary"
          className="h-8 w-full"
          onClick={() => {
            setDrawerOpen(false);
            setQuizOpen(true);
          }}
        >
          <ClipboardListIcon className="size-3.5 text-primary" />
          {profile ? t("Cập nhật Skin Quiz", "Update Skin Quiz") : t("Làm Skin Quiz (1 phút)", "Take 1-min Skin Quiz")}
        </Button>
      </div>

      <Card className="gap-2 border-border/80 bg-card/95 p-3.5 text-xs shadow-2xs">
        <p className="font-semibold text-foreground">{t("Lối tắt nhanh", "Quick links")}</p>
        <Button
          type="button"
          size="sm"
          variant="outline"
          className="h-8 w-full justify-start border-primary/30 bg-primary/5 text-primary hover:bg-primary/10"
          disabled={thinking}
          onClick={() => {
            setDrawerOpen(false);
            void send(t("Khám routine hiện tại của mình", "Audit my current routine"));
          }}
        >
          <StethoscopeIcon className="size-3.5" />
          {t("Khám Routine hiện tại", "Routine Doctor")}
        </Button>
        <Button asChild size="sm" variant="outline" className="h-8 w-full justify-start bg-background/80">
          <Link href="/products">
            <ShoppingBagIcon className="size-3.5 text-primary" />
            {t(`Duyệt kho ${catalogCount} sản phẩm`, `Browse ${catalogCount} products`)}
          </Link>
        </Button>
        <Button asChild size="sm" variant="outline" className="h-8 w-full justify-start bg-background/80">
          <Link href="/builder">
            <ArrowRightIcon className="size-3.5 text-primary" />
            {t("Mở Routine builder thủ công", "Open manual Routine builder")}
          </Link>
        </Button>
      </Card>

      <Card className="flex min-h-[11rem] flex-1 flex-col gap-2 overflow-hidden border-border/80 bg-card/95 p-3.5 text-xs shadow-2xs" data-testid="ai-chat-history">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 font-semibold text-foreground">
            <HistoryIcon className="size-3.5 text-primary" />
            <span>{t("Lịch sử trò chuyện", "Chat history")}</span>
          </div>
          {chats.length > 0 && (
            <Badge variant="secondary" className="num px-1.5 py-0 font-mono text-[11px]">
              {chats.length}
            </Badge>
          )}
        </div>

        {chats.length === 0 ? (
          <div className="flex flex-1 flex-col items-center justify-center gap-1.5 rounded-lg border border-dashed bg-muted/25 px-3 py-5 text-center text-muted-foreground">
            <MessageSquareIcon className="size-4 opacity-60" aria-hidden="true" />
            <p className="leading-snug">
              {t("Các đoạn chat của bạn sẽ tự động lưu tại đây.", "Your conversations are saved here automatically.")}
            </p>
          </div>
        ) : (
          <ul className="flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto pr-0.5">
            {chats.map((chat) => {
              const isActive = chat.id === activeChatId;
              const isEditing = chat.id === editingChatId;
              const isLoading = chat.id === loadingChatId;
              return (
                <li
                  key={chat.id}
                  className={cn(
                    "group relative rounded-lg border border-transparent transition-colors",
                    isActive
                      ? "border-primary/25 bg-accent/65 text-accent-foreground"
                      : "hover:bg-muted/60",
                  )}
                >
                  {isEditing ? (
                    <form
                      className="flex items-center gap-1 p-1"
                      onSubmit={(e) => {
                        e.preventDefault();
                        void saveRename(chat.id);
                      }}
                    >
                      <Input
                        value={editingTitle}
                        onChange={(e) => setEditingTitle(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Escape") setEditingChatId(null);
                        }}
                        className="h-7 flex-1 bg-background px-2 text-xs"
                        maxLength={120}
                        autoFocus
                        aria-label={t("Tên cuộc trò chuyện", "Conversation title")}
                      />
                      <Button type="submit" size="icon-sm" variant="ghost" className="size-6 shrink-0" aria-label={t("Lưu tên", "Save title")}>
                        <CheckIcon className="size-3.5 text-primary" />
                      </Button>
                      <Button
                        type="button"
                        size="icon-sm"
                        variant="ghost"
                        className="size-6 shrink-0"
                        onClick={() => setEditingChatId(null)}
                        aria-label={t("Huỷ", "Cancel")}
                      >
                        <XIcon className="size-3.5" />
                      </Button>
                    </form>
                  ) : (
                    <div className="flex items-center gap-1 px-2 py-1.5">
                      <button
                        type="button"
                        onClick={() => void openChat(chat.id)}
                        className="min-w-0 flex-1 text-left outline-none"
                      >
                        <p className={cn("truncate leading-snug", isActive ? "font-semibold" : "font-medium text-foreground")}>
                          {chat.title}
                        </p>
                        <p className="mt-0.5 flex items-center gap-1.5 text-[11px] text-muted-foreground">
                          <span className="num">{t(`${chat.message_count} tin`, `${chat.message_count} msgs`)}</span>
                          <span aria-hidden="true">·</span>
                          <span>{formatChatTime(chat.updated_at, now, locale, t)}</span>
                        </p>
                      </button>
                      {isLoading ? (
                        <Loader2Icon className="size-3.5 shrink-0 animate-spin text-primary" />
                      ) : (
                        <div className="flex shrink-0 items-center gap-0.5 opacity-0 transition-opacity group-focus-within:opacity-100 group-hover:opacity-100">
                          <button
                            type="button"
                            onClick={() => startRename(chat)}
                            className="grid size-6 place-items-center rounded text-muted-foreground hover:bg-background/80 hover:text-foreground"
                            aria-label={t("Đổi tên đoạn chat", "Rename conversation")}
                          >
                            <PencilIcon className="size-3" />
                          </button>
                          <button
                            type="button"
                            onClick={() => void removeChat(chat.id)}
                            className="grid size-6 place-items-center rounded text-muted-foreground hover:bg-danger-soft hover:text-danger"
                            aria-label={t("Xoá đoạn chat", "Delete conversation")}
                          >
                            <Trash2Icon className="size-3" />
                          </button>
                        </div>
                      )}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </Card>

      <p className="border-t px-1 pt-2.5 text-xs leading-relaxed text-muted-foreground">
        {t("Tự ghép sản phẩm & chấm điểm tương khắc Full INCI trong", "Assemble products & score Full INCI conflicts in the")}{" "}
        <Link href="/builder" className="font-medium text-primary underline-offset-4 hover:underline">
          Routine builder
        </Link>
        .
      </p>
    </div>
  );

  return (
    <div className="grid h-[calc(100dvh-9.5rem)] min-h-[36rem] gap-4 lg:grid-cols-[18.5rem_1fr]">
      <aside className="hidden min-h-0 flex-col gap-3 overflow-y-auto pr-0.5 lg:flex" aria-label={t("Điều khiển trợ lý AI", "AI controls")}>
        <div className="flex flex-1 flex-col">{controlsPanel}</div>
      </aside>

      <Card className="min-h-0 gap-0 overflow-hidden border-border/80 py-0 shadow-sm" aria-label={t("Trợ lý AI", "AI assistant")}>
        <header className="flex items-center gap-3 border-b bg-gradient-to-r from-accent/40 via-card to-card px-4 py-3 sm:px-5">
          <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-primary text-primary-foreground shadow-xs" aria-hidden="true">
            <FlaskConicalIcon className="size-4" />
          </span>
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <p className="truncate font-semibold tracking-tight">{t("Trợ lý chăm sóc da AI", "AI Skincare Advisor")}</p>
              <Badge variant="secondary" className="hidden bg-background/80 font-mono text-[11px] sm:inline-flex">
                <span className="mr-1.5 inline-block size-1.5 rounded-full bg-good" aria-hidden="true" />
                {aiMeta?.ai_llm_enabled ? "RAG + LLM" : "RAG + KB"}
              </Badge>
            </div>
            <p className="truncate text-xs text-muted-foreground">
              {t(`Kiến thức PubMed · 55 hoạt chất & 407 cặp tương khắc · ${catalogCount} sản phẩm Full INCI`, `PubMed RAG · 55 actives & 407 interaction pairs · ${catalogCount} Full-INCI SKUs`)}
            </p>
          </div>

          <div className="flex items-center gap-1.5">
            {!cicaVisible && (
              <Button
                type="button"
                size="sm"
                variant="outline"
                className="h-8 gap-1.5 bg-background/80 text-xs"
                onClick={() => setCicaVisible(true)}
              >
                <SparklesIcon className="size-3.5 text-primary" />
                <span>{t("Gọi Cica", "Show Cica")}</span>
              </Button>
            )}
            <Button
              type="button"
              size="sm"
              variant="outline"
              className="h-8 gap-1.5 border-primary/30 bg-primary/5 text-xs text-primary hover:bg-primary/10"
              disabled={thinking}
              onClick={() => void send(t("Khám routine hiện tại của mình", "Audit my current routine"))}
            >
              <StethoscopeIcon className="size-3.5" />
              <span className="hidden sm:inline">{t("Khám Routine", "Routine Doctor")}</span>
            </Button>
            <Button type="button" size="sm" variant="outline" className="h-8 gap-1.5 bg-background/80 text-xs" onClick={() => setQuizOpen(true)}>
              <ClipboardListIcon className="size-3.5 text-primary" />
              <span className="hidden sm:inline">{t("Skin Quiz", "Skin Quiz")}</span>
            </Button>
            <div className="flex items-center gap-1 lg:hidden">
              <Button type="button" size="icon-sm" variant="ghost" onClick={resetChat} aria-label={t("Cuộc trò chuyện mới", "New conversation")}>
                <PlusIcon className="size-4" />
              </Button>
              <Sheet open={drawerOpen} onOpenChange={setDrawerOpen}>
                <SheetTrigger asChild>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    className="h-8 gap-1.5 bg-background/80 text-xs"
                    aria-label={t("Cấu hình", "Controls")}
                  >
                    <SlidersHorizontalIcon className="size-3.5" aria-hidden="true" />
                    <span className="hidden sm:inline">{t("Cấu hình", "Controls")}</span>
                  </Button>
                </SheetTrigger>
                <SheetContent side="left" className="w-80 overflow-y-auto">
                  <SheetHeader className="pb-2">
                    <SheetTitle className="flex items-center gap-2 text-base">
                      <FlaskConicalIcon className="size-4 text-primary" />
                      {t("Cấu hình trợ lý AI", "AI Assistant Controls")}
                    </SheetTitle>
                  </SheetHeader>
                  <div className="px-4 pb-6">{controlsPanel}</div>
                </SheetContent>
              </Sheet>
            </div>
          </div>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto bg-background/40 px-4 py-6 sm:px-6" aria-live="polite">
          <div className="mx-auto grid max-w-3xl gap-5">
            {fresh ? (
              <div className="grid gap-5 py-1">
                <div className="rounded-2xl border bg-card p-6 text-center shadow-xs sm:p-7">
                  <span className="mx-auto grid size-12 place-items-center rounded-2xl bg-accent text-accent-foreground">
                    <FlaskConicalIcon className="size-6" aria-hidden="true" />
                  </span>
                  <h1 className="mt-4 text-xl font-bold tracking-tight sm:text-2xl">
                    {t(`Hỏi mọi điều về hoạt chất, làn da & ${catalogCount} sản phẩm`, `Ask anything about actives, skincare & ${catalogCount} products`)}
                  </h1>
                  <p className="mx-auto mt-2 max-w-xl text-sm leading-relaxed text-muted-foreground">
                    {pick(welcomeText(catalogCount))}
                  </p>
                  <div className="mt-4 flex flex-wrap justify-center gap-2 text-xs text-muted-foreground">
                    <span className="inline-flex items-center gap-1 rounded-full border bg-background px-2.5 py-1">
                      <ShieldCheckIcon className="size-3.5 text-primary" />
                      {t("55 hoạt chất & 407 cặp tương khắc", "55 actives & 407 interaction pairs")}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-full border bg-background px-2.5 py-1">
                      <BookOpenIcon className="size-3.5 text-primary" />
                      {t(`Trích nguồn PubMed & ${catalogCount} SKU`, `PubMed citations & ${catalogCount} SKUs`)}
                    </span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-primary/25 bg-accent/35 px-4 py-3.5">
                  <div className="flex min-w-0 flex-1 items-start gap-3">
                    <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg bg-primary text-primary-foreground">
                      <ClipboardListIcon className="size-4" />
                    </span>
                    {/* With a saved profile, say which one the answers use instead of asking for the quiz again. */}
                    {profile ? (
                      <div className="grid gap-0.5" data-testid="ai-profile-banner">
                        <p className="text-sm font-semibold text-foreground">
                          {t("AI đang trả lời theo hồ sơ da của bạn", "Answers use your skin profile")}
                        </p>
                        <p className="text-xs text-muted-foreground">{profileSummary(profile)}</p>
                      </div>
                    ) : (
                      <div className="grid gap-0.5">
                        <p className="text-sm font-semibold text-foreground">
                          {t("Muốn AI cá nhân hóa chuẩn xác theo nền da của bạn?", "Want personalized answers tailored to your skin?")}
                        </p>
                        <p className="text-xs text-muted-foreground">
                          {t("Trả lời 6 câu Skin Quiz (loại da, độ nhạy cảm, mối lo, kinh nghiệm, ngân sách & dị ứng), dùng chung với hồ sơ da của bạn.", "Answer the 6-question Skin Quiz (skin type, sensitivity, concerns, experience, budget & allergies), shared with your skin profile.")}
                        </p>
                      </div>
                    )}
                  </div>
                  {profile ? (
                    <Button type="button" size="sm" variant="outline" className="bg-card" onClick={() => setQuizOpen(true)}>
                      <ClipboardListIcon className="size-3.5 text-primary" />
                      {t("Cập nhật Skin Quiz", "Update Skin Quiz")}
                    </Button>
                  ) : (
                    <Button type="button" size="sm" onClick={() => setQuizOpen(true)}>
                      <SparklesIcon className="size-3.5" />
                      {t("Bắt đầu Skin Quiz", "Start Skin Quiz")}
                    </Button>
                  )}
                </div>

                <div className="grid gap-2.5 sm:grid-cols-2" data-testid="ai-suggestions">
                  {SUGGESTIONS.map((s) => (
                    <button
                      key={s.vi}
                      type="button"
                      onClick={() => void send(pick(s))}
                      className="group flex flex-col justify-between gap-2 rounded-xl border bg-card p-3.5 text-left transition-all duration-150 hover:-translate-y-0.5 hover:border-primary/45 hover:shadow-sm focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[11px] font-semibold tracking-wide text-primary uppercase">
                          {pick(s.tag)}
                        </span>
                        <ArrowRightIcon className="size-3.5 text-muted-foreground/60 transition-transform group-hover:translate-x-0.5 group-hover:text-primary" />
                      </div>
                      <span className="text-sm leading-snug text-foreground">{pick(s)}</span>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages
                .filter((m) => m.id !== 0)
                .map((m, visibleIdx, visibleList) => {
                  const prevUserText =
                    m.role === "assistant"
                      ? [...visibleList.slice(0, visibleIdx)].reverse().find((x) => x.role === "user")?.text ?? ""
                      : "";
                  const fb = feedbackMap[m.id];
                  const isLatestAssistant =
                    m.role === "assistant" &&
                    visibleList.slice(visibleIdx + 1).every((x) => x.role !== "assistant");
                  return (
                  <div
                    key={m.id}
                    data-role={m.role}
                    className={cn(
                      "flex gap-3",
                      m.role === "user" ? "justify-end" : "items-start justify-start",
                    )}
                  >
                    {m.role === "assistant" && (
                      <span
                        className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-xl border bg-card text-primary shadow-2xs"
                        aria-hidden="true"
                      >
                        <FlaskConicalIcon className="size-4" />
                      </span>
                    )}

                    <div
                      className={cn(
                        "grid min-w-0 gap-2",
                        m.role === "user" ? "max-w-[85%] justify-items-end" : "flex-1 justify-items-start",
                      )}
                    >
                      <div
                        data-cica-latest-reply={isLatestAssistant ? "true" : undefined}
                        className={cn(
                          "rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap",
                          m.role === "user"
                            ? "rounded-br-md bg-primary text-primary-foreground shadow-xs"
                            : m.hardStop
                              ? "w-full rounded-tl-md border border-danger/40 bg-danger-soft/80 text-foreground"
                              : "max-w-full rounded-tl-md border bg-card text-card-foreground shadow-2xs",
                        )}
                      >
                        {m.role === "assistant" && m.toolsUsed && m.toolsUsed.length >= 2 && (
                          <div className="mb-2 flex flex-wrap items-center gap-1.5 border-b border-border/60 pb-2 text-[11px]">
                            <span className="inline-flex items-center gap-1 rounded-full bg-primary/12 px-2 py-0.5 font-semibold text-primary">
                              <ZapIcon className="size-3" />
                              <span>{t("Multi-Tool Agent", "Multi-Tool Agent")}</span>
                            </span>
                            {m.toolsUsed.map((tool) => (
                              <span
                                key={tool}
                                className="rounded-full border border-border/80 bg-muted/50 px-2 py-0.5 font-mono text-[10px] text-muted-foreground"
                              >
                                {tool === "interaction_matrix"
                                  ? t("Tương khắc 55×55", "55×55 Matrix")
                                  : tool === "pubmed_rag"
                                    ? "PubMed RAG"
                                    : tool === "ml_dupe_finder"
                                      ? "ML Dupe Finder"
                                      : tool === "routine_doctor"
                                        ? "Routine Doctor"
                                        : tool === "crag_recovery"
                                          ? "Corrective RAG"
                                          : tool === "product_catalog"
                                            ? t(`Kho ${catalogCount} SKU`, `${catalogCount}-SKU Catalog`)
                                            : tool}
                              </span>
                            ))}
                          </div>
                        )}
                        {m.hardStop && (
                          <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-danger">
                            <AlertTriangleIcon className="size-4" />
                            <span>{t("Khuyến nghị thăm khám y khoa", "Medical referral")}</span>
                          </div>
                        )}
                        {m.role === "assistant" ? (
                          <>
                            <FormattedText
                              text={m.text}
                              citations={m.citations}
                              onCitationClick={(docId) => {
                                const key = `${m.id}:${docId}`;
                                setActiveCitationKey((prev) => (prev === key ? null : key));
                              }}
                            />
                            {streamingMsgId === m.id && (
                              <span
                                className="ml-0.5 inline-block h-3.5 w-1.5 translate-y-0.5 animate-pulse rounded-xs bg-primary/80"
                                aria-hidden="true"
                              />
                            )}
                          </>
                        ) : (
                          m.text
                        )}
                      </div>

                      {m.interactions && m.interactions.length > 0 && (
                        <div className="grid w-full gap-2">
                          {m.interactions.map((item, idx) => (
                            <div key={idx} className={cn("rounded-xl border px-3.5 py-2.5 text-xs shadow-2xs", relationStyle(item.relation))}>
                              <div className="flex flex-wrap items-center justify-between gap-2 font-semibold">
                                <span className="text-sm">
                                  {item.active_a} <span className="text-muted-foreground">+</span> {item.active_b}
                                </span>
                                <Badge variant="outline" className={cn("text-xs", relationBadgeStyle(item.relation))}>
                                  {item.level}
                                </Badge>
                              </div>
                              <p className="mt-1.5 leading-relaxed text-muted-foreground">{item.mechanism}</p>
                              <p className="mt-1.5 rounded-lg bg-background/70 px-2.5 py-1.5 font-medium text-foreground">
                                ➔ {item.guide}
                              </p>
                            </div>
                          ))}
                        </div>
                      )}

                      {m.inlinePrompt && m.inlinePrompt.options.length > 0 && (
                        <div className="grid gap-1.5 pt-0.5">
                          {m.inlinePrompt.question && (
                            <p className="flex items-center gap-1 text-[11px] font-medium text-muted-foreground">
                              <SparklesIcon className="size-3 text-primary" />
                              <span>{m.inlinePrompt.question}</span>
                            </p>
                          )}
                          <div className="flex flex-wrap gap-1.5">
                            {m.inlinePrompt.options.map((opt) => (
                              <Button
                                key={opt.label}
                                type="button"
                                size="sm"
                                variant="outline"
                                className="h-auto rounded-full bg-card px-3 py-1 text-xs hover:border-primary/50 hover:bg-accent/40"
                                disabled={thinking}
                                onClick={() => {
                                  if (opt.value === "__OPEN_SKIN_QUIZ__") {
                                    setQuizOpen(true);
                                  } else {
                                    void send(opt.value);
                                  }
                                }}
                              >
                                {opt.label}
                              </Button>
                            ))}
                          </div>
                        </div>
                      )}

                      {m.products && m.products.length > 0 && (
                        <div className="w-full">
                          <AiProductCards products={m.products} />
                        </div>
                      )}

                      {m.builderHandoffUrl && (
                        <div className="pt-0.5">
                          <Button asChild size="sm" variant="outline" className="group bg-card">
                            <Link href={m.builderHandoffUrl}>
                              {t("Mở Routine builder kiểm tra sản phẩm", "Open Routine builder to check products")}
                              <ArrowRightIcon className="size-3.5 transition-transform group-hover:translate-x-0.5" />
                            </Link>
                          </Button>
                        </div>
                      )}

                      {m.citations && m.citations.length > 0 && (
                        <InteractiveCitations
                          messageId={m.id}
                          citations={m.citations}
                          activeKey={activeCitationKey}
                          onToggleKey={(key) => setActiveCitationKey((prev) => (prev === key ? null : key))}
                          t={t}
                        />
                      )}

                      {m.routineCard && (
                        <div className="w-full">
                          <AiRoutineCard card={m.routineCard} frame={m.frame ?? null} />
                        </div>
                      )}

                      {m.role === "assistant" && streamingMsgId !== m.id && (
                        <div className="flex flex-wrap items-center gap-1.5 pt-0.5 text-[11px] text-muted-foreground">
                          <button
                            type="button"
                            onClick={() => submitFeedback(m, prevUserText, 1)}
                            className={cn(
                              "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 transition-colors",
                              fb?.rating === 1
                                ? "border-good/45 bg-good-soft/70 font-medium text-good"
                                : "border-transparent hover:border-border hover:bg-muted/60 hover:text-foreground",
                            )}
                            aria-label={t("Câu trả lời hữu ích", "Helpful answer")}
                            aria-pressed={fb?.rating === 1}
                          >
                            <ThumbsUpIcon className="size-3" />
                            {fb?.rating === 1 && <span>{t("Hữu ích", "Helpful")}</span>}
                          </button>
                          <button
                            type="button"
                            onClick={() => submitFeedback(m, prevUserText, -1, fb?.reason)}
                            className={cn(
                              "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 transition-colors",
                              fb?.rating === -1
                                ? "border-danger/40 bg-danger-soft/60 font-medium text-danger"
                                : "border-transparent hover:border-border hover:bg-muted/60 hover:text-foreground",
                            )}
                            aria-label={t("Câu trả lời chưa tốt", "Needs improvement")}
                            aria-pressed={fb?.rating === -1}
                          >
                            <ThumbsDownIcon className="size-3" />
                          </button>
                          {fb?.rating === 1 && (
                            <span className="text-muted-foreground/80">
                              {t("Cảm ơn phản hồi của bạn!", "Thanks for your feedback!")}
                            </span>
                          )}
                          {fb?.rating === -1 && (
                            <div className="flex flex-wrap items-center gap-1">
                              {(
                                [
                                  ["inaccurate", t("Chưa chính xác", "Inaccurate")],
                                  ["not_personalized", t("Chưa sát hồ sơ da", "Not tailored")],
                                  ["missing_source", t("Thiếu nguồn", "Missing source")],
                                ] as const
                              ).map(([code, lbl]) => (
                                <button
                                  key={code}
                                  type="button"
                                  onClick={() => submitFeedback(m, prevUserText, -1, code)}
                                  className={cn(
                                    "rounded-full border px-2 py-0.5 transition-colors",
                                    fb.reason === code
                                      ? "border-primary/50 bg-primary/10 font-medium text-primary"
                                      : "border-border/70 bg-background hover:border-primary/40 hover:text-foreground",
                                  )}
                                >
                                  {lbl}
                                </button>
                              ))}
                              {fb.reason && (
                                <span className="ml-0.5 text-muted-foreground/80">
                                  {t("Đã ghi nhận!", "Recorded!")}
                                </span>
                              )}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                  );
                })
            )}

            {thinking && streamingMsgId === null && (
              <div className="flex items-start gap-3" aria-label={t("Trợ lý đang trả lời", "The assistant is replying")}>
                <span className="grid size-8 shrink-0 place-items-center rounded-xl border bg-card text-primary shadow-2xs" aria-hidden="true">
                  <FlaskConicalIcon className="size-4 animate-pulse" />
                </span>
                <div className="flex items-center gap-2.5 rounded-2xl rounded-tl-md border bg-card px-4 py-3 text-xs text-muted-foreground shadow-2xs">
                  <span className="flex gap-1">
                    {[0, 1, 2].map((i) => (
                      <span
                        key={i}
                        className="size-1.5 animate-pulse rounded-full bg-primary"
                        style={{ animationDelay: `${i * 150}ms` }}
                      />
                    ))}
                  </span>
                  <span>{statusLabel || t("Đang phân tích hoạt chất & kiểm toán an toàn...", "Analyzing actives & running safety checks...")}</span>
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>
        </div>

        <div className="border-t bg-card px-4 pt-3 pb-3 sm:px-6">
          <form data-cica-composer="true" className="mx-auto max-w-3xl" onSubmit={submit}>
            <div className="flex items-end gap-2 rounded-2xl border bg-background p-1.5 pl-3 shadow-2xs transition-all focus-within:border-primary/60 focus-within:ring-3 focus-within:ring-ring/20">
              <Textarea
                rows={1}
                placeholder={t("Kể về làn da bạn hoặc hỏi 2 hoạt chất dùng chung được không...", "Describe your skin or ask if two actives can be combined...")}
                className="max-h-36 min-h-9 resize-none border-0 bg-transparent px-0 py-1.5 shadow-none focus-visible:ring-0"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  // Enter that confirms an IME composition (Vietnamese Telex, Japanese, ...) must not send.
                  if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing && e.keyCode !== 229) {
                    e.preventDefault();
                    void send(input);
                  }
                }}
                aria-label={t("Tin nhắn", "Message")}
              />
              <Button
                type="submit"
                size="icon"
                className="size-9 shrink-0 rounded-xl"
                disabled={!input.trim() || thinking}
                aria-label={t("Gửi", "Send")}
              >
                <SendHorizontalIcon className="size-4" />
              </Button>
            </div>
          </form>
          <div className="mx-auto mt-2 flex max-w-3xl flex-col gap-1.5">
            <Disclaimer className="py-1.5 text-xs [&_svg]:size-3.5" />
          </div>
        </div>
      </Card>

      <AiSkinQuizDialog
        open={quizOpen}
        onOpenChange={setQuizOpen}
        initialProfile={profile}
        onComplete={handleQuizComplete}
      />

      <CicaFloatingCompanion
        mood={cicaMood}
        isTyping={isUserTyping}
        isReplying={streamingMsgId !== null}
        celebrationNonce={celebrationNonce}
        visible={cicaVisible}
        onHide={() => setCicaVisible(false)}
      />
    </div>
  );
}

const INLINE_CITE_RE = /(\[(?:KB|DOC|ACT|PAIR|MATRIX)-[A-Z0-9#_-]+\])/g;

function InteractiveCitations({
  messageId,
  citations,
  activeKey,
  onToggleKey,
  t,
}: {
  messageId: number;
  citations: AiCitation[];
  activeKey: string | null;
  onToggleKey: (key: string) => void;
  t: (vi: string, en: string) => string;
}) {
  const [panelOpen, setPanelOpen] = useState(false);
  const hasActiveInMessage = Boolean(activeKey && activeKey.startsWith(`${messageId}:`));
  const isOpen = panelOpen || hasActiveInMessage;

  return (
    <div className="w-full rounded-xl border bg-card/85 text-xs text-muted-foreground shadow-2xs">
      <button
        type="button"
        onClick={() => setPanelOpen((o) => !o)}
        className="flex w-full items-center gap-2 px-3.5 py-2 text-left font-medium text-foreground transition-colors hover:bg-muted/40"
        aria-expanded={isOpen}
      >
        <BookOpenIcon className="size-3.5 shrink-0 text-primary" />
        <span>{t("Nguồn tham khảo & trích dẫn PubMed", "Sources & PubMed citations")}</span>
        <Badge variant="secondary" className="ml-auto font-mono text-[11px]">
          {citations.length}
        </Badge>
        <ChevronDownIcon className={cn("size-3.5 shrink-0 text-muted-foreground transition-transform", isOpen && "rotate-180")} />
      </button>

      {isOpen && (
        <ul className="grid gap-2 border-t px-3 py-2.5">
          {citations.map((c, idx) => {
            const key = `${messageId}:${c.doc_id}`;
            const expanded = activeKey === key;
            const pubmedIds = c.pubmed_ids ?? [];
            const sourceUrls = c.source_urls ?? [];
            const extraUrls = sourceUrls.filter(
              (u) => !pubmedIds.some((pmid) => u.includes(`/${pmid}`)),
            );
            return (
              <li
                key={`${c.doc_id}-${idx}`}
                className={cn(
                  "rounded-lg border transition-colors",
                  expanded ? "border-primary/45 bg-accent/25" : "border-border/70 bg-background/70",
                )}
              >
                <button
                  type="button"
                  onClick={() => onToggleKey(key)}
                  className="flex w-full items-start gap-2 px-2.5 py-2 text-left leading-snug hover:bg-muted/35"
                  aria-expanded={expanded}
                >
                  <span className="mt-0.5 shrink-0 rounded bg-accent px-1.5 py-0.5 font-mono text-[11px] font-semibold text-accent-foreground">
                    {c.doc_id}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="font-medium text-foreground">{c.title}</span>
                    {c.section && <span className="text-muted-foreground"> — {c.section}</span>}
                  </span>
                  {pubmedIds.length > 0 && (
                    <Badge variant="outline" className="shrink-0 border-primary/30 bg-primary/5 font-mono text-[10px] text-primary">
                      PubMed ×{pubmedIds.length}
                    </Badge>
                  )}
                  <ChevronDownIcon
                    className={cn("mt-0.5 size-3.5 shrink-0 text-muted-foreground transition-transform", expanded && "rotate-180")}
                  />
                </button>

                {expanded && (
                  <div className="grid gap-2 border-t border-border/60 px-3 py-2.5">
                    {c.excerpt ? (
                      <div className="rounded-md border-l-2 border-primary/60 bg-muted/40 px-2.5 py-2 text-[12px] leading-relaxed text-foreground/90 whitespace-pre-wrap">
                        <FormattedText text={c.excerpt} />
                      </div>
                    ) : (
                      <p className="text-[11px] italic text-muted-foreground">
                        {t("Không có trích đoạn bổ sung cho mục này.", "No additional excerpt available for this source.")}
                      </p>
                    )}

                    {(pubmedIds.length > 0 || extraUrls.length > 0) && (
                      <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                        <span className="text-[11px] font-medium text-muted-foreground">
                          {t("Liên kết gốc:", "Original links:")}
                        </span>
                        {pubmedIds.map((pmid) => (
                          <a
                            key={pmid}
                            href={`https://pubmed.ncbi.nlm.nih.gov/${pmid}/`}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 rounded-full border border-primary/35 bg-primary/10 px-2 py-0.5 font-mono text-[11px] font-medium text-primary transition-colors hover:bg-primary/20"
                          >
                            <span>PMID:{pmid}</span>
                            <ExternalLinkIcon className="size-3" />
                          </a>
                        ))}
                        {extraUrls.map((url) => (
                          <a
                            key={url}
                            href={url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 rounded-full border bg-background px-2 py-0.5 text-[11px] font-medium text-foreground transition-colors hover:border-primary/40 hover:text-primary"
                          >
                            <span>{t("Tài liệu gốc", "Source link")}</span>
                            <ExternalLinkIcon className="size-3" />
                          </a>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

function FormattedText({
  text,
  citations,
  onCitationClick,
}: {
  text: string;
  citations?: AiCitation[];
  onCitationClick?: (docId: string) => void;
}) {
  const knownIds = new Set((citations ?? []).map((c) => c.doc_id));
  const renderWithCites = (raw: string, keyPrefix: string) => {
    if (!onCitationClick || knownIds.size === 0) return raw;
    const parts = raw.split(INLINE_CITE_RE);
    if (parts.length === 1) return raw;
    return parts.map((part, idx) => {
      if (part.startsWith("[") && part.endsWith("]")) {
        const docId = part.slice(1, -1);
        if (knownIds.has(docId)) {
          return (
            <button
              key={`${keyPrefix}-c-${idx}`}
              type="button"
              onClick={() => onCitationClick(docId)}
              className="mx-0.5 inline-flex items-center rounded bg-primary/12 px-1.5 py-0.5 font-mono text-[0.78em] font-semibold text-primary transition-colors hover:bg-primary/22"
              title={docId}
            >
              {docId}
            </button>
          );
        }
      }
      return <span key={`${keyPrefix}-t-${idx}`}>{part}</span>;
    });
  };

  return (
    <>
      {parseInline(text).map((seg, i) =>
        seg.bold ? (
          <strong key={i} className="font-semibold">
            {renderWithCites(seg.text, `b${i}`)}
          </strong>
        ) : seg.italic ? (
          <em key={i}>{renderWithCites(seg.text, `i${i}`)}</em>
        ) : seg.code ? (
          <code key={i} className="rounded bg-accent/60 px-1.5 py-0.5 font-mono text-[0.85em] text-accent-foreground">
            {seg.text}
          </code>
        ) : (
          <span key={i}>{renderWithCites(seg.text, `s${i}`)}</span>
        ),
      )}
    </>
  );
}
