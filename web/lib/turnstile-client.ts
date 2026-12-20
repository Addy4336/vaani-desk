// Turnstile in the browser: one widget, invisible unless Cloudflare wants a click, and a fresh single-use token per call.
// Off (resolves "") when NEXT_PUBLIC_TURNSTILE_SITE_KEY is unset. proxy.ts checks the token on the offer.

type Turnstile = {
  render: (el: HTMLElement, opts: Record<string, unknown>) => string;
  execute: (id: string) => void;
  reset: (id: string) => void;
};

let api: Promise<Turnstile> | undefined;
let widget: string | undefined;
let pending: { resolve: (t: string) => void; reject: (e: Error) => void } | undefined;

function load(): Promise<Turnstile> {
  return (api ??= new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
    s.async = true;
    s.onload = () => {
      const ts = (window as { turnstile?: Turnstile }).turnstile;
      if (ts) resolve(ts);
      else reject(new Error("turnstile missing"));
    };
    s.onerror = () => {
      api = undefined; // let the next call try the download again
      s.remove();
      reject(new Error("turnstile failed to load"));
    };
    document.head.appendChild(s);
  }));
}

async function solve(sitekey: string): Promise<string> {
  const ts = await load();
  return new Promise((resolve, reject) => {
    pending = { resolve, reject };
    if (widget === undefined) {
      // fixed at the bottom so the checkbox is on screen if Cloudflare asks for one
      const el = document.body.appendChild(document.createElement("div"));
      el.style.cssText = "position:fixed;bottom:16px;left:50%;transform:translateX(-50%);z-index:60";
      widget = ts.render(el, {
        sitekey,
        appearance: "interaction-only",
        execution: "execute",
        callback: (t: string) => pending?.resolve(t),
        "error-callback": () => pending?.reject(new Error("turnstile error")),
      });
    } else ts.reset(widget); // a token is single-use: clear the last one before asking again
    ts.execute(widget);
  });
}

export function turnstileToken(): Promise<string> {
  const sitekey = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY;
  if (!sitekey) return Promise.resolve("");
  let timer: ReturnType<typeof setTimeout> | undefined;
  const timeout = new Promise<never>((_, reject) => (timer = setTimeout(() => reject(new Error("turnstile timeout")), 15000)));
  return Promise.race([solve(sitekey), timeout]).finally(() => clearTimeout(timer));
}
