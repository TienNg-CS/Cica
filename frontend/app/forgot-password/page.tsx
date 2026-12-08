"use client";

import { Loader2Icon, MailCheckIcon, TriangleAlertIcon } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";

import { AuthCard } from "@/components/AuthCard";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, errorMessage } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const res = await api.forgotPassword(email);
      setSent(res.message);
    } catch (err) {
      setError(errorMessage(err, "Không gửi được yêu cầu."));
    } finally {
      setBusy(false);
    }
  };

  if (sent) {
    return (
      <AuthCard title="Kiểm tra email của bạn" description={sent}>
        <div className="flex items-start gap-3 rounded-lg bg-good-soft p-3 text-sm">
          <MailCheckIcon className="mt-0.5 size-4 shrink-0 text-good" />
          <span>Không thấy email? Xem thư mục Spam, hoặc gửi lại sau vài phút. Liên kết có hiệu lực 30 phút.</span>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={() => setSent(null)}>
            Gửi lại
          </Button>
          <Button asChild>
            <Link href="/login">Về trang đăng nhập</Link>
          </Button>
        </div>
      </AuthCard>
    );
  }

  return (
    <AuthCard
      title="Quên mật khẩu"
      description="Nhập email bạn dùng để đăng ký. Chúng tôi sẽ gửi một liên kết để đặt mật khẩu mới."
    >
      <form className="grid gap-5" onSubmit={submit} noValidate>
        <div className="grid gap-2">
          <Label htmlFor="email">Email</Label>
          <Input id="email" type="email" autoComplete="email" required className="h-10" value={email} onChange={(e) => setEmail(e.target.value)} />
        </div>
        {error && (
          <Alert variant="destructive" role="alert" className="border-danger/30 bg-danger-soft">
            <TriangleAlertIcon />
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        <Button type="submit" size="lg" className="h-10" disabled={busy || !email.trim()}>
          {busy && <Loader2Icon className="animate-spin" />}
          Gửi liên kết đặt lại
        </Button>
        <Link href="/login" className="justify-self-center text-sm text-primary underline-offset-4 hover:underline">
          Quay lại đăng nhập
        </Link>
      </form>
    </AuthCard>
  );
}
