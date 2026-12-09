"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { api } from "./api";
import { useAuth } from "./auth";
import type { Product } from "./types";

interface MyProductsState {
  /** The signed-in person's own products, newest first. */
  items: Product[];
  /** True once the list has been fetched (or failed), so callers can stop waiting. */
  loaded: boolean;
  /** The last fetch failed: the list may be incomplete, so don't treat missing ids as deleted. */
  failed: boolean;
  byId: Record<string, Product>;
  reload: () => Promise<void>;
  /** Put a product just created or edited into the list without refetching. */
  upsert: (product: Product) => void;
  remove: (id: string) => Promise<void>;
}

const MyProductsContext = createContext<MyProductsState | null>(null);

export function MyProductsProvider({ children }: { children: ReactNode }) {
  const { status, token } = useAuth();
  const [items, setItems] = useState<Product[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);

  const reload = useCallback(async () => {
    if (!token) return;
    try {
      setItems(await api.myProducts(token));
      setFailed(false);
    } catch {
      // Keep what we had; callers must not hang waiting, nor drop ids from a routine because of it.
      setFailed(true);
    } finally {
      setLoaded(true);
    }
  }, [token]);

  useEffect(() => {
    if (status === "signed-in") {
      setLoaded(false);
      void reload();
    } else if (status === "signed-out") {
      setItems([]);
      setFailed(false);
      setLoaded(true);
    }
  }, [status, reload]);

  const upsert = useCallback((product: Product) => {
    const own = { ...product, custom: true };
    setItems((list) => (list.some((p) => p.id === own.id) ? list.map((p) => (p.id === own.id ? own : p)) : [own, ...list]));
  }, []);

  const remove = useCallback(
    async (id: string) => {
      if (!token) return;
      await api.deleteMyProduct(token, id);
      setItems((list) => list.filter((p) => p.id !== id));
    },
    [token],
  );

  const byId = useMemo(() => Object.fromEntries(items.map((p) => [p.id, p])), [items]);

  return (
    <MyProductsContext.Provider value={{ items, loaded, failed, byId, reload, upsert, remove }}>{children}</MyProductsContext.Provider>
  );
}

export function useMyProducts(): MyProductsState {
  const value = useContext(MyProductsContext);
  if (!value) throw new Error("useMyProducts must be used inside MyProductsProvider");
  return value;
}
