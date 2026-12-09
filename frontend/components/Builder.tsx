"use client";

import { CalendarDaysIcon, Trash2Icon } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { PageHeader } from "@/components/PageHeader";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { applyFix, classicCycling, cleanDays, withDays } from "@/lib/cycling";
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

export function Builder() {
  const frameId = useSearchParams().get("frame");
  const { error: metaError } = useMeta();
  const { t, lang } = useI18n();
  const { status: authStatus, token } = useAuth();
  const { byId: myProducts, loaded: myLoaded, failed: myFailed, reload: reloadMine } = useMyProducts();

  const [ready, setReady] = useState(false);
  const [profile, setProfile] = useState<Profile>(DEFAULT_PROFILE);
  const [hasProfile, setHasProfile] = useState(false);
  const [routine, setRoutine] = useState<Routine>(EMPTY_ROUTINE);
  const [products, setProducts] = useState<Record<string, Product>>({});
  const [frame, setFrame] = useState<StoredFrame | null>(null);
  const [frameError, setFrameError] = useState<string | null>(null);
  const [category, setCategory] = useState("");
  const [result, setResult] = useState<ScoreResult | null>(null);
  const [scoring, setScoring] = useState(false);
  const [scoreError, setScoreError] = useState<string | null>(null);
  const [syncError, setSyncError] = useState<string | null>(null);
  const [cycling, setCycling] = useState(false);

  // 1. Load state: a RAG frame (?frame=id), the signed-in account, or what this browser saved last time.
  useEffect(() => {
    if (authStatus === "loading") return;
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
      if (!scope && token) {
        try {
          const saved = await api.getState(token);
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
      if (token) {
        await reloadMine();
        if (cancelled) return;
      }
      initialProfile = initialProfile ?? loadProfile(scope);
      setHasProfile(initialProfile !== null);
      setProfile({ ...DEFAULT_PROFILE, ...initialProfile });
      const loaded = initialRoutine ?? loadRoutine(scope) ?? EMPTY_ROUTINE;
      setRoutine(loaded);
      setCycling(Object.keys(loaded.pm_days ?? {}).length > 0);
      setReady(true);
    })();
    return () => {
      cancelled = true;
    };
  }, [frameId, authStatus, token, reloadMine]);

  const scope = frame?.id ?? null;

  // 2. Persist edits: in this browser, and to the account when signed in (not for frame routines).
  useEffect(() => {
    if (!ready) return;
    saveProfile(profile, scope);
    saveRoutine(routine, scope);
    if (!token || scope) return;
    const timer = setTimeout(() => {
      api
        .putState(token, { profile, routine })
        .then(() => setSyncError(null))
        .catch(() => setSyncError(t("Chưa lưu được lên tài khoản; thay đổi vẫn được giữ trên máy này.", "Not saved to your account yet; changes are kept on this device.")));
    }, SYNC_DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [ready, profile, routine, scope, token]);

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

  // 4. Re-score whenever the profile or the routine changes. Wait for the person's own products,
  //    so a routine holding one that was deleted elsewhere is cleaned before it is scored.
  useEffect(() => {
    if (!ready || !myLoaded) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setScoring(true);
      api
        .score(profile, routine, controller.signal, token)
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
  }, [ready, myLoaded, profile, routine, lang, token]);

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

  const autoSort = (session: Session) =>
    setRoutine((r) => ({
      ...r,
      [session]: [...r[session]].sort((a, b) => rankOf(products, a) - rankOf(products, b)),
    }));

  const clearAll = () => setRoutine(EMPTY_ROUTINE);

  if (metaError) {
    return <p className="py-16 text-center text-danger">{t("Không kết nối được tới máy chủ. Hãy kiểm tra backend đang chạy.", "Could not reach the server. Check that the backend is running.")}</p>;
  }

  return (
    <div className="grid gap-5">
      <PageHeader
        className="mb-0"
        title="Routine builder"
        description={t("Thêm sản phẩm vào buổi sáng và buổi tối. Điểm được tính lại sau mỗi thay đổi.", "Add products to your morning and evening. The score updates after every change.")}
        actions={
          <Button variant="outline" size="sm" onClick={clearAll} disabled={routine.am.length + routine.pm.length === 0}>
            <Trash2Icon />
            {t("Xoá hết", "Clear all")}
          </Button>
        }
      />
      {frameError && <Banner tone="warning">{frameError}</Banner>}
      {syncError && <Banner tone="warning">{syncError}</Banner>}
      {frame && <Banner tone="info">{t("Routine này bắt đầu từ khung do trợ lý tư vấn gợi ý. Hồ sơ da đã được điền sẵn.", "This routine starts from a frame suggested by the assistant. Your skin profile is already filled in.")}</Banner>}

      <ProfileBar profile={profile} onChange={setProfile} fromQuiz={hasProfile} />

      <div className="grid items-start gap-5 lg:grid-cols-[18rem_minmax(0,1fr)] xl:grid-cols-[18rem_minmax(0,1fr)_21rem]">
        <div className="min-w-0 lg:sticky lg:top-20">
          <ProductSearch category={category} onCategoryChange={setCategory} routine={routine} onAdd={add} />
        </div>

        <div className="grid min-w-0 gap-5">
          {frame && <FrameGuide frame={frame} routine={routine} products={products} onPickCategory={setCategory} />}
          <div className="grid grid-cols-[minmax(0,1fr)] gap-5 2xl:grid-cols-[repeat(2,minmax(0,1fr))]">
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

        <div className="min-w-0 lg:col-span-2 xl:sticky xl:top-20 xl:col-span-1 xl:max-h-[calc(100dvh-6rem)] xl:overflow-y-auto xl:pb-2">
          <ScorePanel result={result} loading={scoring} error={scoreError} onApplyFix={fix} />
        </div>
      </div>
    </div>
  );
}

function Banner({ tone, children }: { tone: "warning" | "info"; children: React.ReactNode }) {
  return (
    <p className={cn("rounded-lg px-3 py-2 text-sm", tone === "warning" ? "bg-warning-soft" : "bg-info-soft")}>{children}</p>
  );
}
