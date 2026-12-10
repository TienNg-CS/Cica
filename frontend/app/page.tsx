import { HomeClient } from "@/components/HomeClient";
import { pruneUserIds } from "@/lib/routineIds";
import {
  getServerLang,
  getServerMyProducts,
  getServerScore,
  getServerState,
  requireServerUser,
} from "@/lib/serverApi";
import { DEFAULT_PROFILE, normalizeProfile } from "@/lib/types";

export default async function HomePage() {
  const user = await requireServerUser("/");
  const [lang, state, mine] = await Promise.all([
    getServerLang(),
    getServerState(),
    getServerMyProducts(),
  ]);

  const profile = normalizeProfile(state?.profile ?? null);
  let routine = state?.routine ?? null;
  if (routine && mine) {
    routine = pruneUserIds(routine, new Set(mine.map((item) => item.id)));
  }

  const result =
    routine && routine.am.length + routine.pm.length > 0
      ? await getServerScore({ ...DEFAULT_PROFILE, ...profile }, routine)
      : null;

  return (
    <HomeClient
      initialUser={user}
      initialProfile={profile}
      initialRoutine={routine}
      initialResult={result}
      initialLang={lang}
    />
  );
}
