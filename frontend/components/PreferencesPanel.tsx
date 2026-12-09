"use client";

// Account > Preferences: language, theme, motion and the home page "today" card.
// Every change applies at once and is saved to the account (see lib/prefs.tsx).

import { CheckCircle2Icon, CloudOffIcon, Loader2Icon, MonitorIcon, MoonIcon, SunIcon } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";

import { SettingRow, SettingsCard } from "@/components/SettingsCard";
import { Switch } from "@/components/ui/switch";
import { useI18n, type Lang } from "@/lib/i18n";
import { usePrefs, usePrefsSyncState } from "@/lib/prefs";
import type { Preferences } from "@/lib/types";
import { cn } from "@/lib/utils";

function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: { value: T; label: string; icon?: ReactNode; lang?: string }[];
  onChange: (value: T) => void;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-lg border bg-muted/50 p-0.5">
      {options.map((o) => {
        const on = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={on}
            lang={o.lang}
            onClick={() => onChange(o.value)}
            className={cn(
              "inline-flex h-8 items-center gap-1.5 rounded-md px-3 text-sm font-medium transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
              on ? "bg-card text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground",
            )}
          >
            {o.icon}
            {o.label}
          </button>
        );
      })}
    </div>
  );
}

/** A small picture of the app in each theme, so the choice is visible before picking it. */
function ThemeSwatch({ theme }: { theme: "light" | "dark" | "system" }) {
  const light = "bg-[#f6f8f7]";
  const dark = "bg-[#0e1a1b]";
  return (
    <span className="flex h-14 w-full overflow-hidden rounded-md border" aria-hidden="true">
      {theme === "system" ? (
        <>
          <span className={cn("flex-1 p-1.5", light)}>
            <span className="block h-1.5 w-3/4 rounded bg-[#1b2a2f]/70" />
            <span className="mt-1 block h-1.5 w-1/2 rounded bg-[#2e7d6b]" />
          </span>
          <span className={cn("flex-1 p-1.5", dark)}>
            <span className="block h-1.5 w-3/4 rounded bg-[#e4eeea]/70" />
            <span className="mt-1 block h-1.5 w-1/2 rounded bg-[#5fc2a6]" />
          </span>
        </>
      ) : (
        <span className={cn("flex-1 p-1.5", theme === "light" ? light : dark)}>
          <span className={cn("block h-1.5 w-2/3 rounded", theme === "light" ? "bg-[#1b2a2f]/70" : "bg-[#e4eeea]/70")} />
          <span className={cn("mt-1 block h-1.5 w-1/3 rounded", theme === "light" ? "bg-[#2e7d6b]" : "bg-[#5fc2a6]")} />
          <span className={cn("mt-2 block h-3 w-full rounded", theme === "light" ? "bg-white" : "bg-[#142425]")} />
        </span>
      )}
    </span>
  );
}

function SaveStatus() {
  const { t } = useI18n();
  const state = usePrefsSyncState();
  if (state === "idle") return <span className="text-xs text-muted-foreground">{t("Thay đổi được lưu tự động.", "Changes save automatically.")}</span>;
  return (
    <span role="status" data-testid="prefs-status" data-state={state} className={cn("inline-flex items-center gap-1.5 text-xs", state === "error" ? "text-warning" : "text-muted-foreground")}>
      {state === "saving" && <Loader2Icon className="size-3.5 animate-spin" />}
      {state === "saved" && <CheckCircle2Icon className="size-3.5 text-good" />}
      {state === "error" && <CloudOffIcon className="size-3.5" />}
      {state === "saving"
        ? t("Đang lưu…", "Saving…")
        : state === "saved"
          ? t("Đã lưu vào tài khoản", "Saved to your account")
          : t("Chưa lưu lên tài khoản; vẫn dùng được trên máy này.", "Not saved to your account; still applies on this device.")}
    </span>
  );
}

