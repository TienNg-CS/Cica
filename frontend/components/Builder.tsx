"use client";

import { useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { ApiError, api } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import { loadProfile, loadRoutine, saveProfile, saveRoutine } from "@/lib/storage";
import {
  CATEGORY_RANK,
  DEFAULT_PROFILE,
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

const EMPTY_ROUTINE: Routine = { am: [], pm: [] };
const SCORE_DEBOUNCE_MS = 200;

function rankOf(products: Record<string, Product>, id: string): number {
  const p = products[id];
  return p ? CATEGORY_RANK[p.category] : 99;
}

export function Builder() {
  const frameId = useSearchParams().get("frame");
  const { error: metaError } = useMeta();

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

  // 1. Load state: a RAG frame (?frame=id) or what this browser saved last time.
  useEffect(() => {
    let cancelled = false;
    setReady(false);
    (async () => {
      let scope: string | null = null;
      let initialProfile: Profile | null = null;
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
          setFrameError("Không tải được khung routine từ đường dẫn này. Bạn vẫn có thể tự build routine.");
        }
      }
      initialProfile = initialProfile ?? loadProfile();
      setHasProfile(initialProfile !== null);
      setProfile({ ...DEFAULT_PROFILE, ...initialProfile });
      setRoutine(loadRoutine(scope) ?? EMPTY_ROUTINE);
      setReady(true);
    })();
    return () => {
      cancelled = true;
    };
  }, [frameId]);

  const scope = frame?.id ?? null;

  // 2. Persist edits.
  useEffect(() => {
    if (!ready) return;
    saveProfile(profile, scope);
    saveRoutine(routine, scope);
  }, [ready, profile, routine, scope]);

  // 3. Fetch details for products restored from storage.
  useEffect(() => {
    const missing = [...new Set([...routine.am, ...routine.pm])].filter((id) => !products[id]);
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
        setRoutine((r) => ({ am: r.am.filter((id) => !gone.includes(id)), pm: r.pm.filter((id) => !gone.includes(id)) }));
      }
    });
    return () => {
      cancelled = true;
    };
  }, [routine, products]);

  // 4. Re-score whenever the profile or the routine changes.
  useEffect(() => {
    if (!ready) return;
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
          setScoreError(
            e instanceof ApiError && e.status === 422
              ? "Dữ liệu routine hoặc profile không hợp lệ."
              : "Không kết nối được máy chủ chấm điểm.",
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
  }, [ready, profile, routine]);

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
    setRoutine((r) => ({ ...r, [session]: r[session].filter((_, i) => i !== index) }));

  const autoSort = (session: Session) =>
    setRoutine((r) => ({
      ...r,
      [session]: [...r[session]].sort((a, b) => rankOf(products, a) - rankOf(products, b)),
    }));

  const clearAll = () => setRoutine(EMPTY_ROUTINE);

  if (metaError) {
    return <p className="notice notice-bad">Không kết nối được tới máy chủ. Hãy kiểm tra backend đang chạy.</p>;
  }

  return (
    <div className="stack">
      <div className="row" style={{ flexWrap: "wrap" }}>
        <h1 style={{ margin: 0 }}>Build routine</h1>
        <span className="spacer" />
        <button
          type="button"
          className="btn btn-sm"
          onClick={clearAll}
          disabled={routine.am.length + routine.pm.length === 0}
        >
          Xoá hết
        </button>
      </div>
      {frameError && <p className="notice notice-warn">{frameError}</p>}
      {frame && (
        <p className="notice">Routine này bắt đầu từ khung do trợ lý tư vấn gợi ý. Profile đã được điền sẵn.</p>
      )}

      <ProfileBar profile={profile} onChange={setProfile} fromQuiz={hasProfile} />

      <div className="builder">
        <div className="builder-col">
          <ProductSearch category={category} onCategoryChange={setCategory} routine={routine} onAdd={add} />
        </div>
        <div className="builder-col">
          {frame && <FrameGuide frame={frame} routine={routine} products={products} onPickCategory={setCategory} />}
          <div className="sessions">
            {(["am", "pm"] as const).map((session) => (
              <RoutineColumn
                key={session}
                session={session}
                ids={routine[session]}
                products={products}
                scores={productScores}
                onMove={(i, d) => move(session, i, d)}
                onRemove={(i) => remove(session, i)}
                onAutoSort={() => autoSort(session)}
              />
            ))}
          </div>
        </div>
        <div className="builder-col score-col">
          <div className="sticky">
            <ScorePanel result={result} loading={scoring} error={scoreError} />
          </div>
        </div>
      </div>
    </div>
  );
}
