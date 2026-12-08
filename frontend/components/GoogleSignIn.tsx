"use client";

// "Sign in with Google" button using Google Identity Services.
// The OAuth client ID comes from the backend (GET /auth/config → GOOGLE_CLIENT_ID), so it is set in one place.

import { useEffect, useRef, useState } from "react";

import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";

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
  const ref = useRef<HTMLDivElement>(null);
  const [clientId, setClientId] = useState<string | null | undefined>(undefined);
  const [failed, setFailed] = useState(false);

  // Keep the latest callbacks without re-initialising Google on every render.
  const handlers = useRef({ onSuccess, onError, loginWithGoogle });
  handlers.current = { onSuccess, onError, loginWithGoogle };

  useEffect(() => {
    api
      .authConfig()
      .then((c) => setClientId(c.google_client_id))
      .catch(() => setClientId(null));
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
              handlers.current.onError(errorMessage(e, "Đăng nhập bằng Google không thành công."));
            }
          },
        });
        gid.renderButton(ref.current, {
          theme: "outline",
          size: "large",
          text: "continue_with",
          shape: "rectangular",
          locale: "vi",
          width: Math.min(ref.current.offsetWidth || 360, 400),
        });
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [clientId]);

  if (clientId === undefined) return null;

  if (!clientId || failed) {
    return (
      <div className="google-off">
        <button type="button" className="btn google-btn" disabled>
          <span className="google-g" aria-hidden="true">
            G
          </span>
          Tiếp tục với Google
        </button>
        <p className="small muted" style={{ margin: "4px 0 0" }}>
          {failed
            ? "Không tải được dịch vụ đăng nhập của Google."
            : "Đăng nhập Google chưa được cấu hình (cần GOOGLE_CLIENT_ID ở backend)."}
        </p>
      </div>
    );
  }

  return <div ref={ref} className="google-slot" />;
}
