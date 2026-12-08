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
import { AvatarError, prepareAvatar } from "@/lib/avatar";
import { LOCATE_MESSAGES, PROVINCES, locateProvince, type LocateError } from "@/lib/provinces";
import { loadProfile } from "@/lib/storage";
import type { Profile } from "@/lib/types";
import { cn } from "@/lib/utils";

const SECTIONS = [
  { id: "info", label: "Thông tin cá nhân" },
  { id: "skin", label: "Hồ sơ da" },
  { id: "security", label: "Bảo mật" },
  { id: "prefs", label: "Tuỳ chọn" },
] as const;

type SectionId = (typeof SECTIONS)[number]["id"];

const PREVIEW_NOTICE = "Mục này chưa được lưu lên máy chủ (bản xem trước).";

function AccountContent() {
  const { user, token, logout, setUser } = useAuth();
  const fileRef = useRef<HTMLInputElement>(null);
  const [avatarBusy, setAvatarBusy] = useState(false);
  const router = useRouter();
  const params = useSearchParams();
  const initialTab = SECTIONS.some((s) => s.id === params.get("tab")) ? (params.get("tab") as SectionId) : "info";
  const [section, setSection] = useState<SectionId>(initialTab);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [info, setInfo] = useState({ name: "", birthday: "", gender: "", city: "" });
  const [prefs, setPrefs] = useState({ email: true, reminders: false, language: "vi" });
  const [locating, setLocating] = useState(false);
  const [locateNote, setLocateNote] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => setSection(initialTab), [initialTab]);

  useEffect(() => {
    setProfile(loadProfile());
    if (!token) return;
    api
      .getState(token)
      .then((s) => s.profile && setProfile(s.profile))
      .catch(() => undefined);
  }, [token]);

  const fillCityFromLocation = async () => {
    setLocating(true);
    setLocateNote(null);
    try {
      const province = await locateProvince();
      setInfo((current) => ({ ...current, city: province }));
      setLocateNote({ ok: true, text: `Đã điền theo vị trí hiện tại: ${province}. Toạ độ không được gửi lên máy chủ.` });
    } catch (code) {
      setLocateNote({ ok: false, text: LOCATE_MESSAGES[code as LocateError] ?? LOCATE_MESSAGES.unavailable });
    } finally {
      setLocating(false);
    }
  };

  const previewSave = (e: FormEvent) => {
    e.preventDefault();
    toast.info(PREVIEW_NOTICE);
  };

  const onPickAvatar = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = ""; // picking the same file again should still work
    if (!file || !token) return;
    setAvatarBusy(true);
    try {
      const image = await prepareAvatar(file);
      setUser(await api.uploadAvatar(token, image));
      toast.success("Đã cập nhật ảnh đại diện.");
    } catch (err) {
      toast.error(err instanceof AvatarError ? err.message : errorMessage(err, "Không tải được ảnh lên."));
    } finally {
      setAvatarBusy(false);
    }
  };

  const removeAvatar = async () => {
    if (!token) return;
    setAvatarBusy(true);
    try {
      setUser(await api.deleteAvatar(token));
      toast.success("Đã xoá ảnh đại diện.");
    } catch (err) {
      toast.error(errorMessage(err, "Không xoá được ảnh."));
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
          <h1 className="text-2xl font-bold tracking-tight">{info.name || "Tài khoản của bạn"}</h1>
          <p className="truncate text-sm text-muted-foreground">{user.email}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <input ref={fileRef} type="file" accept="image/*" className="sr-only" onChange={onPickAvatar} aria-label="Chọn ảnh đại diện" />
            <Button size="sm" variant="outline" onClick={() => fileRef.current?.click()} disabled={avatarBusy}>
              <CameraIcon />
              {user.avatar_url ? "Đổi ảnh đại diện" : "Thêm ảnh đại diện"}
            </Button>
            {user.avatar_url && (
              <Button size="sm" variant="ghost" onClick={removeAvatar} disabled={avatarBusy}>
                <Trash2Icon />
                Xoá ảnh
              </Button>
            )}
          </div>
        </div>
        <Button variant="outline" onClick={signOut}>
          <LogOutIcon />
          Đăng xuất
        </Button>
      </div>

      <Tabs
        value={section}
        onValueChange={(v) => setSection(v as SectionId)}
        orientation="vertical"
        className="grid gap-6 md:grid-cols-[13rem_1fr]"
      >
        <TabsList
          aria-label="Mục tài khoản"
          className="h-auto w-full flex-row justify-start overflow-x-auto bg-transparent p-0 md:flex-col md:items-stretch"
        >
          {SECTIONS.map((s) => (
            <TabsTrigger
              key={s.id}
              value={s.id}
              className="h-9 flex-none justify-start px-3 data-[state=active]:bg-accent data-[state=active]:text-accent-foreground data-[state=active]:shadow-none md:w-full"
            >
              {s.label}
            </TabsTrigger>
          ))}
        </TabsList>

        <div className="min-w-0">
          <TabsContent value="info">
            <Card className="[--card-spacing:--spacing(6)]">
              <form onSubmit={previewSave}>
                <CardHeader>
                  <CardTitle>Thông tin cá nhân</CardTitle>
                  <CardDescription>Giúp gợi ý sản phẩm và giá theo nơi bạn sống.</CardDescription>
                </CardHeader>
                <CardContent className="grid gap-5 pt-5 sm:grid-cols-2">
                  <div className="grid gap-2">
                    <Label htmlFor="name">Tên hiển thị</Label>
                    <Input id="name" className="h-10" value={info.name} placeholder="Ví dụ: Ngọc Anh" onChange={(e) => setInfo({ ...info, name: e.target.value })} />
                  </div>
                  <div className="grid gap-2">
                    <Label htmlFor="email">Email</Label>
                    <Input id="email" className="h-10" value={user.email} readOnly disabled />
                  </div>
                  <div className="grid gap-2">
                    <Label htmlFor="birthday">Ngày sinh</Label>
                    <Input id="birthday" type="date" className="h-10" value={info.birthday} onChange={(e) => setInfo({ ...info, birthday: e.target.value })} />
                  </div>
                  <div className="grid gap-2">
                    <Label htmlFor="gender">Giới tính</Label>
                    <NativeSelect id="gender" className="w-full [&_select]:h-10" value={info.gender} onChange={(e) => setInfo({ ...info, gender: e.target.value })}>
                      <NativeSelectOption value="">Không muốn trả lời</NativeSelectOption>
                      <NativeSelectOption value="female">Nữ</NativeSelectOption>
                      <NativeSelectOption value="male">Nam</NativeSelectOption>
                      <NativeSelectOption value="other">Khác</NativeSelectOption>
                    </NativeSelect>
                  </div>
                  <div className="grid gap-2 sm:col-span-2">
                    <Label htmlFor="city">Tỉnh / thành phố</Label>
                    <div className="flex flex-col gap-2 sm:flex-row">
                      <Input
                        id="city"
                        className="h-10 flex-1"
                        list="province-list"
                        value={info.city}
                        placeholder="Ví dụ: TP. Hồ Chí Minh"
                        autoComplete="address-level1"
                        onChange={(e) => {
                          setInfo({ ...info, city: e.target.value });
                          setLocateNote(null);
                        }}
                      />
                      <Button type="button" variant="outline" className="h-10" onClick={fillCityFromLocation} disabled={locating}>
                        {locating ? <Loader2Icon className="animate-spin" /> : <MapPinIcon />}
                        {locating ? "Đang định vị..." : "Dùng vị trí hiện tại"}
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
                  <Button type="submit">Lưu thay đổi</Button>
                </CardFooter>
              </form>
            </Card>
          </TabsContent>

          <TabsContent value="skin">
            <SkinProfilePanel profile={profile} onSaved={setProfile} />
          </TabsContent>

          <TabsContent value="security">
            <SecurityPanel onDeleteRequested={() => toast.info("Chưa xoá được tài khoản (bản xem trước).")} />
          </TabsContent>

          <TabsContent value="prefs">
            <Card className="[--card-spacing:--spacing(6)]">
              <form onSubmit={previewSave}>
                <CardHeader>
                  <CardTitle>Tuỳ chọn</CardTitle>
                  <CardDescription>Thông báo và ngôn ngữ hiển thị.</CardDescription>
                </CardHeader>
                <CardContent className="grid gap-1 pt-4">
                  <Label htmlFor="pref-email" className="flex cursor-pointer items-center justify-between gap-4 border-b py-3 font-normal">
                    <span className="grid gap-0.5">
                      <span className="font-medium">Nhận email gợi ý</span>
                      <span className="text-sm text-muted-foreground">Sản phẩm mới hợp với hồ sơ da của bạn</span>
                    </span>
                    <Switch id="pref-email" checked={prefs.email} onCheckedChange={(v) => setPrefs({ ...prefs, email: v })} />
                  </Label>
                  <Label htmlFor="pref-reminders" className="flex cursor-pointer items-center justify-between gap-4 border-b py-3 font-normal">
                    <span className="grid gap-0.5">
                      <span className="font-medium">Nhắc lịch routine</span>
                      <span className="text-sm text-muted-foreground">Nhắc tối nào dùng hoạt chất nào theo lịch skin cycling</span>
                    </span>
                    <Switch id="pref-reminders" checked={prefs.reminders} onCheckedChange={(v) => setPrefs({ ...prefs, reminders: v })} />
                  </Label>
                  <div className="grid max-w-xs gap-2 pt-4">
                    <Label htmlFor="language">Ngôn ngữ</Label>
                    <NativeSelect id="language" className="w-full [&_select]:h-10" value={prefs.language} onChange={(e) => setPrefs({ ...prefs, language: e.target.value })}>
                      <NativeSelectOption value="vi">Tiếng Việt</NativeSelectOption>
                      <NativeSelectOption value="en">English</NativeSelectOption>
                    </NativeSelect>
                  </div>
                </CardContent>
                <CardFooter className="mt-2 justify-end bg-transparent">
                  <Button type="submit">Lưu tuỳ chọn</Button>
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
