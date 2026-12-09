"use client";

// Account page. Email, skin profile (view and edit) and password are real.
// Profile picture and the person's own products are real too. Personal info, preferences and account deletion have no API yet: saving shows a notice.

import {
  CameraIcon,
  Loader2Icon,
  LockIcon,
  LogOutIcon,
  MailIcon,
  MapPinIcon,
  PackagePlusIcon,
  Settings2Icon,
  ShieldCheckIcon,
  SparklesIcon,
  Trash2Icon,
  UserRoundIcon,
} from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState, type ChangeEvent, type FormEvent, type ReactNode } from "react";
import { toast } from "sonner";

import { useAvoidLabels } from "@/components/AllergyFields";
import { PageLoading } from "@/components/AuthGate";
import { FadeIn } from "@/components/motion";
import { MyProductsPanel } from "@/components/MyProductsPanel";
import { SecurityPanel } from "@/components/SecurityPanel";
import { SkinProfilePanel } from "@/components/SkinProfilePanel";
import { UserAvatar } from "@/components/UserAvatar";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useMeta } from "@/lib/meta";
import { useI18n, type Lang } from "@/lib/i18n";
import { AvatarError, prepareAvatar } from "@/lib/avatar";
import { LOCATE_MESSAGES, PROVINCES, locateProvince, type LocateError } from "@/lib/provinces";
import { loadProfile } from "@/lib/storage";
import { normalizeProfile, type Profile } from "@/lib/types";
import { cn } from "@/lib/utils";

const SECTIONS = [
  {
    id: "info",
    icon: UserRoundIcon,
    label: { vi: "Thông tin cá nhân", en: "Personal info" },
    hint: { vi: "Tên, ngày sinh, nơi sống", en: "Name, birthday, location" },
  },
  {
    id: "skin",
    icon: SparklesIcon,
    label: { vi: "Hồ sơ da", en: "Skin profile" },
    hint: { vi: "Loại da, mối lo, dị ứng", en: "Skin type, concerns, allergies" },
  },
  {
    id: "products",
    icon: PackagePlusIcon,
    label: { vi: "Sản phẩm của tôi", en: "My products" },
    hint: { vi: "Sản phẩm bạn tự thêm", en: "Products you added" },
  },
  {
    id: "security",
    icon: ShieldCheckIcon,
    label: { vi: "Bảo mật", en: "Security" },
    hint: { vi: "Mật khẩu, cách đăng nhập", en: "Password, sign-in methods" },
  },
  {
    id: "prefs",
    icon: Settings2Icon,
    label: { vi: "Tuỳ chọn", en: "Preferences" },
    hint: { vi: "Thông báo, ngôn ngữ", en: "Notifications, language" },
  },
] as const;

