"use client";

// Kho sản phẩm: dùng API /products thật (tìm kiếm + lọc theo loại).
// Sắp xếp theo giá đang làm trên các sản phẩm đã tải; khi kho lớn nên chuyển sang sắp xếp ở backend.

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";

import { api, formatVnd } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import { FLAG_LABELS } from "@/lib/score";
import type { Product } from "@/lib/types";

const PAGE_SIZE = 24;
type Sort = "name" | "price-asc" | "price-desc";

export default function ProductsPage() {
  const { meta, label } = useMeta();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [sort, setSort] = useState<Sort>("name");
  const [items, setItems] = useState<Product[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [selected, setSelected] = useState<Product | null>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);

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
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false);
        });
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

  const sorted = useMemo(() => {
    if (sort === "name") return items;
    const price = (p: Product) => p.price_vnd ?? (sort === "price-asc" ? Infinity : -Infinity);
    return [...items].sort((a, b) => (sort === "price-asc" ? price(a) - price(b) : price(b) - price(a)));
  }, [items, sort]);

  const open = (p: Product) => {
    setSelected(p);
    dialogRef.current?.showModal();
  };

  return (
    <div className="stack">
      <div>
        <h1 style={{ marginBottom: 4 }}>Kho sản phẩm</h1>
        <p className="muted" style={{ margin: 0 }}>
          Sản phẩm chăm da có bán ở Việt Nam, kèm hoạt chất và các thành phần cần lưu ý.
        </p>
      </div>

      <div className="catalog-toolbar card">
        <input
          className="input"
          type="search"
          placeholder="Tìm theo tên hoặc thương hiệu..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          aria-label="Tìm sản phẩm"
        />
        <select className="select" value={sort} onChange={(e) => setSort(e.target.value as Sort)} aria-label="Sắp xếp">
          <option value="name">Theo thương hiệu</option>
          <option value="price-asc">Giá thấp đến cao</option>
          <option value="price-desc">Giá cao đến thấp</option>
        </select>
      </div>

      <div className="chips" role="group" aria-label="Lọc theo loại sản phẩm">
        <button type="button" className="chip" aria-pressed={category === ""} onClick={() => setCategory("")}>
          Tất cả
        </button>
        {meta?.categories.map((o) => (
          <button
            key={o.value}
            type="button"
            className="chip"
            aria-pressed={category === o.value}
            onClick={() => setCategory(o.value)}
          >
            {o.label}
          </button>
        ))}
      </div>

      {error && <p className="notice notice-bad">Không tải được danh sách sản phẩm.</p>}
      <p className="small muted" style={{ margin: 0 }}>
        {loading && items.length === 0 ? "Đang tải..." : `${total} sản phẩm`}
      </p>

      {!loading && !error && items.length === 0 ? (
        <div className="empty">Không tìm thấy sản phẩm phù hợp.</div>
      ) : (
        <ul className="catalog-grid">
          {sorted.map((p) => (
            <li key={p.id} className="card catalog-card">
              <div className="catalog-thumb" aria-hidden="true">
                {p.brand.slice(0, 1)}
              </div>
              <div className="brand-name">{p.brand}</div>
              <h3 className="catalog-name">{p.name}</h3>
              <div className="tags">
                <span className="tag">{label("categories", p.category)}</span>
                {p.active_classes.slice(0, 3).map((a) => (
                  <span key={a} className="tag tag-active">
                    {label("actives", a)}
                  </span>
                ))}
                {p.flags.slice(0, 2).map((f) => (
                  <span key={f} className="tag tag-flag">
                    {FLAG_LABELS[f] ?? f}
                  </span>
                ))}
              </div>
              <div className="row catalog-foot">
                <strong>{formatVnd(p.price_vnd)}</strong>
                <span className="small muted">{p.size}</span>
                <span className="spacer" />
                <button type="button" className="btn btn-sm" onClick={() => open(p)}>
                  Chi tiết
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}

      {items.length < total && (
        <button type="button" className="btn" onClick={loadMore} disabled={loading} style={{ alignSelf: "center" }}>
          Xem thêm
        </button>
      )}

      <dialog ref={dialogRef} className="product-dialog" onClose={() => setSelected(null)} aria-labelledby="dialog-title">
        {selected && (
          <div className="stack">
            <div className="row" style={{ alignItems: "flex-start" }}>
              <div style={{ minWidth: 0 }}>
                <div className="brand-name">{selected.brand}</div>
                <h2 id="dialog-title" style={{ margin: 0 }}>
                  {selected.name}
                </h2>
              </div>
              <span className="spacer" />
              <button type="button" className="icon-btn" onClick={() => dialogRef.current?.close()} aria-label="Đóng">
                ✕
              </button>
            </div>

            <dl className="summary">
              <div>
                <dt>Loại</dt>
                <dd>{label("categories", selected.category)}</dd>
              </div>
              <div>
                <dt>Giá tham khảo</dt>
                <dd>
                  {formatVnd(selected.price_vnd)}
                  {selected.size ? ` · ${selected.size}` : ""}
                </dd>
              </div>
              <div>
                <dt>Kết cấu</dt>
                <dd>{selected.texture ? label("textures", selected.texture) : "Chưa rõ"}</dd>
              </div>
              <div>
                <dt>Loại da khuyên dùng</dt>
                <dd>
                  {selected.skin_types.length
                    ? selected.skin_types.map((s) => label("skin_types", s)).join(", ")
                    : "Mọi loại da"}
                </dd>
              </div>
            </dl>

            {selected.active_classes.length > 0 && (
              <div>
                <h3>Hoạt chất</h3>
                <div className="tags">
                  {selected.active_classes.map((a) => (
                    <span key={a} className="tag tag-active">
                      {label("actives", a)}
                    </span>
                  ))}
                </div>
              </div>
            )}
            {selected.flags.length > 0 && (
              <div>
                <h3>Cần lưu ý</h3>
                <div className="tags">
                  {selected.flags.map((f) => (
                    <span key={f} className="tag tag-flag">
                      {FLAG_LABELS[f] ?? f}
                    </span>
                  ))}
                </div>
              </div>
            )}
            <div>
              <h3>Thành phần</h3>
              <p className="small muted" style={{ margin: 0 }}>
                {selected.ingredients.join(", ")}
              </p>
            </div>
            {!selected.verified && (
              <p className="notice notice-warn small" style={{ margin: 0 }}>
                Dữ liệu mẫu, chưa đối chiếu với bao bì chính hãng.
              </p>
            )}
            <div className="row" style={{ flexWrap: "wrap" }}>
              <span className="spacer" />
              <button type="button" className="btn" onClick={() => dialogRef.current?.close()}>
                Đóng
              </button>
              <Link href="/builder" className="btn btn-primary">
                Mở Routine builder
              </Link>
            </div>
          </div>
        )}
      </dialog>
    </div>
  );
}
