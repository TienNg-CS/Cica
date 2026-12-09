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
import { useI18n } from "@/lib/i18n";

function ResetForm() {
  const token = useSearchParams().get("token") ?? "";
  const [password, setPassword] = useState("");
  const { t } = useI18n();
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (password !== confirm) {
      setError(t("Mật khẩu nhập lại không khớp.", "The passwords do not match."));
      return;
    }
    setBusy(true);
    try {
      await api.resetPassword(token, password);
      setDone(true);
    } catch (err) {
      setError(errorMessage(err, t("Không đặt lại được mật khẩu.", "Could not reset the password.")));
    } finally {
      setBusy(false);
    }
  };

  if (!token) {
    return (
      <AuthCard title={t("Liên kết không hợp lệ", "Invalid link")} description={t("Liên kết đặt lại mật khẩu bị thiếu hoặc sai. Hãy yêu cầu một liên kết mới.", "The reset link is missing or wrong. Please request a new one.")}>
        <Button asChild>
          <Link href="/forgot-password">{t("Yêu cầu liên kết mới", "Request a new link")}</Link>
        </Button>
      </AuthCard>
    );
  }

  if (done) {
    return (
      <AuthCard
        title={t("Đã đặt mật khẩu mới", "New password set")}
        description={t("Để bảo vệ tài khoản, bạn đã được đăng xuất khỏi mọi thiết bị. Hãy đăng nhập lại bằng mật khẩu mới.", "To protect your account, you have been signed out everywhere. Sign in again with your new password.")}
      >
        <Button asChild>
          <Link href="/login">{t("Đăng nhập", "Sign in")}</Link>
        </Button>
      </AuthCard>
    );
  }

  return (
    <AuthCard title={t("Đặt mật khẩu mới", "Set a new password")} description={t("Mật khẩu cần ít nhất 8 ký tự.", "The password needs at least 8 characters.")}>
      <form className="grid gap-5" onSubmit={submit} noValidate>
        <div className="grid gap-2">
          <Label htmlFor="new-password">{t("Mật khẩu mới", "New password")}</Label>
          <Input id="new-password" type="password" autoComplete="new-password" required minLength={8} className="h-10" value={password} onChange={(e) => setPassword(e.target.value)} />
        </div>
        <div className="grid gap-2">
          <Label htmlFor="confirm">{t("Nhập lại mật khẩu mới", "Confirm new password")}</Label>
          <Input id="confirm" type="password" autoComplete="new-password" required className="h-10" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
        </div>
        {error && (
          <Alert variant="destructive" role="alert" className="border-danger/30 bg-danger-soft">
            <TriangleAlertIcon />
            <AlertDescription>
              {error}{" "}
              {(error.includes("hết hạn") || error.includes("expired")) && (
                <Link href="/forgot-password" className="font-medium underline">
                  {t("Yêu cầu liên kết mới", "Request a new link")}
                </Link>
              )}
            </AlertDescription>
          </Alert>
        )}
        <Button type="submit" size="lg" className="h-10" disabled={busy || !password || !confirm}>
          {busy && <Loader2Icon className="animate-spin" />}
          {t("Đặt mật khẩu mới", "Set new password")}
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
