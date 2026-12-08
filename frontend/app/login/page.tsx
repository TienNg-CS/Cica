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

type Mode = "login" | "register";

const SAMPLE = [
  { key: "skin_fit", label: "Độ hợp da", score: 88, weight: 0.25, reasons: [] },
  { key: "irritation", label: "Mức kích ứng", score: 85, weight: 0.2, reasons: [] },
  { key: "conflicts", label: "Xung đột hoạt chất", score: 100, weight: 0.2, reasons: [] },
  { key: "completeness", label: "Độ đầy đủ các bước", score: 100, weight: 0.15, reasons: [] },
];

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const { status, login, register } = useAuth();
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
      setError("Mật khẩu nhập lại không khớp.");
      return;
    }
    setBusy(true);
    try {
      if (mode === "login") await login(email, password);
      else await register(email, password);
    } catch (err) {
      setError(errorMessage(err, mode === "login" ? "Đăng nhập không thành công." : "Đăng ký không thành công."));
    } finally {
      setBusy(false);
    }
  };

  if (status === "loading") return <PageLoading />;
  if (status === "signed-in") return <PageLoading label="Đang chuyển trang..." />;

  return (
    <div className="grid items-stretch gap-8 lg:grid-cols-[1.05fr_1fr] lg:gap-12">
      <section className="hidden flex-col justify-between gap-10 rounded-2xl bg-primary p-10 text-primary-foreground lg:flex">
        <div className="max-w-md">
          <h1 className="text-4xl leading-tight font-bold tracking-tight">Biết routine hợp với da bạn đến đâu, trước khi mua.</h1>
          <p className="mt-4 text-base leading-relaxed text-primary-foreground/85">
            Chọn sản phẩm có bán ở Việt Nam, xếp thành routine sáng và tối. SkinRoutine chấm điểm theo làn da của bạn,
            chỉ ra hoạt chất xung đột và cách sửa.
          </p>
        </div>
        <ScoreLabel
          total={88}
          grade="Rất phù hợp"
          criteria={SAMPLE}
          expandable={false}
          className="max-w-sm border-primary-foreground/0 shadow-xl shadow-black/15"
          footnote="Ví dụ: routine tối 4 bước cho da hỗn hợp, mới bắt đầu dùng hoạt chất."
        />
      </section>

      <div className="flex items-center justify-center py-4 lg:py-10">
        <Card className="w-full max-w-md">
          <CardContent>
            <form className="grid gap-5" onSubmit={submit} noValidate>
              <div className="grid gap-1.5">
                <h2 className="text-xl font-bold tracking-tight">
                  {mode === "login" ? "Chào mừng quay lại" : "Tạo tài khoản SkinRoutine"}
                </h2>
                <p className="text-sm text-muted-foreground">
                  {mode === "login"
                    ? "Đăng nhập để mở hồ sơ da và routine đã lưu."
                    : "Dùng email của bạn. Mật khẩu cần ít nhất 8 ký tự."}
                </p>
              </div>

              <Tabs value={mode} onValueChange={(v) => setMode(v as Mode)}>
                <TabsList className="grid h-9 w-full grid-cols-2" aria-label="Đăng nhập hoặc đăng ký">
                  <TabsTrigger value="login">Đăng nhập</TabsTrigger>
                  <TabsTrigger value="register">Đăng ký</TabsTrigger>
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
                  <Label htmlFor="password">Mật khẩu</Label>
                  {mode === "login" && (
                    <Link href="/forgot-password" className="text-sm text-primary underline-offset-4 hover:underline">
                      Quên mật khẩu?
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
                  <Label htmlFor="confirm">Nhập lại mật khẩu</Label>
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
                {mode === "login" ? "Đăng nhập" : "Tạo tài khoản"}
              </Button>

              <div className="flex items-center gap-3 text-xs text-muted-foreground" aria-hidden="true">
                <span className="h-px flex-1 bg-border" />
                hoặc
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
