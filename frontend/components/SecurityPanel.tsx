"use client";

// Account > Security: password (with a strength meter), sign-in methods, signed-in devices,
// security emails and deleting the account.

import {
  CheckCircle2Icon,
  CircleIcon,
  EyeIcon,
  EyeOffIcon,
  KeyRoundIcon,
  Loader2Icon,
  LockIcon,
  LogOutIcon,
  MonitorIcon,
  SmartphoneIcon,
  TabletIcon,
  Trash2Icon,
  TriangleAlertIcon,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState, type ComponentProps, type FormEvent } from "react";
import { toast } from "sonner";

import { GoogleMark } from "@/components/GoogleSignIn";
import { SettingRow, SettingsCard } from "@/components/SettingsCard";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import type { DeviceSession } from "@/lib/types";
import { cn } from "@/lib/utils";

// ---------------------------------------------------------------- helpers

/** 0 (empty) to 4 (strong), from length and variety of characters. */
export function passwordStrength(pw: string): number {
  if (!pw) return 0;
  if (pw.length < 8) return 1;
  let score = 1;
  if (pw.length >= 12) score++;
  const kinds = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((r) => r.test(pw)).length;
  if (kinds >= 2) score++;
  if (kinds >= 3 && pw.length >= 10) score++;
  return Math.min(score, 4);
}

function relativeTime(iso: string, locale: string): string {
  const seconds = (new Date(iso).getTime() - Date.now()) / 1000;
  if (Math.abs(seconds) < 60) return locale.startsWith("en") ? "just now" : "vừa xong";
  const rtf = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });
  const steps: [number, Intl.RelativeTimeFormatUnit][] = [
    [60, "second"],
    [60, "minute"],
    [24, "hour"],
    [30, "day"],
    [12, "month"],
  ];
  let value = seconds;
  for (const [size, unit] of steps) {
    if (Math.abs(value) < size) return rtf.format(Math.round(value), unit);
    value /= size;
  }
  return rtf.format(Math.round(value), "year");
}

function PasswordInput(props: ComponentProps<typeof Input>) {
  const { t } = useI18n();
  const [shown, setShown] = useState(false);
  return (
    <div className="relative">
      <Input {...props} type={shown ? "text" : "password"} className={cn("h-10 pr-10", props.className)} />
      <button
        type="button"
        onClick={() => setShown(!shown)}
        aria-label={shown ? t("Ẩn mật khẩu", "Hide password") : t("Hiện mật khẩu", "Show password")}
        aria-pressed={shown}
        className="absolute top-1/2 right-1 grid size-8 -translate-y-1/2 place-items-center rounded-md text-muted-foreground outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        {shown ? <EyeOffIcon className="size-4" /> : <EyeIcon className="size-4" />}
      </button>
    </div>
  );
}

function StrengthMeter({ password }: { password: string }) {
  const { t } = useI18n();
  const score = passwordStrength(password);
  if (!password) return null;
  const labels = [
    "",
    t("Quá ngắn (cần ít nhất 8 ký tự)", "Too short (at least 8 characters)"),
    t("Yếu: thêm chữ hoa, số hoặc ký hiệu", "Weak: add capitals, numbers or symbols"),
    t("Khá", "Fair"),
    t("Mạnh", "Strong"),
  ];
  const color = ["", "bg-danger", "bg-warning", "bg-ok", "bg-good"][score];
  return (
    <div className="grid gap-1" aria-live="polite" data-testid="password-strength" data-score={score}>
      <div className="grid grid-cols-4 gap-1" aria-hidden="true">
        {[1, 2, 3, 4].map((n) => (
          <span key={n} className={cn("h-1 rounded-full transition-colors", n <= score ? color : "bg-muted")} />
        ))}
      </div>
      <p className={cn("text-xs", score <= 1 ? "text-danger" : score === 2 ? "text-warning" : "text-muted-foreground")}>{labels[score]}</p>
    </div>
  );
}

// ---------------------------------------------------------------- password

