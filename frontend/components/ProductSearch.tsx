"use client";

import { useEffect, useState } from "react";

import { api, formatVnd } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import { FLAG_LABELS } from "@/lib/score";
import type { Product, Routine, Session } from "@/lib/types";

const PAGE_SIZE = 20;

interface Props {
  category: string;
  onCategoryChange: (category: string) => void;
  routine: Routine;
  onAdd: (product: Product, session: Session) => void;
}

export function ProductSearch({ category, onCategoryChange, routine, onAdd }: Props) {
  const { meta, label } = useMeta();
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<Product[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);

  // Debounced search; restarts from the first page whenever the query or category changes.
  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setLoading(true);
      api
        .products({ q: query.trim(), category, limit: PAGE_SIZE }, controller.signal)
        .then((page) => {
          setItems(page.items);
          setTotal(page.total);
          setError(false);
        })
        .catch((e) => {
          if (e?.name !== "AbortError") setError(true);
        })
        .finally(() => setLoading(false));
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query, category]);

  const loadMore = () => {
    setLoading(true);
    api
      .products({ q: query.trim(), category, limit: PAGE_SIZE, offset: items.length })
      .then((page) => {
        setItems((prev) => [...prev, ...page.items]);
        setTotal(page.total);
      })
      .catch(() => setError(true))
      .finally(() => setLoading(false));
  };

  return (
    <section className="card stack" aria-labelledby="search-heading">
      <h2 id="search-heading" style={{ margin: 0 }}>
        Sản phẩm
      </h2>
      <input
        className="input"
        type="search"
        placeholder="Tìm theo tên hoặc thương hiệu..."
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        aria-label="Tìm sản phẩm"
      />
      <select
        className="select"
        value={category}
        onChange={(e) => onCategoryChange(e.target.value)}
        aria-label="Lọc theo loại sản phẩm"
      >
        <option value="">Tất cả loại</option>
        {meta?.categories.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>

      {error && <p className="notice notice-bad">Không tải được danh sách sản phẩm.</p>}
      <p className="small muted" style={{ margin: 0 }}>
        {loading && items.length === 0 ? "Đang tìm..." : `${total} sản phẩm`}
      </p>

      <ul className="product-list">
        {items.map((p) => (
          <li key={p.id} className="product-item">
            <div>
              <div className="brand-name">{p.brand}</div>
              <div className="name">{p.name}</div>
            </div>
            <div className="tags">
              <span className="tag">{label("categories", p.category)}</span>
              {p.active_classes.slice(0, 4).map((a) => (
                <span key={a} className="tag tag-active">
                  {label("actives", a)}
                </span>
              ))}
              {p.flags.map((f) => (
                <span key={f} className="tag tag-flag">
                  {FLAG_LABELS[f] ?? f}
                </span>
              ))}
            </div>
            <div className="row">
              <span className="small muted">
                {formatVnd(p.price_vnd)}
                {p.size ? ` · ${p.size}` : ""}
              </span>
              <span className="spacer" />
              <button
                type="button"
                className="btn btn-sm"
                disabled={routine.am.includes(p.id)}
                onClick={() => onAdd(p, "am")}
                aria-label={`Thêm ${p.name} vào buổi sáng`}
              >
                + Sáng
              </button>
              <button
                type="button"
                className="btn btn-sm"
                disabled={routine.pm.includes(p.id)}
                onClick={() => onAdd(p, "pm")}
                aria-label={`Thêm ${p.name} vào buổi tối`}
              >
                + Tối
              </button>
            </div>
          </li>
        ))}
      </ul>
      {items.length < total && (
        <button type="button" className="btn" onClick={loadMore} disabled={loading}>
          Xem thêm
        </button>
      )}
    </section>
  );
}
