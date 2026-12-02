"use client";

import { useEffect, useRef } from "react";

/** Telegram's official Login Widget. Works only on the domain set with @BotFather /setdomain. */
export function TelegramLogin({ bot }: { bot: string }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const script = document.createElement("script");
    script.src = "https://telegram.org/js/telegram-widget.js?22";
    script.async = true;
    script.setAttribute("data-telegram-login", bot);
    script.setAttribute("data-size", "large");
    script.setAttribute("data-radius", "10");
    script.setAttribute("data-userpic", "false");
    script.setAttribute("data-auth-url", `${window.location.origin}/api/auth/telegram`);
    el.replaceChildren(script);
    return () => el.replaceChildren();
  }, [bot]);

  return <div ref={ref} className="min-h-11" />;
}
