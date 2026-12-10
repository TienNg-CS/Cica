import { QuizClient } from "@/components/QuizClient";
import { getServerState, requireServerUser } from "@/lib/serverApi";
import { normalizeProfile } from "@/lib/types";

export default async function QuizPage() {
  await requireServerUser("/quiz");
  const state = await getServerState();
  return <QuizClient initialProfile={normalizeProfile(state?.profile ?? null)} />;
}
