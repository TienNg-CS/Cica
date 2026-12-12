import { AiClient } from "@/components/AiClient";
import { getServerAiChats, getServerAiMeta, getServerState, requireServerUser } from "@/lib/serverApi";
import { normalizeProfile } from "@/lib/types";

export default async function AiPage() {
  await requireServerUser("/ai");
  const [aiMeta, state, initialChats] = await Promise.all([
    getServerAiMeta(),
    getServerState(),
    getServerAiChats(),
  ]);
  return (
    <AiClient
      initialAiMeta={aiMeta}
      initialProfile={normalizeProfile(state?.profile ?? null)}
      initialRoutine={state?.routine ?? null}
      initialChats={initialChats}
    />
  );
}
