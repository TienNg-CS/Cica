import { PageLoading } from "@/components/AuthGate";
import { Skeleton } from "@/components/ui/skeleton";

// Shown the moment a tab is clicked, while the next page's data is fetched on the server.
// Without it the old page stays frozen until the new one is ready, which feels like a hang.
export default function Loading() {
  return (
    <div className="space-y-6" aria-busy="true">
      <div className="sr-only">
        <PageLoading />
      </div>
      <div className="space-y-3">
        <Skeleton className="h-8 w-64 max-w-full" />
        <Skeleton className="h-4 w-96 max-w-full" />
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 6 }, (_, i) => (
          <Skeleton key={i} className="h-40 rounded-xl" />
        ))}
      </div>
    </div>
  );
}
