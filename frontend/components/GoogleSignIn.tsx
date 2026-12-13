"use client";

// "Sign in with Google" button using Google Identity Services, with the "or" divider above it.
// The OAuth client ID comes from the backend (GET /auth/config → GOOGLE_CLIENT_ID), so it is set in one place;
// without one, a production build shows nothing.

import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

const GSI_SRC = "https://accounts.google.com/gsi/client";

interface GoogleId {
  initialize: (options: { client_id: string; callback: (r: { credential: string }) => void }) => void;
  renderButton: (parent: HTMLElement, options: Record<string, unknown>) => void;
}

declare global {
  interface Window {
    google?: { accounts: { id: GoogleId } };
  }
}

let scriptPromise: Promise<void> | null = null;

function loadScript(): Promise<void> {
  if (window.google?.accounts?.id) return Promise.resolve();
  scriptPromise ??= new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = GSI_SRC;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => {
      scriptPromise = null;
      reject(new Error("gsi"));
    };
    document.head.appendChild(script);
  });
  return scriptPromise;
}

interface Props {
  onSuccess: () => void;
  onError: (message: string) => void;
}

export function GoogleSignIn({ onSuccess, onError }: Props) {
  const { loginWithGoogle } = useAuth();
  const { t, lang } = useI18n();
  const ref = useRef<HTMLDivElement>(null);
  const [clientId, setClientId] = useState<string | null | undefined>(undefined);
  const [failed, setFailed] = useState(false);
  const [unreachable, setUnreachable] = useState(false);

  // Keep the latest callbacks without re-initialising Google on every render.
  const handlers = useRef({ onSuccess, onError, loginWithGoogle });
  handlers.current = { onSuccess, onError, loginWithGoogle };
  const failMessage = useRef("");
  failMessage.current = t("Đăng nhập bằng Google không thành công.", "Google sign-in failed.");

  useEffect(() => {
    api
      .authConfig()
      .then((c) => setClientId(c.google_client_id))
      // Not the same as "not configured": the backend could not be reached at all.
      .catch(() => {
        setUnreachable(true);
        setClientId(null);
      });
  }, []);

  useEffect(() => {
    if (!clientId || !ref.current) return;
    let cancelled = false;
    loadScript()
      .then(() => {
        const gid = window.google?.accounts.id;
        if (cancelled || !gid || !ref.current) return;
        gid.initialize({
          client_id: clientId,
          callback: async ({ credential }) => {
            try {
              await handlers.current.loginWithGoogle(credential);
              handlers.current.onSuccess();
            } catch (e) {
              handlers.current.onError(errorMessage(e, failMessage.current));
            }
          },
        });
        ref.current.replaceChildren();
        gid.renderButton(ref.current, {
          theme: "outline",
          size: "large",
          text: "continue_with",
          shape: "rectangular",
          locale: lang,
          width: Math.min(ref.current.offsetWidth || 360, 400),
        });
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [clientId, lang]);

  if (clientId === undefined) return null;
  // Not set up on this server (no GOOGLE_CLIENT_ID): people signing in see nothing rather than a button that
  // cannot work; while developing, the note below says what is missing.
  if (!clientId && !unreachable && process.env.NODE_ENV === "production") return null;

  const divider = (
    <div className="flex items-center gap-3 text-xs text-muted-foreground" aria-hidden="true">
      <span className="h-px flex-1 bg-border" />
      {t("hoặc", "or")}
      <span className="h-px flex-1 bg-border" />
    </div>
  );

  if (!clientId || failed) {
    const note = failed
      ? t("Không tải được dịch vụ đăng nhập của Google.", "Could not load Google sign-in.")
      : unreachable
        ? t(
            "Không kết nối được máy chủ (backend). Kiểm tra backend đang chạy ở cổng 8000.",
            "Could not reach the server (backend). Check that the backend is running on port 8000.",
          )
        : t("Đăng nhập Google chưa được cấu hình (cần GOOGLE_CLIENT_ID ở backend).", "Google sign-in is not configured (set GOOGLE_CLIENT_ID on the backend).");
    return (
      <>
        {divider}
        <div className="grid gap-1.5">
          <Button type="button" variant="outline" size="lg" className="h-10 w-full" disabled>
            <GoogleMark />
            {t("Tiếp tục với Google", "Continue with Google")}
          </Button>
          <p className="text-center text-xs text-muted-foreground" data-testid="google-signin-note">
            {note}
          </p>
        </div>
      </>
    );
  }

  return (
    <>
      {divider}
      <div ref={ref} className="flex min-h-10 justify-center" />
    </>
  );
}

export function GoogleMark() {
  return (
    <svg viewBox="0 0 24 24" className="size-4" aria-hidden="true">
      <path fill="#4285F4" d="M22.6 12.3c0-.8-.1-1.5-.2-2.3H12v4.3h5.9a5 5 0 0 1-2.2 3.3v2.7h3.6c2.1-1.9 3.3-4.8 3.3-8Z" />
      <path fill="#34A853" d="M12 23c3 0 5.5-1 7.3-2.7l-3.6-2.7c-1 .7-2.2 1.1-3.7 1.1-2.9 0-5.3-1.9-6.2-4.5H2.1v2.8A11 11 0 0 0 12 23Z" />
      <path fill="#FBBC05" d="M5.8 14.2a6.6 6.6 0 0 1 0-4.3V7.1H2.1a11 11 0 0 0 0 9.9l3.7-2.8Z" />
      <path fill="#EA4335" d="M12 5.4c1.6 0 3.1.6 4.2 1.7l3.2-3.2A11 11 0 0 0 2.1 7.1l3.7 2.8C6.7 7.3 9.1 5.4 12 5.4Z" />
    </svg>
  );
}
