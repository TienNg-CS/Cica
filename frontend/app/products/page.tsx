import { ProductsClient } from "@/components/ProductsClient";
import { filtersFromParams } from "@/lib/catalog";
import { getServerFacets, getServerProducts, requireServerUser } from "@/lib/serverApi";

const PAGE_SIZE = 24;

function toSearchParams(raw: Record<string, string | string[] | undefined>): URLSearchParams {
  const sp = new URLSearchParams();
  for (const [key, value] of Object.entries(raw)) {
    if (Array.isArray(value)) value.forEach((v) => sp.append(key, v));
    else if (value !== undefined) sp.set(key, value);
  }
  return sp;
}

export default async function ProductsPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const sp = toSearchParams(await searchParams);
  const qs = sp.toString();
  await requireServerUser("/products", qs ? `?${qs}` : "");

  const filters = filtersFromParams(sp);
  const [facets, page] = await Promise.all([
    getServerFacets(),
    getServerProducts({ ...filters, q: filters.q.trim(), limit: PAGE_SIZE }),
  ]);

  return (
    <ProductsClient
      initialFacets={facets}
      initialItems={page?.items ?? []}
      initialTotal={page?.total ?? 0}
      initialLoaded={page !== null}
    />
  );
}
