"use client";

import { CheckCircle2Icon, Loader2Icon, TriangleAlertIcon } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

interface Props {
  onDeleteRequested: () => void;
}

export function SecurityPanel({ onDeleteRequested }: Props) {
  const { user, token, refresh } = useAuth();
  const { t } = useI18n();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!user || !token) return null;
  const hasPassword = user.has_password;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    if (next !== confirm) {
      setError(t("Mật khẩu mới nhập lại không khớp.", "The new passwords do not match."));
      return;
    }
    setBusy(true);
    try {
      await api.changePassword(token, hasPassword ? current : null, next);
      await refresh();
      setCurrent("");
      setNext("");
      setConfirm("");
      setSuccess(
        hasPassword
          ? t("Đã đổi mật khẩu. Các thiết bị khác đã được đăng xuất.", "Password changed. Other devices have been signed out.")
          : t("Đã đặt mật khẩu. Từ giờ bạn đăng nhập được bằng email và mật khẩu.", "Password set. You can now sign in with email and password."),
      );
    } catch (err) {
      setError(errorMessage(err, t("Không đổi được mật khẩu.", "Could not change the password.")));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid gap-4">
      <Card className="[--card-spacing:--spacing(6)]">
        <form onSubmit={submit} noValidate>
          <CardHeader>
            <CardTitle>{hasPassword ? t("Đổi mật khẩu", "Change password") : t("Đặt mật khẩu", "Set a password")}</CardTitle>
            <CardDescription>
              {hasPassword
                ? t("Sau khi đổi, các thiết bị khác sẽ phải đăng nhập lại.", "After changing it, other devices will need to sign in again.")
                : t("Tài khoản này đang đăng nhập bằng Google. Đặt thêm mật khẩu để đăng nhập được bằng email.", "This account signs in with Google. Add a password to also sign in with email.")}
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 pt-5 sm:grid-cols-2">
            {hasPassword && (
              <div className="grid gap-2 sm:col-span-2">
                <Label htmlFor="current-password">{t("Mật khẩu hiện tại", "Current password")}</Label>
                <Input id="current-password" type="password" autoComplete="current-password" className="h-10" value={current} onChange={(e) => setCurrent(e.target.value)} />
              </div>
            )}
            <div className="grid gap-2">
              <Label htmlFor="new-password">{t("Mật khẩu mới", "New password")}</Label>
              <Input id="new-password" type="password" autoComplete="new-password" minLength={8} className="h-10" value={next} onChange={(e) => setNext(e.target.value)} />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="confirm-password">{t("Nhập lại mật khẩu mới", "Confirm new password")}</Label>
              <Input id="confirm-password" type="password" autoComplete="new-password" className="h-10" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
            </div>
            {error && (
              <Alert variant="destructive" role="alert" className="border-danger/30 bg-danger-soft sm:col-span-2">
                <TriangleAlertIcon />
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}
            {success && (
              <p role="status" className="flex items-center gap-2 rounded-lg bg-good-soft px-3 py-2 text-sm sm:col-span-2">
                <CheckCircle2Icon className="size-4 text-good" />
                {success}
              </p>
            )}
          </CardContent>
          <CardFooter className="mt-2 flex-wrap justify-between gap-3 bg-transparent">
            {hasPassword ? (
              <Link href="/forgot-password" className="text-sm text-primary underline-offset-4 hover:underline">
                {t("Quên mật khẩu hiện tại?", "Forgot your current password?")}
              </Link>
            ) : (
              <span />
            )}
            <Button type="submit" disabled={busy || !next || !confirm || (hasPassword && !current)}>
              {busy && <Loader2Icon className="animate-spin" />}
              {hasPassword ? t("Đổi mật khẩu", "Change password") : t("Đặt mật khẩu", "Set a password")}
            </Button>
          </CardFooter>
        </form>
      </Card>

      <Card className="[--card-spacing:--spacing(6)]">
        <CardHeader>
          <CardTitle>{t("Cách đăng nhập", "Sign-in methods")}</CardTitle>
          <CardDescription>
            {user.has_google
              ? t("Bạn đăng nhập được bằng các cách dưới đây.", "You can sign in with the methods below.")
              : t("Để liên kết Google: đăng xuất rồi chọn Tiếp tục với Google bằng tài khoản Google có cùng email.", "To link Google: sign out, then choose Continue with Google using a Google account with the same email.")}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <ul className="divide-y rounded-lg border">
            <li className="flex items-center justify-between px-4 py-3 text-sm">
              <span>{t("Email và mật khẩu", "Email and password")}</span>
              <Badge variant={hasPassword ? "default" : "outline"}>{hasPassword ? t("Đang bật", "On") : t("Chưa đặt", "Not set")}</Badge>
            </li>
            <li className="flex items-center justify-between px-4 py-3 text-sm">
              <span>Google</span>
              <Badge variant={user.has_google ? "default" : "outline"}>{user.has_google ? t("Đã liên kết", "Linked") : t("Chưa liên kết", "Not linked")}</Badge>
            </li>
          </ul>
        </CardContent>
      </Card>

      <Card className="border-danger/30 [--card-spacing:--spacing(6)]">
        <CardHeader>
          <CardTitle>{t("Xoá tài khoản", "Delete account")}</CardTitle>
          <CardDescription>{t("Xoá vĩnh viễn tài khoản cùng hồ sơ da và routine đã lưu.", "Permanently delete your account with its saved skin profile and routine.")}</CardDescription>
        </CardHeader>
        <CardContent>
          <Button variant="destructive" onClick={onDeleteRequested}>
            {t("Xoá tài khoản", "Delete account")}
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
