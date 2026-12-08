"use client";

// Home for signed-in users: their current routine score, skin profile and the tools.

import { ChevronRightIcon, FlaskConicalIcon, ListChecksIcon, SparklesIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";

import { PageLoading } from "@/components/AuthGate";
import { ScoreLabel } from "@/components/ScoreLabel";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, formatVnd } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useMeta } from "@/lib/meta";
import { loadProfile, loadRoutine } from "@/lib/storage";
import { DEFAULT_PROFILE, type Profile, type Routine, type ScoreResult } from "@/lib/types";
import { cn } from "@/lib/utils";

const TOOLS = [
  { href: "/ai", icon: SparklesIcon, title: "Hỏi trợ lý AI", text: "Kể về làn da, nhận khung routine gợi ý." },
  { href: "/products", icon: FlaskConicalIcon, title: "Tra cứu kho sản phẩm", text: "Hoạt chất, thành phần cần lưu ý và giá." },
  { href: "/quiz", icon: ListChecksIcon, title: "Làm lại quiz làn da", text: "Cập nhật khi da bạn thay đổi theo mùa." },
];

const SEVERITY_DOT = { danger: "bg-danger", warning: "bg-warning", info: "bg-info" } as const;

export default function HomePage() {
  const { user, token } = useAuth();
  const { label } = useMeta();
  const [loading, setLoading] = useState(true);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [routine, setRoutine] = useState<Routine | null>(null);
  const [result, setResult] = useState<ScoreResult | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      let p = loadProfile();
      let r = loadRoutine();
      if (token) {
        try {
          const state = await api.getState(token);
          p = state.profile ?? p;
          r = state.routine ?? r;
        } catch {
          // fall back to what this browser has
        }
      }
      if (cancelled) return;
      setProfile(p);
      setRoutine(r);
      if (r && r.am.length + r.pm.length > 0) {
        try {
          const scored = await api.score({ ...DEFAULT_PROFILE, ...p }, r);
          if (!cancelled) setResult(scored);
        } catch {
          // the routine is still shown without a score
        }
      }
      if (!cancelled) setLoading(false);
    })();
    return () => {
      cancelled = true;
    };
  }, [token]);

  if (!user || loading) return <PageLoading />;

  const name = user.email.split("@")[0];
  const steps = routine ? routine.am.length + routine.pm.length : 0;
  const cycling = routine?.pm_days && Object.keys(routine.pm_days).length > 0;
  const attention = (result?.issues ?? []).filter((i) => i.severity !== "info").slice(0, 3);

  return (
    <div className="grid gap-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Chào {name}</h1>
        <p className="mt-1.5 text-muted-foreground">
          {result
            ? `Routine của bạn đang ở mức ${result.grade.toLowerCase()}, ${result.total} trên 100 điểm.`
            : "Bắt đầu bằng hồ sơ da, rồi dựng routine đầu tiên từ kho sản phẩm."}
        </p>
      </div>

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        {result && routine ? (
          <div className="grid gap-6 md:grid-cols-[minmax(0,20rem)_1fr]">
            <ScoreLabel total={result.total} grade={result.grade} criteria={result.criteria} costVnd={result.total_cost_vnd} />
            <div className="grid content-start gap-5">
              <dl className="grid grid-cols-3 divide-x rounded-xl border bg-card">
                <Stat label="Buổi sáng" value={`${routine.am.length} bước`} />
                <Stat label="Buổi tối" value={`${routine.pm.length} bước`} />
                <Stat label="Lịch tuần" value={cycling ? "Skin cycling" : "Mỗi tối"} />
              </dl>
              {attention.length > 0 ? (
                <section aria-labelledby="attention-heading">
                  <h2 id="attention-heading" className="mb-2 text-sm font-semibold">
                    Cần chú ý
                  </h2>
                  <ul className="grid gap-2">
                    {attention.map((i, n) => (
                      <li key={`${i.code}-${n}`} className="flex gap-3 rounded-lg border bg-card px-3 py-2.5 text-sm leading-snug">
                        <span className={cn("mt-1.5 size-2 shrink-0 rounded-full", SEVERITY_DOT[i.severity])} aria-hidden="true" />
                        <span>{i.message}</span>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : (
                <p className="rounded-lg bg-good-soft px-3 py-2.5 text-sm">Không có cảnh báo nào. Routine của bạn đang ổn định.</p>
              )}
              <div className="flex flex-wrap gap-2">
                <Button asChild size="lg" className="h-10">
                  <Link href="/builder">Mở Routine builder</Link>
                </Button>
                {attention.some((i) => i.fix) && (
                  <span className="self-center text-sm text-muted-foreground">Có gợi ý sửa nhanh trong builder.</span>
                )}
              </div>
            </div>
          </div>
        ) : (
          <Card className="[--card-spacing:--spacing(8)]">
            <CardContent className="grid justify-items-start gap-4">
              <span className="grid size-11 place-items-center rounded-xl bg-accent text-accent-foreground">
                <ListChecksIcon />
              </span>
              <div>
                <h2 className="text-lg font-semibold">{steps ? "Routine chưa được chấm điểm" : "Bạn chưa có routine nào"}</h2>
                <p className="mt-1 max-w-md text-sm text-muted-foreground">
                  Thêm sữa rửa mặt, kem dưỡng và kem chống nắng là đủ một routine cơ bản. Điểm sẽ hiện ngay khi bạn thêm sản phẩm.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button asChild size="lg" className="h-10">
                  <Link href="/builder">Dựng routine đầu tiên</Link>
                </Button>
                <Button asChild size="lg" variant="outline" className="h-10">
                  <Link href="/ai">Hỏi trợ lý AI</Link>
                </Button>
              </div>
            </CardContent>
          </Card>
        )}

        <div className="grid gap-6">
          <Card>
            <CardHeader>
              <CardTitle>Hồ sơ da</CardTitle>
              <CardDescription>{profile ? "Điểm routine được tính theo hồ sơ này." : "Chưa có hồ sơ da."}</CardDescription>
              <CardAction>
                <Button asChild size="sm" variant="outline">
                  <Link href={profile ? "/account?tab=skin" : "/quiz"}>{profile ? "Chỉnh sửa" : "Làm quiz"}</Link>
                </Button>
              </CardAction>
            </CardHeader>
            {profile && (
              <CardContent className="grid gap-3 text-sm">
                <p>
                  <span className="font-medium">{label("skin_types", profile.skin_type)}</span>
                  <span className="text-muted-foreground">, {label("sensitivities", profile.sensitivity).toLowerCase()}</span>
                </p>
                {profile.concerns.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {profile.concerns.map((c) => (
                      <Badge key={c} variant="secondary" className="bg-accent text-accent-foreground">
                        {label("concerns", c)}
                      </Badge>
                    ))}
                  </div>
                )}
                <p className="num text-muted-foreground">
                  Ngân sách: {profile.budget_vnd ? formatVnd(profile.budget_vnd) : "không giới hạn"}
                </p>
              </CardContent>
            )}
          </Card>

          <nav aria-label="Công cụ" className="grid divide-y overflow-hidden rounded-xl border bg-card">
            {TOOLS.map((t) => (
              <ToolLink key={t.href} href={t.href} icon={<t.icon className="size-4" />} title={t.title} text={t.text} />
            ))}
          </nav>
        </div>
      </div>

    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="px-3 py-3 sm:px-4">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="num mt-0.5 text-sm font-semibold sm:text-base">{value}</dd>
    </div>
  );
}

function ToolLink({ href, icon, title, text }: { href: string; icon: ReactNode; title: string; text: string }) {
  return (
    <Link href={href} className="group flex items-center gap-3 px-4 py-3.5 outline-none hover:bg-muted/60 focus-visible:bg-muted">
      <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-accent text-accent-foreground">{icon}</span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-medium">{title}</span>
        <span className="block text-xs text-muted-foreground">{text}</span>
      </span>
      <ChevronRightIcon className="size-4 text-muted-foreground transition-transform group-hover:translate-x-0.5" />
    </Link>
  );
}