/** Live checklist next to the password fields. The first rule is required; the rest make it stronger. */
function Requirements({ password, confirm }: { password: string; confirm: string }) {
  const { t } = useI18n();
  const rules = [
    { ok: password.length >= 8, label: t("Ít nhất 8 ký tự", "At least 8 characters"), required: true },
    { ok: /[a-z]/.test(password) && /[A-Z]/.test(password), label: t("Có chữ hoa và chữ thường", "Upper and lower case letters") },
    { ok: /\d/.test(password), label: t("Có ít nhất một chữ số", "At least one number") },
    { ok: /[^A-Za-z0-9]/.test(password), label: t("Có ký hiệu, ví dụ ! @ # -", "A symbol, e.g. ! @ # -") },
    { ok: password.length > 0 && password === confirm, label: t("Hai ô nhập khớp nhau", "Both fields match"), required: true },
  ];
  return (
    <aside className="rounded-lg border bg-muted/40 p-4" aria-label={t("Yêu cầu mật khẩu", "Password requirements")}>
      <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">{t("Yêu cầu mật khẩu", "Password requirements")}</p>
      <ul className="mt-3 grid gap-2 text-sm" data-testid="password-rules">
        {rules.map((r) => (
          <li key={r.label} data-ok={r.ok || undefined} className={cn("flex items-start gap-2", r.ok ? "text-foreground" : "text-muted-foreground")}>
            {r.ok ? (
              <CheckCircle2Icon className="mt-0.5 size-4 shrink-0 text-good" aria-hidden="true" />
            ) : (
              <CircleIcon className="mt-0.5 size-4 shrink-0 text-muted-foreground/50" aria-hidden="true" />
            )}
            <span>
              {r.label}
              {r.required && <span className="whitespace-nowrap text-muted-foreground"> {t("(bắt buộc)", "(required)")}</span>}
              <span className="sr-only">{r.ok ? t(": đạt", ": met") : t(": chưa đạt", ": not met")}</span>
            </span>
          </li>
        ))}
      </ul>
    </aside>
  );
}

