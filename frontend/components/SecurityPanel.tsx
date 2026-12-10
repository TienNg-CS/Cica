"use client";

// Account > Security: password (with a strength meter), sign-in methods, signed-in devices,
// security emails and deleting the account.

import {
  CheckCircle2Icon,
  CircleIcon,
  EyeIcon,
  EyeOffIcon,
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

// ---------------------------------------------------------------- password

/** Compact live checklist under the fields: each rule turns green once met. */
function RuleChips({ password, confirm }: { password: string; confirm: string }) {
  const { t } = useI18n();
  const rules = [
    { ok: password.length >= 8, label: t("8+ ký tự", "8+ characters") },
    { ok: /[a-z]/.test(password) && /[A-Z]/.test(password), label: t("Chữ hoa và thường", "Upper & lower case") },
    { ok: /\d/.test(password), label: t("Một chữ số", "A number") },
    { ok: password.length > 0 && password === confirm, label: t("Khớp nhau", "Match") },
  ];
  return (
    <ul className="flex flex-wrap gap-x-3 gap-y-1.5 text-xs" data-testid="password-rules" aria-label={t("Yêu cầu mật khẩu", "Password requirements")}>
      {rules.map((r) => (
        <li key={r.label} data-ok={r.ok || undefined} className={cn("inline-flex items-center gap-1 transition-colors", r.ok ? "text-good" : "text-muted-foreground")}>
          {r.ok ? <CheckCircle2Icon className="size-3.5" aria-hidden="true" /> : <CircleIcon className="size-3.5 opacity-50" aria-hidden="true" />}
          {r.label}
          <span className="sr-only">{r.ok ? t(": đạt", ": met") : t(": chưa đạt", ": not met")}</span>
        </li>
      ))}
    </ul>
  );
}

function PasswordDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const { user, refresh } = useAuth();
  const { t } = useI18n();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (!user) return null;
  const hasPassword = user.has_password;
  const strongEnough = next.length >= 8 && /[a-z]/.test(next) && /[A-Z]/.test(next) && /\d/.test(next);
  const canSubmit = strongEnough && next === confirm && (!hasPassword || current.length > 0);

  const close = (o: boolean) => {
    onOpenChange(o);
    if (!o) {
      setCurrent("");
      setNext("");
      setConfirm("");
      setError(null);
    }
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!canSubmit) return;
    setError(null);
    setBusy(true);
    try {
      await api.changePassword(hasPassword ? current : null, next);
      await refresh();
      close(false);
      toast.success(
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

  const title = hasPassword ? t("Thay đổi mật khẩu", "Change password") : t("Đặt mật khẩu", "Set a password");
  return (
    <Dialog open={open} onOpenChange={close}>
      <DialogContent className="gap-0 overflow-hidden p-0 sm:max-w-md" data-testid="password-dialog">
        <form onSubmit={submit} noValidate>
          <DialogHeader className="px-6 pt-6 pb-5">
            <DialogTitle className="text-xl">{title}</DialogTitle>
            <DialogDescription>
              {t(
                "Sử dụng ít nhất 8 ký tự và bao gồm ít nhất một chữ hoa, một chữ thường và một số.",
                "Use at least 8 characters, including an uppercase letter, a lowercase letter and a number.",
              )}
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-3 px-6 pb-6">
            {hasPassword && (
              <PasswordInput
                aria-label={t("Mật khẩu hiện tại", "Current password")}
                placeholder={t("Nhập mật khẩu hiện tại", "Current password")}
                autoComplete="current-password"
                value={current}
                onChange={(e) => setCurrent(e.target.value)}
                autoFocus
              />
            )}
            <PasswordInput
              aria-label={t("Mật khẩu mới", "New password")}
              placeholder={t("Nhập mật khẩu mới", "New password")}
              autoComplete="new-password"
              value={next}
              onChange={(e) => setNext(e.target.value)}
              autoFocus={!hasPassword}
            />
            <PasswordInput
              aria-label={t("Xác nhận mật khẩu mới", "Confirm new password")}
              placeholder={t("Xác nhận mật khẩu mới", "Confirm new password")}
              autoComplete="new-password"
              value={confirm}
              aria-invalid={(confirm.length > 0 && confirm !== next) || undefined}
              onChange={(e) => setConfirm(e.target.value)}
            />
            {(next || confirm) && <RuleChips password={next} confirm={confirm} />}
            {error && (
              <p role="alert" className="flex items-start gap-2 rounded-lg bg-danger-soft px-3 py-2 text-sm">
                <TriangleAlertIcon className="mt-0.5 size-4 shrink-0 text-danger" />
                {error}
              </p>
            )}
            {hasPassword && (
              <Link href="/forgot-password" className="justify-self-start text-xs text-primary underline-offset-4 hover:underline">
                {t("Quên mật khẩu hiện tại?", "Forgot your current password?")}
              </Link>
            )}
          </div>
          <DialogFooter className="m-0 flex-row justify-end gap-2 border-t bg-muted/40 px-6 py-4">
            <Button type="button" variant="secondary" onClick={() => close(false)}>
              {t("Huỷ", "Cancel")}
            </Button>
            <Button type="submit" disabled={busy || !canSubmit}>
              {busy && <Loader2Icon className="animate-spin" />}
              {title}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

// ---------------------------------------------------------------- sign-in methods and alerts

function SignInCard() {
  const { user } = useAuth();
  const { t } = useI18n();
  const { prefs, setPrefs } = usePrefs();
  const [editing, setEditing] = useState(false);
  if (!user) return null;
  return (
    <SettingsCard
      title={t("Đăng nhập", "Sign-in")}
      description={t("Mật khẩu, tài khoản liên kết và email báo khi có thay đổi quan trọng.", "Password, linked accounts and emails about important changes.")}
    >
      <SettingRow
        title={t("Mật khẩu", "Password")}
        hint={
          user.has_password
            ? t("Bạn có thể đặt hoặc thay đổi mật khẩu của mình tại đây.", "You can set or change your password here.")
            : t("Chưa có mật khẩu. Đặt mật khẩu để đăng nhập được cả khi không dùng Google.", "No password yet. Set one to sign in without Google too.")
        }
      >
        <Button variant="outline" onClick={() => setEditing(true)} data-testid="open-password-dialog">
          <LockIcon />
          {user.has_password ? t("Thay đổi mật khẩu", "Change password") : t("Đặt mật khẩu", "Set password")}
        </Button>
      </SettingRow>
      <SettingRow
        title={
          <span className="flex items-center gap-2">
            <GoogleMark />
            Google
          </span>
        }
        hint={
          user.has_google
            ? user.email
            : t("Để liên kết: đăng xuất rồi chọn Tiếp tục với Google bằng tài khoản có cùng email.", "To link: sign out, then choose Continue with Google using an account with the same email.")
        }
      >
        <Badge variant="outline" className={cn("h-6 gap-1.5", user.has_google ? "border-good/40 text-good" : "text-muted-foreground")}>
          <span className={cn("size-1.5 rounded-full", user.has_google ? "bg-good" : "bg-muted-foreground/50")} aria-hidden="true" />
          {user.has_google ? t("Đã liên kết", "Linked") : t("Chưa liên kết", "Not linked")}
        </Badge>
      </SettingRow>
      <SettingRow
        htmlFor="security-emails"
        title={t("Email khi mật khẩu thay đổi", "Email me when my password changes")}
        hint={t("Giúp bạn phát hiện sớm nếu ai đó đổi mật khẩu mà không phải bạn.", "Helps you notice quickly if someone else changes it.")}
      >
        <Switch id="security-emails" checked={prefs.security_emails} onCheckedChange={(v) => setPrefs({ security_emails: v })} />
      </SettingRow>
      <PasswordDialog open={editing} onOpenChange={setEditing} />
    </SettingsCard>
  );
}

// ---------------------------------------------------------------- devices

const DEVICE_ICON = { desktop: MonitorIcon, mobile: SmartphoneIcon, tablet: TabletIcon } as const;

function DevicesCard() {
  const { status } = useAuth();
  const signedIn = status === "signed-in";
  const { t, locale } = useI18n();
  const [devices, setDevices] = useState<DeviceSession[] | null>(null);
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(() => {
    if (!signedIn) return;
    api
      .sessions()
      .then((d) => {
        setDevices(d);
        setError(false);
      })
      .catch(() => setError(true));
  }, [signedIn]);
  useEffect(load, [load]);

  if (!signedIn) return null;
  const others = devices?.filter((d) => !d.current) ?? [];

  const revoke = async (id: string) => {
    setBusy(id);
    try {
      await api.revokeSession(id);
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
      const { revoked } = await api.revokeOtherSessions();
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
                    {d.current && <Badge className="h-5 text-xs">{t("Thiết bị này", "This device")}</Badge>}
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
  const { user, logout } = useAuth();
  const { t } = useI18n();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [understood, setUnderstood] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!user) return null;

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
      await api.deleteAccount(email.trim(), user.has_password ? password : null);
      reset(false);
      await logout();
      toast.success(t("Đã xoá tài khoản. Hẹn gặp lại bạn!", "Your account has been deleted. Take care!"));
      router.replace("/login");
      router.refresh();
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
      <SignInCard />
      <DevicesCard />
      <DeleteAccountCard />
    </div>
  );
}
