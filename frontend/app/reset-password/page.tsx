"use client";

import { Loader2Icon, TriangleAlertIcon } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";

import { AuthCard } from "@/components/AuthCard";
import { PageLoading } from "@/components/AuthGate";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, errorMessage } from "@/lib/api";

function ResetForm() {
  const token = useSearchParams().get("token") ?? "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (password !== confirm) {
      setError("Mật khẩu nhập lại không khớp.");
      return;
    }
    setBusy(true);
    try {
      await api.resetPassword(token, password);
      setDone(true);
    } catch (err) {
      setError(errorMessage(err, "Không đặt lại được mật khẩu."));
    } finally {
      setBusy(false);
    }
  };

  if (!token) {
    return (
      <AuthCard title="Liên kết không hợp lệ" description="Liên kết đặt lại mật khẩu bị thiếu hoặc sai. Hãy yêu cầu một liên kết mới.">
        <Button asChild>
          <Link href="/forgot-password">Yêu cầu liên kết mới</Link>
        </Button>
      </AuthCard>
    );
  }

  if (done) {
    return (
      <AuthCard
        title="Đã đặt mật khẩu mới"
        description="Để bảo vệ tài khoản, bạn đã được đăng xuất khỏi mọi thiết bị. Hãy đăng nhập lại bằng mật khẩu mới."
      >
        <Button asChild>
          <Link href="/login">Đăng nhập</Link>
        </Button>
      </AuthCard>
    );
  }

  return (
    <AuthCard title="Đặt mật khẩu mới" description="Mật khẩu cần ít nhất 8 ký tự.">
      <form className="grid gap-5" onSubmit={submit} noValidate>
        <div className="grid gap-2">
          <Label htmlFor="new-password">Mật khẩu mới</Label>
          <Input id="new-password" type="password" autoComplete="new-password" required minLength={8} className="h-10" value={password} onChange={(e) => setPassword(e.target.value)} />
        </div>
        <div className="grid gap-2">
          <Label htmlFor="confirm">Nhập lại mật khẩu mới</Label>
          <Input id="confirm" type="password" autoComplete="new-password" required className="h-10" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
        </div>
        {error && (
          <Alert variant="destructive" role="alert" className="border-danger/30 bg-danger-soft">
            <TriangleAlertIcon />
            <AlertDescription>
              {error}{" "}
              {error.includes("hết hạn") && (
                <Link href="/forgot-password" className="font-medium underline">
                  Yêu cầu liên kết mới
                </Link>
              )}
            </AlertDescription>
          </Alert>
        )}
        <Button type="submit" size="lg" className="h-10" disabled={busy || !password || !confirm}>
          {busy && <Loader2Icon className="animate-spin" />}
          Đặt mật khẩu mới
        </Button>
      </form>
    </AuthCard>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<PageLoading />}>
      <ResetForm />
    </Suspense>
  );
}
