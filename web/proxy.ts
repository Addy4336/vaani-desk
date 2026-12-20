import { NextResponse, type NextRequest } from "next/server";
import { createServerClient } from "@supabase/ssr";
import { botHeaders, botUrl, clientIp } from "@/lib/bot-proxy";
import { needsCaptcha, TOKEN_HEADER, verifyTurnstile } from "@/lib/turnstile";

// Refreshes the Supabase session cookie and sends signed-out visitors to /login. Data access is still enforced by row-level security.
export async function proxy(request: NextRequest) {
  const path = request.nextUrl.pathname;
  if (path.startsWith("/bot/")) {
    // The browser's test call reaches the voice bot through here: no CORS, its address stays server-side, and the secret proves the visitor IP.
    const bot = botUrl();
    if (!bot) return new NextResponse(null, { status: 404 });
    // Starting a call needs a Turnstile token when TURNSTILE_SECRET_KEY is set; the UI shows reason "captcha" as its own error.
    const token = request.headers.get(TOKEN_HEADER);
    if (needsCaptcha(request.method, path) && !(await verifyTurnstile(token, clientIp(request.headers), process.env.TURNSTILE_SECRET_KEY)))
      return NextResponse.json({ reason: "captcha" }, { status: 403 });
    const headers = botHeaders(request.headers, process.env.BOT_PROXY_SECRET);
    return NextResponse.rewrite(new URL(`${bot}${path.slice(4)}${request.nextUrl.search}`), { request: { headers } });
  }
  let response = NextResponse.next({ request });
  const supabase = createServerClient(process.env.NEXT_PUBLIC_SUPABASE_URL!, process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!, {
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll: (list) => {
        list.forEach(({ name, value }) => request.cookies.set(name, value));
        response = NextResponse.next({ request });
        list.forEach(({ name, value, options }) => response.cookies.set(name, value, options));
      },
    },
  });
  const { data } = await supabase.auth.getUser();
  const onLogin = path === "/login";
  if (path === "/" || path === "/auth/callback" || path === "/try" || path === "/api/bot-status") return response; // public landing, demo and its bot check
  if (!data.user && !onLogin) return NextResponse.redirect(new URL("/login", request.url));
  if (data.user && onLogin) return NextResponse.redirect(new URL("/agents", request.url));
  return response;
}

export const config = {
  // everything except Next internals and static files
  matcher: ["/((?!_next/|favicon.ico|.*\\.(?:svg|png|jpg|webp|ico)$).*)"],
};
