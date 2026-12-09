"use client";

import { Loader2Icon, TriangleAlertIcon } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type FormEvent } from "react";

import { PageLoading } from "@/components/AuthGate";
import { GoogleSignIn } from "@/components/GoogleSignIn";
import { ScoreLabel } from "@/components/ScoreLabel";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

type Mode = "login" | "register";

const SAMPLE = [
  { key: "skin_fit", label: { vi: "Độ hợp da", en: "Skin fit" }, score: 88, weight: 0.25 },
  { key: "irritation", label: { vi: "Mức kích ứng", en: "Irritation" }, score: 85, weight: 0.2 },
  { key: "conflicts", label: { vi: "Xung đột hoạt chất", en: "Active conflicts" }, score: 100, weight: 0.2 },
  { key: "completeness", label: { vi: "Độ đầy đủ các bước", en: "Completeness" }, score: 100, weight: 0.15 },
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
      <section className="hidden flex-col justify-between gap-10 rounded-2xl bg-primary p-10 text-primary-foreground lg:flex">
        <div className="max-w-md">
          <h1 className="text-4xl leading-tight font-bold tracking-tight">{t("Biết routine hợp với da bạn đến đâu, trước khi mua.", "Know how well a routine suits your skin before you buy.")}</h1>
          <p className="mt-4 text-base leading-relaxed text-primary-foreground/85">
            {t(
              "Chọn sản phẩm có bán ở Việt Nam, xếp thành routine sáng và tối. SkinRoutine chấm điểm theo làn da của bạn, chỉ ra hoạt chất xung đột và cách sửa.",
              "Pick products sold in Vietnam and arrange them into a morning and evening routine. SkinRoutine scores it for your skin, points out conflicting actives and how to fix them.",
            )}
          </p>
        </div>
        <ScoreLabel
          total={88}
          grade={t("Rất phù hợp", "Great fit")}
          criteria={SAMPLE.map((c) => ({ ...c, label: pick(c.label), reasons: [] }))}
          expandable={false}
          className="max-w-sm border-primary-foreground/0 shadow-xl shadow-black/15"
          footnote={t("Ví dụ: routine tối 4 bước cho da hỗn hợp, mới bắt đầu dùng hoạt chất.", "Example: a 4-step evening routine for combination skin, new to actives.")}
        />
      </section>

      <div className="flex items-center justify-center py-4 lg:py-10">
        <Card className="w-full max-w-md">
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
              {mode === "register" && (
                <div className="grid gap-2">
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
              )}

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