/** One group of fields: a short title and hint on the left, the fields on the right. */
function FormRow({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <fieldset className="grid gap-4 border-b px-6 py-5 last:border-b-0 lg:grid-cols-[11rem_minmax(0,1fr)] lg:gap-8">
      <legend className="contents">
        <span className="block">
          <span className="block text-sm font-semibold">{title}</span>
          {hint && <span className="mt-0.5 block text-xs text-muted-foreground">{hint}</span>}
        </span>
      </legend>
      <div className="min-w-0">{children}</div>
    </fieldset>
  );
}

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
  const { label } = useMeta();
  const avoid = useAvoidLabels(profile);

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

  const methods = [user.has_password && "Email", user.has_google && "Google"].filter(Boolean).join(" + ");
  const facts = [
    { label: t("Loại da", "Skin type"), value: profile ? label("skin_types", profile.skin_type) : t("Chưa có hồ sơ", "No profile yet") },
    { label: t("Mối lo", "Concerns"), value: profile ? String(profile.concerns.length) : "0" },
    { label: t("Cần tránh", "To avoid"), value: String(avoid.length) },
    { label: t("Đăng nhập bằng", "Signs in with"), value: methods || "Email" },
  ];

  return (
    <div className="grid gap-6">
      <section className="overflow-hidden rounded-2xl border bg-card" aria-labelledby="account-name">
        <div className="h-20 bg-linear-to-r from-accent via-accent/50 to-transparent sm:h-24" aria-hidden="true" />
        <div className="flex flex-wrap items-end gap-x-5 gap-y-3 px-5 pb-5 sm:px-6">
          <div className="relative -mt-10 sm:-mt-12">
            <UserAvatar user={user} name={info.name} className="size-20 ring-4 ring-card sm:size-24" fallbackClassName="text-3xl font-bold" />
            {avatarBusy && (
              <span className="absolute inset-0 grid place-items-center rounded-full bg-background/70">
                <Loader2Icon className="size-5 animate-spin" />
              </span>
            )}
            <input ref={fileRef} type="file" accept="image/*" className="sr-only" onChange={onPickAvatar} aria-label={t("Chọn ảnh đại diện", "Choose a profile picture")} />
            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              disabled={avatarBusy}
              title={user.avatar_url ? t("Đổi ảnh đại diện", "Change picture") : t("Thêm ảnh đại diện", "Add a picture")}
              aria-label={user.avatar_url ? t("Đổi ảnh đại diện", "Change picture") : t("Thêm ảnh đại diện", "Add a picture")}
              className="absolute right-0 bottom-0 grid size-8 place-items-center rounded-full border-2 border-card bg-primary text-primary-foreground shadow-sm transition-transform outline-none hover:scale-105 focus-visible:ring-3 focus-visible:ring-ring/50 disabled:opacity-60"
            >
              <CameraIcon className="size-4" />
            </button>
          </div>
          <div className="min-w-0 flex-1 basis-56">
            <h1 id="account-name" className="truncate text-2xl font-bold tracking-tight">
              {info.name || t("Tài khoản của bạn", "Your account")}
            </h1>
            <p className="mt-0.5 flex min-w-0 items-center gap-1.5 text-sm text-muted-foreground">
              <MailIcon className="size-3.5 shrink-0" aria-hidden="true" />
              <span className="truncate">{user.email}</span>
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {user.avatar_url && (
              <Button size="sm" variant="ghost" onClick={removeAvatar} disabled={avatarBusy}>
                <Trash2Icon />
                {t("Xoá ảnh", "Remove picture")}
              </Button>
            )}
            <Button size="sm" variant="outline" onClick={signOut}>
              <LogOutIcon />
              {t("Đăng xuất", "Sign out")}
            </Button>
          </div>
        </div>
        <dl className="grid grid-cols-2 gap-px border-t bg-border sm:grid-cols-4" data-testid="account-facts">
          {facts.map((f) => (
            <div key={f.label} className="bg-card px-5 py-3 sm:px-6">
              <dt className="text-xs text-muted-foreground">{f.label}</dt>
              <dd className="num mt-0.5 truncate text-sm font-semibold">{f.value}</dd>
            </div>
          ))}
        </dl>
      </section>

      <Tabs
        value={section}
        onValueChange={(v) => setSection(v as SectionId)}
        orientation="vertical"
        className="grid gap-6 md:grid-cols-[15rem_minmax(0,1fr)]"
      >
        <TabsList
          aria-label={t("Mục tài khoản", "Account sections")}
          className="-mx-4 h-auto w-auto justify-start gap-1 overflow-x-auto bg-transparent p-0 px-4 [scrollbar-width:none] max-md:flex-row! md:sticky md:top-20 md:mx-0 md:w-full md:flex-col md:items-stretch md:self-start md:overflow-visible md:px-0 [&::-webkit-scrollbar]:hidden"
        >
          {SECTIONS.map((s) => (
            <TabsTrigger
              key={s.id}
              value={s.id}
              className="group h-auto flex-none justify-start gap-2 rounded-full border px-3 py-1.5 text-left data-[state=active]:border-transparent data-[state=active]:bg-accent data-[state=active]:text-accent-foreground data-[state=active]:shadow-none max-md:w-auto! md:w-full md:gap-3 md:rounded-lg md:border-transparent md:py-2 md:whitespace-normal"
            >
              <span className="grid size-6 shrink-0 place-items-center rounded-full bg-muted md:size-8 md:rounded-md text-muted-foreground group-data-[state=active]:bg-primary group-data-[state=active]:text-primary-foreground">
                <s.icon className="size-4" />
              </span>
              <span className="grid">
                <span>{pick(s.label)}</span>
                <span className="hidden text-xs font-normal text-muted-foreground md:block">{pick(s.hint)}</span>
              </span>
            </TabsTrigger>
          ))}
        </TabsList>

        {/* Re-keyed per section so each panel eases in when it opens. */}
        <FadeIn key={section} className="min-w-0">
          <TabsContent value="info">
            <Card className="gap-0 py-0">
              <form onSubmit={previewSave}>
                <CardHeader className="border-b py-5 [--card-spacing:--spacing(6)]">
                  <CardTitle className="text-lg">{t("Thông tin cá nhân", "Personal info")}</CardTitle>
                  <CardDescription>{t("Giúp gợi ý sản phẩm và giá theo nơi bạn sống.", "Helps suggest products and prices for where you live.")}</CardDescription>
                </CardHeader>

                <FormRow title={t("Hồ sơ", "Profile")} hint={t("Tên hiển thị trên trang của bạn.", "The name shown on your pages.")}>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="grid content-start gap-2">
                      <Label htmlFor="name">{t("Tên hiển thị", "Display name")}</Label>
                      <Input id="name" className="h-10" value={info.name} placeholder={t("Ví dụ: Ngọc Anh", "e.g. Ngoc Anh")} onChange={(e) => setInfo({ ...info, name: e.target.value })} />
                    </div>
                    <div className="grid content-start gap-2">
                      <Label htmlFor="email">Email</Label>
                      <div className="relative">
                        <Input id="email" className="h-10 pr-9" value={user.email} readOnly disabled aria-describedby="email-hint" />
                        <LockIcon className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
                      </div>
                      <p id="email-hint" className="text-xs text-muted-foreground">
                        {t("Dùng để đăng nhập, không đổi được.", "Used to sign in; it cannot be changed.")}
                      </p>
                    </div>
                  </div>
                </FormRow>

                <FormRow title={t("Thông tin thêm", "About you")} hint={t("Không bắt buộc.", "Optional.")}>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="grid content-start gap-2">
                      <Label htmlFor="birthday">{t("Ngày sinh", "Date of birth")}</Label>
                      <Input id="birthday" type="date" className="h-10" value={info.birthday} onChange={(e) => setInfo({ ...info, birthday: e.target.value })} />
                    </div>
                    <div className="grid content-start gap-2">
                      <Label htmlFor="gender">{t("Giới tính", "Gender")}</Label>
                      <NativeSelect id="gender" className="w-full [&_select]:h-10" value={info.gender} onChange={(e) => setInfo({ ...info, gender: e.target.value })}>
                        <NativeSelectOption value="">{t("Không muốn trả lời", "Prefer not to say")}</NativeSelectOption>
                        <NativeSelectOption value="female">{t("Nữ", "Female")}</NativeSelectOption>
                        <NativeSelectOption value="male">{t("Nam", "Male")}</NativeSelectOption>
                        <NativeSelectOption value="other">{t("Khác", "Other")}</NativeSelectOption>
                      </NativeSelect>
                    </div>
                  </div>
                </FormRow>

                <FormRow title={t("Nơi sống", "Where you live")} hint={t("Để gợi ý sản phẩm có bán gần bạn.", "To suggest products sold near you.")}>
                  <div className="grid content-start gap-2">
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
                </FormRow>

                <div className="flex flex-wrap items-center justify-end gap-3 border-t bg-muted/40 px-6 py-4">
                  <Button type="submit">{t("Lưu thay đổi", "Save changes")}</Button>
                </div>
              </form>
            </Card>
          </TabsContent>

          <TabsContent value="skin">
            <SkinProfilePanel profile={profile} onSaved={setProfile} />
          </TabsContent>

          <TabsContent value="products">
            <MyProductsPanel />
          </TabsContent>

          <TabsContent value="security">
            <SecurityPanel onDeleteRequested={() => toast.info(t("Chưa xoá được tài khoản (bản xem trước).", "Account deletion is not available yet (preview)."))} />
          </TabsContent>

          <TabsContent value="prefs">
            <Card className="gap-0 py-0">
              <form onSubmit={previewSave}>
                <CardHeader className="border-b py-5 [--card-spacing:--spacing(6)]">
                  <CardTitle className="text-lg">{t("Tuỳ chọn", "Preferences")}</CardTitle>
                  <CardDescription>{t("Thông báo và ngôn ngữ hiển thị.", "Notifications and display language.")}</CardDescription>
                </CardHeader>
                <CardContent className="grid gap-1 px-6 py-2">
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
                <div className="mt-2 flex justify-end border-t bg-muted/40 px-6 py-4">
                  <Button type="submit">{t("Lưu tuỳ chọn", "Save preferences")}</Button>
                </div>
              </form>
            </Card>
          </TabsContent>
        </FadeIn>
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