function PasswordCard() {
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
  const mismatch = confirm.length > 0 && next !== confirm;
  const canSubmit = next.length >= 8 && next === confirm && (!hasPassword || current.length > 0);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    if (next !== confirm) return setError(t("Mật khẩu mới nhập lại không khớp.", "The new passwords do not match."));
    if (next.length < 8) return setError(t("Mật khẩu mới cần ít nhất 8 ký tự.", "The new password needs at least 8 characters."));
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
    <form onSubmit={submit} noValidate data-testid="password-card">
      <SettingsCard
        title={
          <span className="flex items-start gap-3">
            <span className="mt-0.5 grid size-9 shrink-0 place-items-center rounded-lg bg-accent text-accent-foreground">
              <KeyRoundIcon className="size-4" aria-hidden="true" />
            </span>
            <span className="grid gap-0.5">
              {hasPassword ? t("Đổi mật khẩu", "Change password") : t("Đặt mật khẩu", "Set a password")}
              <span className="text-sm font-normal text-muted-foreground">
                {hasPassword
                  ? t("Sau khi đổi, các thiết bị khác sẽ phải đăng nhập lại.", "Other devices will need to sign in again afterwards.")
                  : t("Thêm mật khẩu để đăng nhập được cả khi không dùng Google.", "Add a password so you can also sign in without Google.")}
              </span>
            </span>
          </span>
        }
        action={
          <Badge variant="outline" className={cn("hidden h-6 gap-1.5 sm:inline-flex", hasPassword ? "border-good/40 text-good" : "border-warning/40 text-warning")}>
            <span className={cn("size-1.5 rounded-full", hasPassword ? "bg-good" : "bg-warning")} aria-hidden="true" />
            {hasPassword ? t("Đã có mật khẩu", "Password set") : t("Chưa có mật khẩu", "No password yet")}
          </Badge>
        }
        footer={
          <>
            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <LockIcon className="size-3.5 shrink-0" aria-hidden="true" />
              {t("Mật khẩu được mã hoá một chiều, SkinRoutine không đọc được.", "Passwords are hashed; SkinRoutine can never read yours.")}
            </p>
            <Button type="submit" disabled={busy || !canSubmit} className="w-full sm:w-auto sm:min-w-36">
              {busy && <Loader2Icon className="animate-spin" />}
              {hasPassword ? t("Cập nhật mật khẩu", "Update password") : t("Đặt mật khẩu", "Set password")}
            </Button>
          </>
        }
      >
        {!hasPassword && user.has_google && (
          <div className="flex items-center gap-3 border-b bg-muted/30 px-6 py-3 text-sm">
            <span className="grid size-8 shrink-0 place-items-center rounded-full border bg-card">
              <GoogleMark />
            </span>
            <p className="min-w-0">
              {t("Bạn đang đăng nhập bằng Google", "You sign in with Google")}
              <span className="block truncate text-xs text-muted-foreground">{user.email}</span>
            </p>
          </div>
        )}
        <div className="grid gap-6 px-6 py-5 lg:grid-cols-[minmax(0,1fr)_17rem]">
          <div className="grid max-w-md content-start gap-5">
            {hasPassword && (
              <div className="grid gap-2">
                <div className="flex items-baseline justify-between gap-3">
                  <Label htmlFor="current-password">{t("Mật khẩu hiện tại", "Current password")}</Label>
                  <Link href="/forgot-password" className="text-xs text-primary underline-offset-4 hover:underline">
                    {t("Quên mật khẩu?", "Forgot it?")}
                  </Link>
                </div>
                <PasswordInput id="current-password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />
              </div>
            )}
            <div className="grid gap-2">
              <Label htmlFor="new-password">{t("Mật khẩu mới", "New password")}</Label>
              <PasswordInput id="new-password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} aria-describedby="password-rules-hint" />
              <StrengthMeter password={next} />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="confirm-password">{t("Nhập lại mật khẩu mới", "Confirm new password")}</Label>
              <PasswordInput
                id="confirm-password"
                autoComplete="new-password"
                value={confirm}
                aria-invalid={mismatch || undefined}
                onChange={(e) => setConfirm(e.target.value)}
              />
              {mismatch && <p className="text-xs text-danger">{t("Chưa khớp với mật khẩu mới.", "Does not match the new password.")}</p>}
            </div>
            <p id="password-rules-hint" className="sr-only">
              {t("Ít nhất 8 ký tự; nên có chữ hoa, chữ thường, số và ký hiệu.", "At least 8 characters; upper and lower case, numbers and symbols make it stronger.")}
            </p>
          </div>
          <Requirements password={next} confirm={confirm} />
          {error && (
            <Alert variant="destructive" role="alert" className="border-danger/30 bg-danger-soft lg:col-span-2">
              <TriangleAlertIcon />
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}
          {success && (
            <p role="status" className="flex items-center gap-2 rounded-lg bg-good-soft px-3 py-2 text-sm lg:col-span-2">
              <CheckCircle2Icon className="size-4 text-good" />
              {success}
            </p>
          )}
        </div>
      </SettingsCard>
    </form>
  );
}

// ---------------------------------------------------------------- sign-in methods and alerts

function MethodsCard() {
  const { user } = useAuth();
  const { t } = useI18n();
  const { prefs, setPrefs } = usePrefs();
  if (!user) return null;
  return (
    <SettingsCard
      title={t("Đăng nhập và thông báo", "Sign-in and alerts")}
      description={t("Cách bạn đăng nhập và email báo khi có thay đổi quan trọng.", "How you sign in, and emails about important changes.")}
    >
      <SettingRow title={t("Email và mật khẩu", "Email and password")} hint={user.email}>
        <Badge variant={user.has_password ? "default" : "outline"}>{user.has_password ? t("Đang bật", "On") : t("Chưa đặt", "Not set")}</Badge>
      </SettingRow>
      <SettingRow
        title="Google"
        hint={
          user.has_google
            ? undefined
            : t("Để liên kết: đăng xuất rồi chọn Tiếp tục với Google bằng tài khoản có cùng email.", "To link: sign out, then choose Continue with Google using an account with the same email.")
        }
      >
        <Badge variant={user.has_google ? "default" : "outline"}>{user.has_google ? t("Đã liên kết", "Linked") : t("Chưa liên kết", "Not linked")}</Badge>
      </SettingRow>
      <SettingRow
        htmlFor="security-emails"
        title={t("Email khi mật khẩu thay đổi", "Email me when my password changes")}
        hint={t("Giúp bạn phát hiện sớm nếu ai đó đổi mật khẩu mà không phải bạn.", "Helps you notice quickly if someone else changes it.")}
      >
        <Switch id="security-emails" checked={prefs.security_emails} onCheckedChange={(v) => setPrefs({ security_emails: v })} />
      </SettingRow>
    </SettingsCard>
  );
}