export function PreferencesPanel() {
  const { t, lang, setLang } = useI18n();
  const { prefs, setPrefs } = usePrefs();
  const [deviceReduces, setDeviceReduces] = useState(false);
  useEffect(() => setDeviceReduces(window.matchMedia("(prefers-reduced-motion: reduce)").matches), []);

  const themes: { value: Preferences["theme"]; label: string; icon: ReactNode }[] = [
    { value: "system", label: t("Theo thiết bị", "Device"), icon: <MonitorIcon className="size-4" /> },
    { value: "light", label: t("Sáng", "Light"), icon: <SunIcon className="size-4" /> },
    { value: "dark", label: t("Tối", "Dark"), icon: <MoonIcon className="size-4" /> },
  ];

  return (
    <div className="grid gap-4" data-testid="preferences-panel">
      <SettingsCard
        title={t("Hiển thị", "Display")}
        description={t("Ngôn ngữ và giao diện, áp dụng ngay và đồng bộ trên mọi thiết bị.", "Language and appearance; applies at once and syncs to every device.")}
        footer={<SaveStatus />}
      >
        <SettingRow title={t("Ngôn ngữ", "Language")} hint={t("Cả nội dung chấm điểm và giải thích thành phần.", "Includes scoring and ingredient notes.")}>
          <Segmented<Lang>
            label={t("Ngôn ngữ", "Language")}
            value={lang}
            onChange={setLang}
            options={[
              { value: "vi", label: "Tiếng Việt", lang: "vi" },
              { value: "en", label: "English", lang: "en" },
            ]}
          />
        </SettingRow>
        <div className="border-b px-6 py-4">
          <p className="text-sm font-medium">{t("Giao diện", "Theme")}</p>
          <p className="mt-0.5 text-xs text-muted-foreground">{t("“Theo thiết bị” tự đổi sáng/tối theo cài đặt của máy.", "“Device” follows your device's light/dark setting.")}</p>
          <div role="radiogroup" aria-label={t("Giao diện", "Theme")} className="mt-3 grid max-w-lg grid-cols-3 gap-3">
            {themes.map((o) => {
              const on = prefs.theme === o.value;
              return (
                <button
                  key={o.value}
                  type="button"
                  role="radio"
                  aria-checked={on}
                  onClick={() => setPrefs({ theme: o.value })}
                  className={cn(
                    "grid gap-2 rounded-lg border p-2 text-left transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                    on ? "border-primary ring-2 ring-primary/30" : "hover:border-foreground/30",
                  )}
                >
                  <ThemeSwatch theme={o.value} />
                  <span className="flex items-center gap-1.5 text-sm font-medium">
                    {o.icon}
                    {o.label}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
        <SettingRow
          htmlFor="pref-motion"
          title={t("Giảm chuyển động", "Reduce motion")}
          hint={
            deviceReduces
              ? t("Máy của bạn đang bật giảm chuyển động, nên hiệu ứng đã được giảm sẵn.", "Your device already asks for reduced motion, so effects are reduced.")
              : t("Tắt hiệu ứng trượt và phóng to; chỉ giữ hiệu ứng mờ dần.", "Turns off sliding and zooming effects; keeps simple fades.")
          }
        >
          <Switch id="pref-motion" checked={prefs.motion === "reduce"} onCheckedChange={(v) => setPrefs({ motion: v ? "reduce" : "system" })} />
        </SettingRow>
      </SettingsCard>

      <SettingsCard
        title={t("Trang chủ", "Home page")}
        description={t("Những gì hiện ở trang chủ khi bạn mở app.", "What shows on the home page when you open the app.")}
      >
        <SettingRow
          htmlFor="pref-today"
          title={t("Hôm nay dùng gì", "What to use today")}
          hint={t(
            "Hiện các bước sáng và tối của hôm nay theo lịch skin cycling, để khỏi phải mở builder mỗi tối.",
            "Shows today's morning and evening steps from your skin cycling plan, so you don't need to open the builder every night.",
          )}
        >
          <Switch id="pref-today" checked={prefs.show_today} onCheckedChange={(v) => setPrefs({ show_today: v })} />
        </SettingRow>
      </SettingsCard>
    </div>
  );
}
