import { AiClient } from "@/components/AiClient";
import { getServerAiMeta, getServerState, requireServerUser } from "@/lib/serverApi";
import { normalizeProfile } from "@/lib/types";

export default async function AiPage() {
  await requireServerUser("/ai");
  const [aiMeta, state] = await Promise.all([getServerAiMeta(), getServerState()]);
  return <AiClient initialAiMeta={aiMeta} initialProfile={normalizeProfile(state?.profile ?? null)} />;
}