// ---------------------------------------------------------------- devices

const DEVICE_ICON = { desktop: MonitorIcon, mobile: SmartphoneIcon, tablet: TabletIcon } as const;

function DevicesCard() {
  const { token } = useAuth();
  const { t, locale } = useI18n();
  const [devices, setDevices] = useState<DeviceSession[] | null>(null);
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(() => {
    if (!token) return;
    api
      .sessions(token)
      .then((d) => {
        setDevices(d);
        setError(false);
      })
      .catch(() => setError(true));
  }, [token]);
  useEffect(load, [load]);

  if (!token) return null;
  const others = devices?.filter((d) => !d.current) ?? [];

  const revoke = async (id: string) => {
    setBusy(id);
    try {
      await api.revokeSession(token, id);
      toast.success(t("Đã đăng xuất thiết bị đó.", "That device has been signed out."));
      load();
    } catch (err) {
      toast.error(errorMessage(err, t("Không đăng xuất được thiết bị.", "Could not sign out that device.")));
    } finally {
      setBusy(null);
    }
  };

  const revokeOthers = async () => {
    setBusy("others");
    try {
      const { revoked } = await api.revokeOtherSessions(token);
      toast.success(t(`Đã đăng xuất ${revoked} thiết bị khác.`, `Signed out ${revoked} other ${revoked === 1 ? "device" : "devices"}.`));
      load();
    } catch (err) {
      toast.error(errorMessage(err, t("Không đăng xuất được.", "Could not sign them out.")));
    } finally {
      setBusy(null);
    }
  };

  return (
    <SettingsCard
      testId="devices-card"
      title={t("Thiết bị đang đăng nhập", "Signed-in devices")}
      description={t("Thấy thiết bị lạ? Đăng xuất nó rồi đổi mật khẩu.", "See a device you don't recognise? Sign it out and change your password.")}
      action={
        <Button size="sm" variant="outline" onClick={revokeOthers} disabled={others.length === 0 || busy !== null}>
          {busy === "others" ? <Loader2Icon className="animate-spin" /> : <LogOutIcon />}
          {t("Đăng xuất máy khác", "Sign out others")}
        </Button>
      }
    >
      {error && <p className="px-6 py-4 text-sm text-danger">{t("Không tải được danh sách thiết bị.", "Could not load your devices.")}</p>}
      {!devices && !error && (
        <div className="grid gap-3 px-6 py-4">
          <Skeleton className="h-10" />
          <Skeleton className="h-10" />
        </div>
      )}
      {devices && (
        <ul className="divide-y" data-testid="device-list">
          {devices.map((d) => {
            const Icon = DEVICE_ICON[d.device];
            const when = d.last_used_at ?? d.created_at;
            return (
              <li key={d.id} data-testid="device" data-current={d.current || undefined} className="flex items-center gap-3 px-6 py-3.5">
                <span className={cn("grid size-9 shrink-0 place-items-center rounded-lg", d.current ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground")}>
                  <Icon className="size-4" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="flex flex-wrap items-center gap-x-2 text-sm font-medium">
                    {t(`${d.browser} trên ${d.os}`, `${d.browser} on ${d.os}`)}
                    {d.current && <Badge className="h-5 text-[0.7rem]">{t("Thiết bị này", "This device")}</Badge>}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {d.current ? t("Đang hoạt động", "Active now") : `${t("Hoạt động", "Active")} ${relativeTime(when, locale)}`}
                    {" · "}
                    {t("đăng nhập", "signed in")} {relativeTime(d.created_at, locale)}
                  </p>
                </div>
                {!d.current && (
                  <Button size="sm" variant="ghost" onClick={() => revoke(d.id)} disabled={busy !== null} aria-label={t(`Đăng xuất ${d.browser} trên ${d.os}`, `Sign out ${d.browser} on ${d.os}`)}>
                    {busy === d.id ? <Loader2Icon className="animate-spin" /> : <LogOutIcon />}
                    <span className="hidden sm:inline">{t("Đăng xuất", "Sign out")}</span>
                  </Button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </SettingsCard>
  );
}

// ---------------------------------------------------------------- delete account

function DeleteAccountCard() {
  const { user, token, logout } = useAuth();
  const { t } = useI18n();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [understood, setUnderstood] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!user || !token) return null;

  const reset = (o: boolean) => {
    setOpen(o);
    if (!o) {
      setEmail("");
      setPassword("");
      setUnderstood(false);
      setError(null);
    }
  };
  const ready = email.trim().toLowerCase() === user.email.toLowerCase() && understood && (!user.has_password || password.length > 0);

  const confirmDelete = async (e: FormEvent) => {
    e.preventDefault();
    if (!ready) return;
    setBusy(true);
    setError(null);
    try {
      await api.deleteAccount(token, email.trim(), user.has_password ? password : null);
      reset(false);
      await logout();
      toast.success(t("Đã xoá tài khoản. Hẹn gặp lại bạn!", "Your account has been deleted. Take care!"));
      router.replace("/login");
    } catch (err) {
      setError(errorMessage(err, t("Không xoá được tài khoản.", "Could not delete the account.")));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
    <SettingsCard
      danger
      title={t("Xoá tài khoản", "Delete account")}
      description={t(
        "Xoá vĩnh viễn tài khoản cùng hồ sơ da, routine, ảnh đại diện và sản phẩm bạn tự thêm. Không khôi phục được.",
        "Permanently delete your account with its skin profile, routine, picture and the products you added. This cannot be undone.",
      )}
      action={
        <Button variant="destructive" onClick={() => setOpen(true)}>
          <Trash2Icon />
          {t("Xoá tài khoản", "Delete account")}
        </Button>
      }
    />
      <Dialog open={open} onOpenChange={reset}>
        <DialogContent className="sm:max-w-md">
          <form onSubmit={confirmDelete} className="grid gap-4">
            <DialogHeader>
              <DialogTitle className="text-danger">{t("Xoá tài khoản vĩnh viễn?", "Delete your account for good?")}</DialogTitle>
              <DialogDescription>{t("Những thứ sau sẽ bị xoá và không lấy lại được:", "These will be deleted and cannot be recovered:")}</DialogDescription>
            </DialogHeader>
            <ul className="grid list-disc gap-1 pl-5 text-sm text-muted-foreground">
              <li>{t("Hồ sơ da, dị ứng và routine sáng/tối", "Skin profile, allergies and morning/evening routine")}</li>
              <li>{t("Sản phẩm bạn tự thêm và ảnh đại diện", "Products you added and your profile picture")}</li>
              <li>{t("Mọi thiết bị đang đăng nhập", "Every signed-in device")}</li>
            </ul>
            <div className="grid gap-2">
              <Label htmlFor="delete-email">
                {t("Nhập email của bạn để xác nhận", "Type your email to confirm")}: <span className="font-semibold">{user.email}</span>
              </Label>
              <Input id="delete-email" className="h-10" autoComplete="off" value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            {user.has_password && (
              <div className="grid gap-2">
                <Label htmlFor="delete-password">{t("Mật khẩu", "Password")}</Label>
                <PasswordInput id="delete-password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
              </div>
            )}
            <Label htmlFor="delete-understood" className="flex cursor-pointer items-start gap-2.5 font-normal">
              <Checkbox id="delete-understood" checked={understood} onCheckedChange={(v) => setUnderstood(v === true)} className="mt-0.5" />
              {t("Tôi hiểu dữ liệu sẽ bị xoá vĩnh viễn.", "I understand my data will be deleted for good.")}
            </Label>
            {error && (
              <p role="alert" className="rounded-lg bg-danger-soft px-3 py-2 text-sm">
                {error}
              </p>
            )}
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => reset(false)}>
                {t("Huỷ", "Cancel")}
              </Button>
              <Button type="submit" variant="destructive" disabled={!ready || busy}>
                {busy ? <Loader2Icon className="animate-spin" /> : <Trash2Icon />}
                {t("Xoá vĩnh viễn", "Delete for good")}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}

export function SecurityPanel() {
  return (
    <div className="grid gap-4">
      <PasswordCard />
      <DevicesCard />
      <MethodsCard />
      <DeleteAccountCard />
    </div>
  );
}
