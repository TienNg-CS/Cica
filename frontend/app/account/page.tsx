"use client";

// Account page. Email, skin profile (view and edit) and password are real.
// Profile picture is real too. Personal info, preferences and account deletion have no API yet: saving shows a notice.

import { CameraIcon, Loader2Icon, LogOutIcon, MapPinIcon, Trash2Icon } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { toast } from "sonner";

import { PageLoading } from "@/components/AuthGate";
import { SecurityPanel } from "@/components/SecurityPanel";
import { SkinProfilePanel } from "@/components/SkinProfilePanel";
import { UserAvatar } from "@/components/UserAvatar";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n, type Lang } from "@/lib/i18n";
import { AvatarError, prepareAvatar } from "@/lib/avatar";
import { LOCATE_MESSAGES, PROVINCES, locateProvince, type LocateError } from "@/lib/provinces";
import { loadProfile } from "@/lib/storage";
import { normalizeProfile, type Profile } from "@/lib/types";
import { cn } from "@/lib/utils";

const SECTIONS = [
  { id: "info", label: { vi: "Thông tin cá nhân", en: "Personal info" } },
  { id: "skin", label: { vi: "Hồ sơ da", en: "Skin profile" } },
  { id: "security", label: { vi: "Bảo mật", en: "Security" } },
  { id: "prefs", label: { vi: "Tuỳ chọn", en: "Preferences" } },
] as const;

type SectionId = (typeof SECTIONS)[number]["id"];

const PREVIEW_NOTICE = { vi: "Mục này chưa được lưu lên máy chủ (bản xem trước).", en: "This section is not saved to the server yet (preview)." };

