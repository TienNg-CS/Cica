"use client";

import {
  DndContext,
  DragOverlay,
  MouseSensor,
  TouchSensor,
  pointerWithin,
  rectIntersection,
  type CollisionDetection,
  useSensor,
  useSensors,
  type DragEndEvent,
  type DragMoveEvent,
  type DragOverEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import { CalendarDaysIcon, ChevronUpIcon, GripVerticalIcon, Loader2Icon, MoonIcon, SunIcon, Trash2Icon, WalletIcon } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";

import { BotanicalPill, EditorialHeader } from "@/components/Editorial";
import { formatVnd } from "@/lib/api";
import { LEVEL_BADGE, level } from "@/lib/score";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { parseBuilderSyncParams } from "@/lib/builderSync";
import { applyFix, classicCycling, cleanDays, withDays } from "@/lib/cycling";
import { dropInto, indexAt, isDuplicate, type DragItem, type DropTarget } from "@/lib/dnd";
import { useMeta } from "@/lib/meta";
import { useMyProducts } from "@/lib/myProducts";
import { isUserProductId, pruneUserIds, staleUserIds } from "@/lib/routineIds";
import { cn } from "@/lib/utils";
import { loadProfile, loadRoutine, saveProfile, saveRoutine } from "@/lib/storage";
import {
  CATEGORY_RANK,
  DEFAULT_PROFILE,
  type Fix,
  type Product,
  type ProductScore,
  type Profile,
  type Routine,
  type ScoreResult,
  type Session,
  type StoredFrame,
} from "@/lib/types";

import { FrameGuide } from "./FrameGuide";
import { ProductSearch } from "./ProductSearch";
import { ProfileBar } from "./ProfileBar";
import { RoutineColumn } from "./RoutineColumn";
import { ScorePanel } from "./ScorePanel";
import { WeekPlan } from "./WeekPlan";
import { useI18n } from "@/lib/i18n";

const EMPTY_ROUTINE: Routine = { am: [], pm: [], pm_days: {} };
const SCORE_DEBOUNCE_MS = 200;
const SYNC_DEBOUNCE_MS = 600;

function rankOf(products: Record<string, Product>, id: string): number {
  const p = products[id];
  return p ? CATEGORY_RANK[p.category] : 99;
}

interface BuilderProps {
  initialFrame?: StoredFrame | null;
  initialState?: { profile: Profile | null; routine: Routine | null } | null;
}

export function Builder({ initialFrame = null, initialState = null }: BuilderProps) {
  const searchParams = useSearchParams();
  const frameId = searchParams.get("frame");
  const syncIntent = useMemo(() => parseBuilderSyncParams(searchParams), [searchParams]);
  const { error: metaError } = useMeta();
  const { t, lang } = useI18n();
  const { status: authStatus } = useAuth();
  const signedIn = authStatus === "signed-in";
  const { byId: myProducts, loaded: myLoaded, failed: myFailed, reload: reloadMine } = useMyProducts();

  const initialMatchesFrame = Boolean(frameId && initialFrame?.id === frameId);
  const initialMatchesAccount = Boolean(!frameId && initialState);
  const initialHydrated = initialMatchesFrame || initialMatchesAccount;
  const seedProfile = initialMatchesFrame ? initialFrame!.profile : initialMatchesAccount ? initialState!.profile : null;
  const seedRoutine = initialMatchesAccount ? initialState!.routine : null;

  const [ready, setReady] = useState(initialHydrated);
  const [profile, setProfile] = useState<Profile>({ ...DEFAULT_PROFILE, ...seedProfile });
  const [hasProfile, setHasProfile] = useState(seedProfile !== null);
  const [routine, setRoutine] = useState<Routine>(seedRoutine ?? EMPTY_ROUTINE);
  const [products, setProducts] = useState<Record<string, Product>>({});
  const [frame, setFrame] = useState<StoredFrame | null>(initialMatchesFrame ? initialFrame : null);
  const [frameError, setFrameError] = useState<string | null>(null);
  const [category, setCategory] = useState("");
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<ScoreResult | null>(null);
  const [scoring, setScoring] = useState(false);
  const [scoreError, setScoreError] = useState<string | null>(null);
  const [syncError, setSyncError] = useState<string | null>(null);
  const [cycling, setCycling] = useState(Object.keys(seedRoutine?.pm_days ?? {}).length > 0);
  const skipFirstLoad = useRef(initialHydrated);
  const handledAddRef = useRef<string | null>(null);

  // 1. Load state: a RAG frame (?frame=id), the signed-in account, or what this browser saved last time.
  useEffect(() => {
    if (skipFirstLoad.current) {
      skipFirstLoad.current = false;
      // If server had no saved profile/routine yet, fall back to local browser draft.
      const scope = initialMatchesFrame ? frameId : null;
      if (!seedProfile) {
        const localP = loadProfile(scope);
        if (localP) {
          setHasProfile(true);
          setProfile({ ...DEFAULT_PROFILE, ...localP });
        }
      }
      if (!seedRoutine) {
        const localR = loadRoutine(scope);
        if (localR && (localR.am.length > 0 || localR.pm.length > 0)) {
          setRoutine(localR);
          setCycling(Object.keys(localR.pm_days ?? {}).length > 0);
        } else if (initialMatchesFrame && (syncIntent.frameAmIds.length > 0 || syncIntent.framePmIds.length > 0)) {
          setRoutine({ am: syncIntent.frameAmIds, pm: syncIntent.framePmIds, pm_days: {} });
        } else if (localR) {
          setRoutine(localR);
          setCycling(Object.keys(localR.pm_days ?? {}).length > 0);
        }
      }
      return;
    }
    let cancelled = false;
    setReady(false);
    (async () => {
      let scope: string | null = null;
      let initialProfile: Profile | null = null;
      let initialRoutine: Routine | null = null;
      if (frameId) {
        try {
          const f = await api.frame(frameId);
          if (cancelled) return;
          setFrame(f);
          scope = frameId;
          initialProfile = loadProfile(scope) ?? f.profile;
        } catch {
          if (cancelled) return;
          setFrame(null);
          setFrameError(t("Không tải được khung routine từ đường dẫn này. Bạn vẫn có thể tự build routine.", "Could not load the routine frame from this link. You can still build a routine yourself."));
        }
      }
      if (!scope && signedIn) {
        try {
          const saved = await api.getState();
          if (cancelled) return;
          initialProfile = saved.profile;
          initialRoutine = saved.routine;
          setSyncError(null);
        } catch {
          if (cancelled) return;
          setSyncError(t("Không tải được dữ liệu từ tài khoản; đang dùng dữ liệu trên máy này.", "Could not load your account data; using the data on this device."));
        }
      }
      // Refresh the person's own products after the routine is loaded: step 3a treats an own
      // product missing from that list as deleted, and the list from sign-in can be hours old.
      if (signedIn) {
        await reloadMine();
        if (cancelled) return;
      }
      initialProfile = initialProfile ?? loadProfile(scope);
      setHasProfile(initialProfile !== null);
      setProfile({ ...DEFAULT_PROFILE, ...initialProfile });
      const localR = loadRoutine(scope);
      const loaded =
        initialRoutine ??
        (localR && (localR.am.length > 0 || localR.pm.length > 0)
          ? localR
          : scope && (syncIntent.frameAmIds.length > 0 || syncIntent.framePmIds.length > 0)
            ? { am: syncIntent.frameAmIds, pm: syncIntent.framePmIds, pm_days: {} }
            : localR ?? EMPTY_ROUTINE);
      setRoutine(loaded);
      setCycling(Object.keys(loaded.pm_days ?? {}).length > 0);
      setReady(true);
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [frameId, signedIn, reloadMine]);

  const scope = frame?.id ?? null;

  // 2. Persist edits: in this browser, and to the account when signed in (not for frame routines).
  useEffect(() => {
    if (!ready) return;
    // Until the person has a profile of their own, the defaults on screen are not saved as one.
    if (hasProfile) saveProfile(profile, scope);
    saveRoutine(routine, scope);
    if (!signedIn || scope) return;
    const timer = setTimeout(() => {
      api
        .putState({ profile: hasProfile ? profile : null, routine })
        .then(() => setSyncError(null))
        .catch(() => setSyncError(t("Chưa lưu được lên tài khoản; thay đổi vẫn được giữ trên máy này.", "Not saved to your account yet; changes are kept on this device.")));
    }, SYNC_DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [ready, hasProfile, profile, routine, scope, signedIn]);

  // 2b. Sync a single product handed off from the AI assistant or catalog (?add=<id>&session=am|pm).
  useEffect(() => {
    if (!ready || !myLoaded || frameId || !syncIntent.add) return;
    const { id, session } = syncIntent.add;
    const key = `${id}:${session}`;
    if (handledAddRef.current === key) return;
    handledAddRef.current = key;

    let cancelled = false;
    (async () => {
      try {
        const product = isUserProductId(id) ? myProducts[id] : (products[id] ?? (await api.product(id)));
        if (cancelled) return;
        if (!product) {
          toast.error(t("Không tìm thấy sản phẩm để thêm vào routine.", "Could not find that product to add."));
          return;
        }
        add(product, session);
        toast.success(
          session === "am"
            ? t(`Đã thêm "${product.name}" vào buổi Sáng.`, `Added "${product.name}" to Morning.`)
            : t(`Đã thêm "${product.name}" vào buổi Tối.`, `Added "${product.name}" to Evening.`),
        );
      } catch {
        if (!cancelled) {
          toast.error(t("Không tải được sản phẩm để thêm vào routine.", "Could not load that product to add."));
        }
      } finally {
        if (!cancelled && typeof window !== "undefined") {
          window.history.replaceState(null, "", "/builder");
        }
      }
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, myLoaded, frameId, syncIntent.add, myProducts]);

  // 3a. The person's own products: drop the ones deleted since (e.g. on another device),
  //     and keep the cards in step with edits made in the dialog or on the account page.
  useEffect(() => {
    if (!ready || !myLoaded) return;
    if (!myFailed) setRoutine((r) => pruneUserIds(r, new Set(Object.keys(myProducts))));
    setProducts((prev) => {
      const changed = Object.keys(prev).filter((id) => isUserProductId(id) && myProducts[id] && myProducts[id] !== prev[id]);
      if (changed.length === 0) return prev;
      return { ...prev, ...Object.fromEntries(changed.map((id) => [id, myProducts[id]])) };
    });
  }, [ready, myLoaded, myFailed, myProducts]);

  // 3b. Fetch details for catalog products restored from storage (own products come from the list above).
  useEffect(() => {
    const own = [...new Set([...routine.am, ...routine.pm])].filter((id) => isUserProductId(id) && !products[id] && myProducts[id]);
    if (own.length) setProducts((prev) => ({ ...prev, ...Object.fromEntries(own.map((id) => [id, myProducts[id]])) }));
    const missing = [...new Set([...routine.am, ...routine.pm])].filter((id) => !isUserProductId(id) && !products[id]);
    if (missing.length === 0) return;
    let cancelled = false;
    Promise.allSettled(missing.map((id) => api.product(id))).then((results) => {
      if (cancelled) return;
      const found: Record<string, Product> = {};
      const gone: string[] = [];
      results.forEach((r, i) => {
        if (r.status === "fulfilled") found[r.value.id] = r.value;
        else if (r.reason instanceof ApiError && r.reason.status === 404) gone.push(missing[i]);
      });
      setProducts((prev) => ({ ...prev, ...found }));
      if (gone.length) {
        setRoutine((r) =>
          cleanDays({ ...r, am: r.am.filter((id) => !gone.includes(id)), pm: r.pm.filter((id) => !gone.includes(id)) }),
        );
      }
    });
    return () => {
      cancelled = true;
    };
  }, [routine, products, myProducts]);

  // 3c. Refresh cached catalog product names/sizes whenever the UI language toggles.
  useEffect(() => {
    const catalogIds = Object.keys(products).filter((id) => !isUserProductId(id));
    if (catalogIds.length === 0) return;
    let cancelled = false;
    Promise.allSettled(catalogIds.map((id) => api.product(id))).then((results) => {
      if (cancelled) return;
      const refreshed: Record<string, Product> = {};
      results.forEach((r) => {
        if (r.status === "fulfilled") refreshed[r.value.id] = r.value;
      });
      if (Object.keys(refreshed).length) setProducts((prev) => ({ ...prev, ...refreshed }));
    });
    return () => {
      cancelled = true;
    };
    // Only re-fetch existing catalog slots when the selected language changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lang]);

  // 4. Re-score whenever the profile or the routine changes. Wait for the person's own products,
  //    so a routine holding one that was deleted elsewhere is cleaned before it is scored.
  useEffect(() => {
    if (!ready || !myLoaded) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setScoring(true);
      api
        .score(profile, routine, controller.signal)
        .then((r) => {
          setResult(r);
          setScoreError(null);
        })
        .catch((e) => {
          if (e?.name === "AbortError") return;
          // Own products deleted on another device while this page was open: refresh the list so
          // step 3a drops them, and only report an error if they are somehow still listed.
          const stale = e instanceof ApiError && e.status === 422 ? staleUserIds(e.detail) : [];
          if (stale.length) {
            void reloadMine().then((list) => {
              if (!list || list.some((p) => stale.includes(p.id))) setScoreError(t("Dữ liệu routine hoặc profile không hợp lệ.", "The routine or profile data is invalid."));
            });
            return;
          }
          setScoreError(
            e instanceof ApiError && e.status === 422
              ? t("Dữ liệu routine hoặc profile không hợp lệ.", "The routine or profile data is invalid.")
              : t("Không kết nối được máy chủ chấm điểm.", "Could not reach the scoring server."),
          );
        })
        .finally(() => {
          if (!controller.signal.aborted) setScoring(false);
        });
    }, SCORE_DEBOUNCE_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
    // The score text comes back in the chosen language, so re-score when it changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, myLoaded, profile, routine, lang, signedIn]);

  const productScores = useMemo(() => {
    const map: Record<string, ProductScore> = {};
    result?.products.forEach((p) => (map[p.product_id] = p));
    return map;
  }, [result]);

  // ---------------------------------------------------------------- routine edits

  const add = (product: Product, session: Session) => {
    const cache = { ...products, [product.id]: product };
    setProducts(cache);
    setRoutine((r) => {
      if (r[session].includes(product.id)) return r;
      // Insert after the last step that should come before it, so the order stays sensible.
      const rank = CATEGORY_RANK[product.category];
      let at = r[session].length;
      while (at > 0 && rankOf(cache, r[session][at - 1]) > rank) at--;
      const next = [...r[session]];
      next.splice(at, 0, product.id);
      return { ...r, [session]: next };
    });
  };

  const move = (session: Session, index: number, delta: -1 | 1) =>
    setRoutine((r) => {
      const next = [...r[session]];
      const target = index + delta;
      if (target < 0 || target >= next.length) return r;
      [next[index], next[target]] = [next[target], next[index]];
      return { ...r, [session]: next };
    });

  const remove = (session: Session, index: number) =>
    setRoutine((r) => cleanDays({ ...r, [session]: r[session].filter((_, i) => i !== index) }));

  const setDays = (id: string, days: number[]) => {
    if (days.length === 0) return;
    setRoutine((r) => withDays(r, id, days));
  };

  const fix = (f: Fix) => {
    setRoutine((r) => applyFix(r, f, products));
    if (Object.keys(f.pm_days).length > 0) setCycling(true);
  };

  const toggleCycling = () => {
    if (cycling) {
      // Back to "every night" for every evening product.
      setRoutine((r) => ({ ...r, pm_days: {} }));
      setCycling(false);
    } else {
      setCycling(true);
    }
  };

  // ---------------------------------------------------------------- drag and drop

  // The column under the pointer; in the gap between columns, the one the dragged card overlaps.
  const collision: CollisionDetection = (args) => {
    const hits = pointerWithin(args);
    return hits.length ? hits : rectIntersection(args);
  };

  // Mouse: a 6px move starts a drag, so clicks on buttons inside a row still work.
  // Touch: press and hold briefly, so swiping still scrolls the page.
  const sensors = useSensors(
    useSensor(MouseSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 220, tolerance: 8 } }),
  );
  const [dragging, setDragging] = useState<DragItem | null>(null);
  const [drop, setDrop] = useState<DropTarget | null>(null);
  const pointerY = useRef<number | null>(null);

  useEffect(() => {
    if (!dragging) return;
    const onMouse = (e: MouseEvent) => (pointerY.current = e.clientY);
    const onTouch = (e: TouchEvent) => (pointerY.current = e.touches[0]?.clientY ?? pointerY.current);
    window.addEventListener("mousemove", onMouse);
    window.addEventListener("touchmove", onTouch, { passive: true });
    return () => {
      window.removeEventListener("mousemove", onMouse);
      window.removeEventListener("touchmove", onTouch);
    };
  }, [dragging]);

  const onDragStart = (e: DragStartEvent) => {
    const item = e.active.data.current as DragItem | undefined;
    if (!item) return;
    const start = e.activatorEvent as MouseEvent | TouchEvent;
    pointerY.current = "touches" in start ? (start.touches[0]?.clientY ?? null) : start.clientY;
    setDragging(item);
  };

  /** Where the item would land now: the column under it and the slot under the pointer. */
  const targetOf = (item: DragItem | null | undefined, over: { data: { current?: Record<string, unknown> } } | null): DropTarget | null => {
    const session = over?.data.current?.session as Session | undefined;
    if (!item || !session || pointerY.current === null) return null;
    const skip = item.kind === "step" && item.session === session ? item.id : null;
    return { session, index: indexAt(session, pointerY.current, skip) };
  };

  // Recomputed on every move and whenever the column under the pointer changes.
  const onDragMove = (e: DragMoveEvent | DragOverEvent) => {
    const next = targetOf(e.active.data.current as DragItem | undefined, e.over);
    if (next?.session !== drop?.session || next?.index !== drop?.index) setDrop(next);
  };

  const endDrag = () => {
    setDragging(null);
    setDrop(null);
    pointerY.current = null;
  };

  const onDragEnd = (e: DragEndEvent) => {
    const item = e.active.data.current as DragItem | undefined;
    // Measured at the moment of release, not from the last move: the page may have scrolled since.
    const target = targetOf(item, e.over);
    endDrag();
    if (!item || !target || !e.over) return;
    if (isDuplicate(routine, item, target)) {
      const name = item.kind === "new" ? item.product.name : (products[item.id]?.name ?? item.id);
      toast.info(
        target.session === "am"
          ? t(`${name} đã có trong buổi sáng.`, `${name} is already in the morning.`)
          : t(`${name} đã có trong buổi tối.`, `${name} is already in the evening.`),
      );
      return;
    }
    if (item.kind === "new") setProducts((prev) => ({ ...prev, [item.product.id]: item.product }));
    setRoutine((r) => dropInto(r, item, target));
  };

  const draggedProduct = dragging ? (dragging.kind === "new" ? dragging.product : (dragging.product ?? products[dragging.id])) : null;

  const autoSort = (session: Session) =>
    setRoutine((r) => ({
      ...r,
      [session]: [...r[session]].sort((a, b) => rankOf(products, a) - rankOf(products, b)),
    }));

  const clearAll = () => setRoutine(EMPTY_ROUTINE);

  // From a suggested step or warning: show that type in the product list. The old search words
  // go, or "Tìm kem chống nắng" after searching "cerave" would show an empty list.
  const pickCategory = (c: string) => {
    setCategory(c);
    setQuery("");
    // Always bring the list into view on narrow screens; on wide ones it sits beside the routine.
    if (window.matchMedia("(max-width: 1023px)").matches) {
      document.getElementById("search-heading")?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  if (metaError) {
    return <p className="py-16 text-center text-danger">{t("Không kết nối được tới máy chủ. Hãy kiểm tra backend đang chạy.", "Could not reach the server. Check that the backend is running.")}</p>;
  }

  return (
    <div className="grid gap-6 pb-20 xl:pb-0">
      <EditorialHeader
        eyebrow={<BotanicalPill>{t("Đối chiếu 1.485 cặp hoạt chất theo thời gian thực", "Live cross-check across 1,485 active pairs")}</BotanicalPill>}
        title="Routine"
        accent="studio"
        description={t("Kéo sản phẩm vào buổi sáng và buổi tối, kéo để đổi thứ tự. Điểm được tính lại sau mỗi thay đổi.", "Drag products into your morning and evening, and drag to reorder. The score updates after every change.")}
        actions={
          <div className="flex flex-wrap items-center gap-2" data-testid="builder-stats">
            <Stat icon={<SunIcon className="size-3.5 text-warning" />} label={t(`${routine.am.length} bước sáng`, `${routine.am.length} AM steps`)} />
            <Stat icon={<MoonIcon className="size-3.5 text-info" />} label={t(`${routine.pm.length} bước tối`, `${routine.pm.length} PM steps`)} />
            <Stat icon={<WalletIcon className="size-3.5 text-muted-foreground" />} label={formatVnd(result?.total_cost_vnd ?? 0)} />
            <Button variant="outline" size="sm" onClick={clearAll} disabled={routine.am.length + routine.pm.length === 0}>
              <Trash2Icon />
              {t("Xoá hết", "Clear all")}
            </Button>
          </div>
        }
      />
      {frameError && <Banner tone="warning">{frameError}</Banner>}
      {syncError && <Banner tone="warning">{syncError}</Banner>}
      {frame && <Banner tone="info">{t("Routine này bắt đầu từ khung do trợ lý tư vấn gợi ý. Hồ sơ da đã được điền sẵn.", "This routine starts from a frame suggested by the assistant. Your skin profile is already filled in.")}</Banner>}

      <ProfileBar
        profile={profile}
        onChange={(next) => {
          setProfile(next);
          setHasProfile(true);
        }}
        fromQuiz={hasProfile}
      />

      <DndContext
        id="routine-builder-dnd"
        sensors={sensors}
        collisionDetection={collision}
        onDragStart={onDragStart}
        onDragMove={onDragMove}
        onDragOver={onDragMove}
        onDragEnd={onDragEnd}
        onDragCancel={endDrag}
        accessibility={{
          screenReaderInstructions: {
            draggable: t(
              "Dùng nút Thêm hoặc các nút lên, xuống để sắp xếp bằng bàn phím.",
              "Use the add buttons or the up and down buttons to arrange with a keyboard.",
            ),
          },
          announcements: {
            onDragStart: () => t("Đang kéo sản phẩm.", "Dragging a product."),
            onDragOver: ({ over }) =>
              over ? (over.data.current?.session === "am" ? t("Trên buổi sáng.", "Over the morning.") : t("Trên buổi tối.", "Over the evening.")) : undefined,
            onDragEnd: ({ over }) => (over ? t("Đã thả sản phẩm.", "Product dropped.") : t("Đã huỷ kéo.", "Drag cancelled.")),
            onDragCancel: () => t("Đã huỷ kéo.", "Drag cancelled."),
          },
        }}
      >
      <div className="grid items-start gap-5 lg:grid-cols-[18rem_minmax(0,1fr)] xl:grid-cols-[18rem_minmax(0,1fr)_21rem]">
        <div className="min-w-0 lg:sticky lg:top-20">
          <ProductSearch
            category={category}
            onCategoryChange={setCategory}
            query={query}
            onQueryChange={setQuery}
            routine={routine} onAdd={add} weather={profile.weather} profile={profile} />
        </div>

        <div className="grid min-w-0 gap-5">
          {frame && <FrameGuide frame={frame} routine={routine} products={products} onPickCategory={pickCategory} />}
          {/* Stacked: side by side, the columns are too narrow to show product names. */}
          <div className="grid grid-cols-[minmax(0,1fr)] gap-5">
            {(["am", "pm"] as const).map((session) => (
              <RoutineColumn
                key={session}
                session={session}
                routine={routine}
                products={products}
                scores={productScores}
                issues={result?.issues ?? []}
                cycling={cycling}
                headerExtra={
                  session === "pm" ? (
                    <Button
                      variant="outline"
                      size="sm"
                      aria-pressed={cycling}
                      onClick={toggleCycling}
                      title={t("Chọn tối nào dùng sản phẩm nào (skin cycling)", "Choose which nights to use each product (skin cycling)")}
                      className="aria-pressed:border-primary aria-pressed:bg-accent aria-pressed:text-accent-foreground"
                    >
                      <CalendarDaysIcon />
                      {t("Lịch theo ngày", "Weekly plan")}
                    </Button>
                  ) : undefined
                }
                onMove={(i, d) => move(session, i, d)}
                onRemove={(i) => remove(session, i)}
                onAutoSort={() => autoSort(session)}
                onSetDays={setDays}
                onApplyFix={fix}
                onPickCategory={pickCategory}
                starter={
                  // No makeup: the evening starts with the cleanser (sunscreen comes off with it).
                  session === "pm" && profile.makeup === "none" ? ["cleanser", "serum", "moisturizer"] : undefined
                }
                dropIndex={drop?.session === session ? drop.index : null}
                draggingId={dragging?.kind === "step" && dragging.session === session ? dragging.id : null}
              />
            ))}
          </div>
          {cycling && (
            <>
              <div className="flex flex-wrap items-center gap-3">
                <Button
                  variant="secondary"
                  onClick={() => setRoutine((r) => classicCycling(r, products))}
                  disabled={routine.pm.length === 0}
                >
                  {t("Dùng mẫu skin cycling 4 đêm", "Use the 4-night skin cycling template")}
                </Button>
                <span className="text-sm text-muted-foreground">{t("Tẩy da chết T2, T6; retinoid T3, T7; các tối còn lại phục hồi.", "Exfoliate Mon, Fri; retinoid Tue, Sat; recovery on the other nights.")}</span>
              </div>
              <WeekPlan routine={routine} products={products} issues={result?.issues ?? []} />
            </>
          )}
        </div>

        <div id="score-panel" className="min-w-0 scroll-mt-20 lg:col-span-2 xl:sticky xl:top-20 xl:col-span-1 xl:max-h-[calc(100dvh-6rem)] xl:overflow-y-auto xl:pb-2">
          <ScorePanel result={result} loading={scoring} error={scoreError} onApplyFix={fix} onPickCategory={pickCategory} />
        </div>
      </div>
      <DragOverlay dropAnimation={null}>
        {draggedProduct && <DragPreview product={draggedProduct} />}
      </DragOverlay>
      </DndContext>
      {/* Below the wide layout the score panel sits under the routine; keep the total in reach. */}
      {result && result.products.length > 0 && (
        <a
          href="#score-panel"
          data-testid="score-bar"
          className="fixed inset-x-3 bottom-3 z-30 flex items-center gap-3 rounded-2xl border bg-card/95 px-4 py-2.5 shadow-lg backdrop-blur xl:hidden"
        >
          <span className={cn("num rounded-lg px-2 py-1 text-lg font-bold", LEVEL_BADGE[level(result.total)])}>{result.total}</span>
          <span className="min-w-0 flex-1">
            <span className="block text-sm font-semibold">{result.grade}</span>
            <span className="block truncate text-xs text-muted-foreground">
              {result.issues.filter((i) => i.severity !== "info").length
                ? t(`${result.issues.filter((i) => i.severity !== "info").length} điều cần chú ý`, `${result.issues.filter((i) => i.severity !== "info").length} things to check`)
                : t("Không có cảnh báo", "No warnings")}
            </span>
          </span>
          {scoring ? <Loader2Icon className="size-4 animate-spin text-muted-foreground" /> : <ChevronUpIcon className="size-4 text-muted-foreground" />}
          <span className="sr-only">{t("Xem chi tiết điểm", "See score details")}</span>
        </a>
      )}
    </div>
  );
}

function Stat({ icon, label }: { icon: React.ReactNode; label: string }) {
  return (
    <span className="num inline-flex h-9 items-center gap-1.5 rounded-full border border-foreground/10 bg-card px-3.5 text-xs font-medium shadow-[0_1px_2px_rgba(20,35,27,0.03)]">
      {icon}
      {label}
    </span>
  );
}

/** The card that follows the pointer while dragging. */
function DragPreview({ product }: { product: Product }) {
  const { label } = useMeta();
  return (
    <div
      data-testid="drag-preview"
      className="flex w-64 cursor-grabbing items-center gap-2.5 rounded-lg border-2 border-primary bg-card px-3 py-2 shadow-xl shadow-black/15 rotate-1"
    >
      <GripVerticalIcon className="size-4 shrink-0 text-primary" aria-hidden="true" />
      <div className="min-w-0">
        <p className="truncate text-xs text-muted-foreground">
          {product.brand}, {label("categories", product.category).toLowerCase()}
        </p>
        <p className="truncate text-sm font-medium">{product.name}</p>
      </div>
    </div>
  );
}

function Banner({ tone, children }: { tone: "warning" | "info"; children: React.ReactNode }) {
  return (
    <p className={cn("rounded-2xl border border-foreground/8 px-4 py-3 text-sm", tone === "warning" ? "bg-warning-soft" : "bg-info-soft")}>{children}</p>
  );
}
