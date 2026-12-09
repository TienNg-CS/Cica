"use client";

import { FlaskConicalIcon, Loader2Icon, ShieldAlertIcon, TriangleAlertIcon, WandSparklesIcon, GaugeIcon } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type FormEvent } from "react";

import { PageLoading } from "@/components/AuthGate";
import { GoogleSignIn } from "@/components/GoogleSignIn";
import { Aurora } from "@/components/fx/Aurora";
import { RevealText } from "@/components/fx/RevealText";
import { ScoreDemo } from "@/components/fx/ScoreDemo";
import { TiltCard } from "@/components/fx/TiltCard";
import { Collapse, FadeIn, m } from "@/components/motion";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

type Mode = "login" | "register";

const FEATURES = [
  { icon: GaugeIcon, text: { vi: "Chấm điểm theo làn da", en: "Scored for your skin" } },
  { icon: ShieldAlertIcon, text: { vi: "Bắt xung đột & chất dị ứng", en: "Catches clashes & allergens" } },
  { icon: WandSparklesIcon, text: { vi: "Sửa một chạm", en: "One-tap fixes" } },
];

// Placed around the demo card, in the hero's free space, never over the card.
const CHIPS = [
  { label: "Niacinamide", className: "-top-10 right-2" },
  { label: "Ceramide NP", className: "top-[40%] -right-28" },
  { label: "Retinol 0.3%", className: "-bottom-11 left-6" },
  { label: "SPF 50+", className: "bottom-0 -right-20" },
];

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const { status, login, register } = useAuth();
  const { t, pick } = useI18n();
  const [mode, setMode] = useState<Mode>(params.get("mode") === "register" ? "register" : "login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Only allow redirects inside this site.
  const next = params.get("next");
  const target = next && next.startsWith("/") && !next.startsWith("//") && !next.startsWith("/login") ? next : "/";

  useEffect(() => setError(null), [mode]);

  // Already signed in (or just signed in): continue to where the person was going.
  useEffect(() => {
    if (status === "signed-in") router.replace(target);
  }, [status, target, router]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (mode === "register" && password !== confirm) {
      setError(t("Mật khẩu nhập lại không khớp.", "The passwords do not match."));
      return;
    }
    setBusy(true);
    try {
      if (mode === "login") await login(email, password);
      else await register(email, password);
    } catch (err) {
      setError(errorMessage(err, mode === "login" ? t("Đăng nhập không thành công.", "Sign-in failed.") : t("Đăng ký không thành công.", "Sign-up failed.")));
    } finally {
      setBusy(false);
    }
  };

  if (status === "loading") return <PageLoading />;
  if (status === "signed-in") return <PageLoading label={t("Đang chuyển trang...", "Redirecting...")} />;

  return (
    <div className="grid items-stretch gap-8 lg:grid-cols-[1.05fr_1fr] lg:gap-12">
      <section
        data-testid="login-hero"
        className="relative isolate hidden flex-col justify-between gap-8 overflow-hidden rounded-2xl bg-primary p-8 text-primary-foreground shadow-xl shadow-primary/20 lg:flex xl:p-10"
      >
        <Aurora className="-z-10" />
        <div className="max-w-lg">
          <FadeIn>
            <span className="inline-flex items-center gap-2 rounded-full border border-primary-foreground/25 bg-primary-foreground/10 px-3 py-1 text-xs font-medium backdrop-blur-sm">
              <FlaskConicalIcon className="size-3.5" aria-hidden="true" />
              {t("Phòng lab thành phần cho làn da của bạn", "An ingredient lab for your skin")}
            </span>
          </FadeIn>
          <RevealText
            delay={0.1}
            className="mt-4 text-[2.15rem] leading-[1.15] font-bold tracking-tight text-balance xl:text-[2.5rem]"
            text={t("Biết routine hợp với da bạn đến đâu, trước khi mua.", "Know how well a routine suits your skin before you buy.")}
          />
          <FadeIn delay={0.55}>
            <p className="mt-3 text-[0.95rem] leading-relaxed text-primary-foreground/85">
              {t(
                "Chọn sản phẩm có bán ở Việt Nam, xếp thành routine sáng và tối. SkinRoutine chấm điểm theo làn da của bạn, chỉ ra hoạt chất xung đột và cách sửa.",
                "Pick products sold in Vietnam and arrange them into a morning and evening routine. SkinRoutine scores it for your skin, points out conflicting actives and how to fix them.",
              )}
            </p>
          </FadeIn>
          <ul className="mt-5 flex flex-wrap gap-2 text-xs font-medium">
            {FEATURES.map((f, n) => (
              <m.li
                key={f.icon.displayName ?? n}
                className="flex items-center gap-1.5 rounded-full bg-primary-foreground/10 py-1 pr-3 pl-1 ring-1 ring-primary-foreground/20"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.75 + n * 0.12, duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
              >
                <span className="grid size-6 place-items-center rounded-full bg-primary-foreground/15">
                  <f.icon className="size-3.5" aria-hidden="true" />
                </span>
                {pick(f.text)}
              </m.li>
            ))}
          </ul>
        </div>

        <FadeIn delay={0.4} className="relative max-w-sm pb-8">
          {/* Ingredient names drifting around the demo, like a lab bench. */}
          {CHIPS.map((c, n) => (
            <span
              key={c.label}
              aria-hidden="true"
              className={cn(
                "float-chip absolute z-10 hidden rounded-full border border-primary-foreground/25 bg-primary-foreground/15 px-2.5 py-1 text-[0.7rem] font-medium whitespace-nowrap backdrop-blur-md xl:block",
                c.className,
              )}
              style={{ animationDelay: `${n * -1.3}s` }}
            >
              {c.label}
            </span>
          ))}
          <TiltCard>
            <ScoreDemo />
          </TiltCard>
        </FadeIn>
      </section>

      <div className="relative flex flex-col items-center justify-center gap-5 py-4 lg:py-10">
        {/* Phones: a short animated banner instead of the full showcase. */}
        <section
          data-testid="login-hero-mobile"
          className="relative isolate w-full max-w-md overflow-hidden rounded-2xl bg-primary px-5 py-6 text-primary-foreground shadow-lg shadow-primary/20 lg:hidden"
        >
          <Aurora className="-z-10" />
          <RevealText
            as="p"
            className="text-2xl leading-tight font-bold tracking-tight text-balance"
            text={t("Biết routine hợp với da bạn đến đâu, trước khi mua.", "Know how well a routine suits your skin before you buy.")}
          />
          <ul className="mt-4 flex flex-wrap gap-1.5 text-[0.7rem] font-medium">
            {FEATURES.map((f, n) => (
              <m.li
                key={n}
                className="flex items-center gap-1 rounded-full bg-primary-foreground/12 px-2.5 py-1 ring-1 ring-primary-foreground/20"
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.5 + n * 0.1 }}
              >
                <f.icon className="size-3" aria-hidden="true" />
                {pick(f.text)}
              </m.li>
            ))}
          </ul>
        </section>
        <FadeIn delay={0.15} className="w-full max-w-md">
        <Card className="w-full max-w-md shadow-lg shadow-primary/5">
          <CardContent>
            <form className="grid gap-5" onSubmit={submit} noValidate>
              <div className="grid gap-1.5">
                <h2 className="text-xl font-bold tracking-tight">
                  {mode === "login" ? t("Chào mừng quay lại", "Welcome back") : t("Tạo tài khoản SkinRoutine", "Create a SkinRoutine account")}
                </h2>
                <p className="text-sm text-muted-foreground">
                  {mode === "login"
                    ? t("Đăng nhập để mở hồ sơ da và routine đã lưu.", "Sign in to open your saved skin profile and routine.")
                    : t("Dùng email của bạn. Mật khẩu cần ít nhất 8 ký tự.", "Use your email. The password needs at least 8 characters.")}
                </p>
              </div>

              <Tabs value={mode} onValueChange={(v) => setMode(v as Mode)}>
                <TabsList className="grid h-9 w-full grid-cols-2" aria-label={t("Đăng nhập hoặc đăng ký", "Sign in or sign up")}>
                  <TabsTrigger value="login">{t("Đăng nhập", "Sign in")}</TabsTrigger>
                  <TabsTrigger value="register">{t("Đăng ký", "Sign up")}</TabsTrigger>
                </TabsList>
              </Tabs>

              <div className="grid gap-2">
                <Label htmlFor="email">Email</Label>
                <Input
                  id="email"
                  type="email"
                  autoComplete="email"
                  required
                  className="h-10"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
              <div className="grid gap-2">
                <div className="flex items-center justify-between">
                  <Label htmlFor="password">{t("Mật khẩu", "Password")}</Label>
                  {mode === "login" && (
                    <Link href="/forgot-password" className="text-sm text-primary underline-offset-4 hover:underline">
                      {t("Quên mật khẩu?", "Forgot password?")}
                    </Link>
                  )}
                </div>
                <Input
                  id="password"
                  type="password"
                  autoComplete={mode === "login" ? "current-password" : "new-password"}
                  required
                  minLength={mode === "register" ? 8 : undefined}
                  className="h-10"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </div>
              {/* Slides open when switching to sign-up. Padding keeps the focus ring inside the clipped area. */}
              <Collapse open={mode === "register"} className="-m-1">
                <div className="grid gap-2 p-1">
                  <Label htmlFor="confirm">{t("Nhập lại mật khẩu", "Confirm password")}</Label>
                  <Input
                    id="confirm"
                    type="password"
                    autoComplete="new-password"
                    required
                    className="h-10"
                    value={confirm}
                    onChange={(e) => setConfirm(e.target.value)}
                  />
                </div>
              </Collapse>

              {error && (
                <Alert variant="destructive" role="alert" className="border-danger/30 bg-danger-soft">
                  <TriangleAlertIcon />
                  <AlertDescription>{error}</AlertDescription>
                </Alert>
              )}

              <Button type="submit" size="lg" className="h-10" disabled={busy || !email || !password}>
                {busy && <Loader2Icon className="animate-spin" />}
                {mode === "login" ? t("Đăng nhập", "Sign in") : t("Tạo tài khoản", "Create account")}
              </Button>

              <div className="flex items-center gap-3 text-xs text-muted-foreground" aria-hidden="true">
                <span className="h-px flex-1 bg-border" />
                {t("hoặc", "or")}
                <span className="h-px flex-1 bg-border" />
              </div>
              <GoogleSignIn onSuccess={() => undefined} onError={setError} />
            </form>
          </CardContent>
        </Card>
        </FadeIn>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<PageLoading />}>
      <LoginForm />
    </Suspense>
  );
}
