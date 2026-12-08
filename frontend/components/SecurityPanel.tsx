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

interface Props {
  onDeleteRequested: () => void;
}

export function SecurityPanel({ onDeleteRequested }: Props) {
  const { user, token, refresh } = useAuth();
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
      setError("Mật khẩu mới nhập lại không khớp.");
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
          ? "Đã đổi mật khẩu. Các thiết bị khác đã được đăng xuất."
          : "Đã đặt mật khẩu. Từ giờ bạn đăng nhập được bằng email và mật khẩu.",
      );
    } catch (err) {
      setError(errorMessage(err, "Không đổi được mật khẩu."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid gap-4">
      <Card className="[--card-spacing:--spacing(6)]">
        <form onSubmit={submit} noValidate>
          <CardHeader>
            <CardTitle>{hasPassword ? "Đổi mật khẩu" : "Đặt mật khẩu"}</CardTitle>
            <CardDescription>
              {hasPassword
                ? "Sau khi đổi, các thiết bị khác sẽ phải đăng nhập lại."
                : "Tài khoản này đang đăng nhập bằng Google. Đặt thêm mật khẩu để đăng nhập được bằng email."}
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 pt-5 sm:grid-cols-2">
            {hasPassword && (
              <div className="grid gap-2 sm:col-span-2">
                <Label htmlFor="current-password">Mật khẩu hiện tại</Label>
                <Input id="current-password" type="password" autoComplete="current-password" className="h-10" value={current} onChange={(e) => setCurrent(e.target.value)} />
              </div>
            )}
            <div className="grid gap-2">
              <Label htmlFor="new-password">Mật khẩu mới</Label>
              <Input id="new-password" type="password" autoComplete="new-password" minLength={8} className="h-10" value={next} onChange={(e) => setNext(e.target.value)} />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="confirm-password">Nhập lại mật khẩu mới</Label>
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
                Quên mật khẩu hiện tại?
              </Link>
            ) : (
              <span />
            )}
            <Button type="submit" disabled={busy || !next || !confirm || (hasPassword && !current)}>
              {busy && <Loader2Icon className="animate-spin" />}
              {hasPassword ? "Đổi mật khẩu" : "Đặt mật khẩu"}
            </Button>
          </CardFooter>
        </form>
      </Card>

      <Card className="[--card-spacing:--spacing(6)]">
        <CardHeader>
          <CardTitle>Cách đăng nhập</CardTitle>
          <CardDescription>
            {user.has_google
              ? "Bạn đăng nhập được bằng các cách dưới đây."
              : "Để liên kết Google: đăng xuất rồi chọn Tiếp tục với Google bằng tài khoản Google có cùng email."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <ul className="divide-y rounded-lg border">
            <li className="flex items-center justify-between px-4 py-3 text-sm">
              <span>Email và mật khẩu</span>
              <Badge variant={hasPassword ? "default" : "outline"}>{hasPassword ? "Đang bật" : "Chưa đặt"}</Badge>
            </li>
            <li className="flex items-center justify-between px-4 py-3 text-sm">
              <span>Google</span>
              <Badge variant={user.has_google ? "default" : "outline"}>{user.has_google ? "Đã liên kết" : "Chưa liên kết"}</Badge>
            </li>
          </ul>
        </CardContent>
      </Card>

      <Card className="border-danger/30 [--card-spacing:--spacing(6)]">
        <CardHeader>
          <CardTitle>Xoá tài khoản</CardTitle>
          <CardDescription>Xoá vĩnh viễn tài khoản cùng hồ sơ da và routine đã lưu.</CardDescription>
        </CardHeader>
        <CardContent>
          <Button variant="destructive" onClick={onDeleteRequested}>
            Xoá tài khoản
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
