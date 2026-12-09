// What the photo-reading step tells the person when a read fails.

/**
 * The backend's own sentence when it sent one (a failed read, the daily limit, a photo too large),
 * otherwise `fallback`. Anything else (a proxy timeout's bare 500, a dropped connection, a validation
 * list) is not something the person can act on, so they are told to enter the product by hand.
 */
export function photoReadError(error: unknown, fallback: string): string {
  if (error instanceof Error && "status" in error && "detail" in error) {
    const detail = (error as { detail: unknown }).detail;
    if (typeof detail === "string" && detail.trim()) return detail;
  }
  return fallback;
}
