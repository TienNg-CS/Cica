"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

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
  /**
   * Fetch the list again. Pages that trust "missing from the list" to mean "deleted" (the routine
   * builder, the home page) call this after loading the routine: the list loaded at sign-in can be
   * hours old and miss products added on another device. Resolves to the fresh list, or null when
   * the fetch failed (or no one is signed in).
   */
  reload: () => Promise<Product[] | null>;
  /** Put a product just created or edited into the list without refetching. */
  upsert: (product: Product) => void;
  remove: (id: string) => Promise<void>;
}

const MyProductsContext = createContext<MyProductsState | null>(null);

export function MyProductsProvider({
  initialItems = null,
  children,
}: {
  initialItems?: Product[] | null;
  children: ReactNode;
}) {
  const { status } = useAuth();
  const [items, setItems] = useState<Product[]>(initialItems ?? []);
  const [loaded, setLoaded] = useState(initialItems !== null || status === "signed-out");
  const [failed, setFailed] = useState(false);
  const skipInitialFetch = useRef(initialItems !== null);

  // Only the newest request may set the list: an older response arriving late must not undo a newer one.
  const latest = useRef(0);

  const reload = useCallback(async (): Promise<Product[] | null> => {
    if (status !== "signed-in") return null;
    const request = ++latest.current;
    try {
      const list = await api.myProducts();
      if (request === latest.current) {
        setItems(list);
        setFailed(false);
      }
      return list;
    } catch {
      // Keep what we had; callers must not hang waiting, nor drop ids from a routine because of it.
      if (request === latest.current) setFailed(true);
      return null;
    } finally {
      if (request === latest.current) setLoaded(true);
    }
  }, [status]);

  useEffect(() => {
    if (status === "signed-in") {
      if (skipInitialFetch.current) {
        skipInitialFetch.current = false;
        return;
      }
      setLoaded(false);
      void reload();
    } else {
      skipInitialFetch.current = false;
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
      if (status !== "signed-in") return;
      await api.deleteMyProduct(id);
      setItems((list) => list.filter((p) => p.id !== id));
    },
    [status],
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