function AccountContent() {
  const { user, token, logout, setUser } = useAuth();
  const { t, pick, lang, setLang } = useI18n();
  const fileRef = useRef<HTMLInputElement>(null);
  const [avatarBusy, setAvatarBusy] = useState(false);
  const router = useRouter();
  const params = useSearchParams();
  const initialTab = SECTIONS.some((s) => s.id === params.get("tab")) ? (params.get("tab") as SectionId) : "info";
  const [section, setSection] = useState<SectionId>(initialTab);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [info, setInfo] = useState({ name: "", birthday: "", gender: "", city: "" });
  const [prefs, setPrefs] = useState({ email: true, reminders: false });
  const [locating, setLocating] = useState(false);
  const [locateNote, setLocateNote] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => setSection(initialTab), [initialTab]);

  useEffect(() => {
    setProfile(loadProfile());
    if (!token) return;
    api
      .getState(token)
      .then((s) => s.profile && setProfile(normalizeProfile(s.profile)))
      .catch(() => undefined);
  }, [token]);

  const fillCityFromLocation = async () => {
    setLocating(true);
    setLocateNote(null);
    try {
      const province = await locateProvince();
      setInfo((current) => ({ ...current, city: province }));
      setLocateNote({ ok: true, text: t(
          `Đã điền theo vị trí hiện tại: ${province}. Toạ độ không được gửi lên máy chủ.`,
          `Filled in from your current location: ${province}. Your coordinates are not sent to the server.`,
        ),
      });
    } catch (code) {
      setLocateNote({ ok: false, text: pick(LOCATE_MESSAGES[code as LocateError] ?? LOCATE_MESSAGES.unavailable) });
    } finally {
      setLocating(false);
    }
  };

  const previewSave = (e: FormEvent) => {
    e.preventDefault();
    toast.info(pick(PREVIEW_NOTICE));
  };

  const onPickAvatar = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = ""; // picking the same file again should still work
    if (!file || !token) return;
    setAvatarBusy(true);
    try {
      const image = await prepareAvatar(file);
      setUser(await api.uploadAvatar(token, image));
      toast.success(t("Đã cập nhật ảnh đại diện.", "Profile picture updated."));
    } catch (err) {
      toast.error(err instanceof AvatarError ? err.message : errorMessage(err, t("Không tải được ảnh lên.", "Could not upload the image.")));
    } finally {
      setAvatarBusy(false);
    }
  };

  const removeAvatar = async () => {
    if (!token) return;
    setAvatarBusy(true);
    try {
      setUser(await api.deleteAvatar(token));
      toast.success(t("Đã xoá ảnh đại diện.", "Profile picture removed."));
    } catch (err) {
      toast.error(errorMessage(err, t("Không xoá được ảnh.", "Could not remove the image.")));
    } finally {
      setAvatarBusy(false);
    }
  };

  const signOut = async () => {
    await logout();
    router.replace("/login");
  };

  if (!user) return <PageLoading />;

  return (
    <div className="grid gap-6">
      <div className="flex flex-wrap items-center gap-4">
        <div className="relative">
          <UserAvatar user={user} name={info.name} className="size-16" fallbackClassName="text-2xl font-bold" />
          {avatarBusy && (
            <span className="absolute inset-0 grid place-items-center rounded-full bg-background/70">
              <Loader2Icon className="size-5 animate-spin" />
            </span>
          )}
        </div>
        <div className="min-w-0 flex-1">
          <h1 className="text-2xl font-bold tracking-tight">{info.name || t("Tài khoản của bạn", "Your account")}</h1>
          <p className="truncate text-sm text-muted-foreground">{user.email}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <input ref={fileRef} type="file" accept="image/*" className="sr-only" onChange={onPickAvatar} aria-label={t("Chọn ảnh đại diện", "Choose a profile picture")} />
            <Button size="sm" variant="outline" onClick={() => fileRef.current?.click()} disabled={avatarBusy}>
              <CameraIcon />
              {user.avatar_url ? t("Đổi ảnh đại diện", "Change picture") : t("Thêm ảnh đại diện", "Add a picture")}
            </Button>
            {user.avatar_url && (
              <Button size="sm" variant="ghost" onClick={removeAvatar} disabled={avatarBusy}>
                <Trash2Icon />
                {t("Xoá ảnh", "Remove picture")}
              </Button>
            )}
          </div>
        </div>
        <Button variant="outline" onClick={signOut}>
          <LogOutIcon />
          {t("Đăng xuất", "Sign out")}
        </Button>
      </div>

      <Tabs
        value={section}
        onValueChange={(v) => setSection(v as SectionId)}
        orientation="vertical"
        className="grid gap-6 md:grid-cols-[13rem_1fr]"
      >
        <TabsList
          aria-label={t("Mục tài khoản", "Account sections")}
          className="h-auto w-full flex-row justify-start overflow-x-auto bg-transparent p-0 md:flex-col md:items-stretch"
        >
          {SECTIONS.map((s) => (
            <TabsTrigger
              key={s.id}
              value={s.id}
              className="h-9 flex-none justify-start px-3 data-[state=active]:bg-accent data-[state=active]:text-accent-foreground data-[state=active]:shadow-none md:w-full"
            >
              {pick(s.label)}
            </TabsTrigger>
          ))}
        </TabsList>

        <div className="min-w-0">
          <TabsContent value="info">
            <Card className="[--card-spacing:--spacing(6)]">
              <form onSubmit={previewSave}>
                <CardHeader>
                  <CardTitle>{t("Thông tin cá nhân", "Personal info")}</CardTitle>
                  <CardDescription>{t("Giúp gợi ý sản phẩm và giá theo nơi bạn sống.", "Helps suggest products and prices for where you live.")}</CardDescription>
                </CardHeader>
                <CardContent className="grid gap-5 pt-5 sm:grid-cols-2">
                  <div className="grid gap-2">
                    <Label htmlFor="name">{t("Tên hiển thị", "Display name")}</Label>
                    <Input id="name" className="h-10" value={info.name} placeholder={t("Ví dụ: Ngọc Anh", "e.g. Ngoc Anh")} onChange={(e) => setInfo({ ...info, name: e.target.value })} />
                  </div>
                  <div className="grid gap-2">
                    <Label htmlFor="email">Email</Label>
                    <Input id="email" className="h-10" value={user.email} readOnly disabled />
                  </div>
                  <div className="grid gap-2">
                    <Label htmlFor="birthday">{t("Ngày sinh", "Date of birth")}</Label>
                    <Input id="birthday" type="date" className="h-10" value={info.birthday} onChange={(e) => setInfo({ ...info, birthday: e.target.value })} />
                  </div>
                  <div className="grid gap-2">
                    <Label htmlFor="gender">{t("Giới tính", "Gender")}</Label>
                    <NativeSelect id="gender" className="w-full [&_select]:h-10" value={info.gender} onChange={(e) => setInfo({ ...info, gender: e.target.value })}>
                      <NativeSelectOption value="">{t("Không muốn trả lời", "Prefer not to say")}</NativeSelectOption>
                      <NativeSelectOption value="female">{t("Nữ", "Female")}</NativeSelectOption>
                      <NativeSelectOption value="male">{t("Nam", "Male")}</NativeSelectOption>
                      <NativeSelectOption value="other">{t("Khác", "Other")}</NativeSelectOption>
                    </NativeSelect>
                  </div>
                  <div className="grid gap-2 sm:col-span-2">
                    <Label htmlFor="city">{t("Tỉnh / thành phố", "Province / city")}</Label>
                    <div className="flex flex-col gap-2 sm:flex-row">
                      <Input
                        id="city"
                        className="h-10 flex-1"
                        list="province-list"
                        value={info.city}
                        placeholder={t("Ví dụ: TP. Hồ Chí Minh", "e.g. TP. Hồ Chí Minh")}
                        autoComplete="address-level1"
                        onChange={(e) => {
                          setInfo({ ...info, city: e.target.value });
                          setLocateNote(null);
                        }}
                      />
                      <Button type="button" variant="outline" className="h-10" onClick={fillCityFromLocation} disabled={locating}>
                        {locating ? <Loader2Icon className="animate-spin" /> : <MapPinIcon />}
                        {locating ? t("Đang định vị...", "Locating...") : t("Dùng vị trí hiện tại", "Use my location")}
                      </Button>
                    </div>
                    <datalist id="province-list">
                      {PROVINCES.map((p) => (
                        <option key={p} value={p} />
                      ))}
                    </datalist>
                    {locateNote && (
                      <p
                        role="status"
                        className={cn(
                          "text-sm",
                          locateNote.ok ? "text-muted-foreground" : "rounded-lg bg-warning-soft px-3 py-2 text-foreground",
                        )}
                      >
                        {locateNote.text}
                      </p>
                    )}
                  </div>
                </CardContent>
                <CardFooter className="mt-2 justify-end bg-transparent">
                  <Button type="submit">{t("Lưu thay đổi", "Save changes")}</Button>
                </CardFooter>
              </form>
            </Card>
          </TabsContent>

          <TabsContent value="skin">
            <SkinProfilePanel profile={profile} onSaved={setProfile} />
          </TabsContent>

          <TabsContent value="security">
            <SecurityPanel onDeleteRequested={() => toast.info(t("Chưa xoá được tài khoản (bản xem trước).", "Account deletion is not available yet (preview)."))} />
          </TabsContent>

          <TabsContent value="prefs">
            <Card className="[--card-spacing:--spacing(6)]">
              <form onSubmit={previewSave}>
                <CardHeader>
                  <CardTitle>{t("Tuỳ chọn", "Preferences")}</CardTitle>
                  <CardDescription>{t("Thông báo và ngôn ngữ hiển thị.", "Notifications and display language.")}</CardDescription>
                </CardHeader>
                <CardContent className="grid gap-1 pt-4">
                  <Label htmlFor="pref-email" className="flex cursor-pointer items-center justify-between gap-4 border-b py-3 font-normal">
                    <span className="grid gap-0.5">
                      <span className="font-medium">{t("Nhận email gợi ý", "Suggestion emails")}</span>
                      <span className="text-sm text-muted-foreground">{t("Sản phẩm mới hợp với hồ sơ da của bạn", "New products that suit your skin profile")}</span>
                    </span>
                    <Switch id="pref-email" checked={prefs.email} onCheckedChange={(v) => setPrefs({ ...prefs, email: v })} />
                  </Label>
                  <Label htmlFor="pref-reminders" className="flex cursor-pointer items-center justify-between gap-4 border-b py-3 font-normal">
                    <span className="grid gap-0.5">
                      <span className="font-medium">{t("Nhắc lịch routine", "Routine reminders")}</span>
                      <span className="text-sm text-muted-foreground">{t("Nhắc tối nào dùng hoạt chất nào theo lịch skin cycling", "Reminders of which active to use each night in your skin cycling plan")}</span>
                    </span>
                    <Switch id="pref-reminders" checked={prefs.reminders} onCheckedChange={(v) => setPrefs({ ...prefs, reminders: v })} />
                  </Label>
                  <div className="grid max-w-xs gap-2 pt-4">
                    <Label htmlFor="language">{t("Ngôn ngữ", "Language")}</Label>
                    <NativeSelect id="language" className="w-full [&_select]:h-10" value={lang} onChange={(e) => setLang(e.target.value as Lang)}>
                      <NativeSelectOption value="vi">Tiếng Việt</NativeSelectOption>
                      <NativeSelectOption value="en">English</NativeSelectOption>
                    </NativeSelect>
                  </div>
                </CardContent>
                <CardFooter className="mt-2 justify-end bg-transparent">
                  <Button type="submit">{t("Lưu tuỳ chọn", "Save preferences")}</Button>
                </CardFooter>
              </form>
            </Card>
          </TabsContent>
        </div>
      </Tabs>
    </div>
  );
}

export default function AccountPage() {
  return (
    <Suspense fallback={<PageLoading />}>
      <AccountContent />
    </Suspense>
  );
}
