import { NextResponse, type NextRequest } from "next/server";
import { createServerClient } from "@supabase/ssr";

// Refreshes the Supabase session cookie and sends signed-out visitors to /login. Data access is still enforced by row-level security.
export async function proxy(request: NextRequest) {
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
  const onLogin = request.nextUrl.pathname === "/login";
  if (request.nextUrl.pathname === "/auth/callback" || request.nextUrl.pathname === "/try") return response; // /try: public demo
  if (!data.user && !onLogin) return NextResponse.redirect(new URL("/login", request.url));
  if (data.user && onLogin) return NextResponse.redirect(new URL("/", request.url));
  return response;
}

export const config = {
  // everything except Next internals, static files and the voice-bot passthrough
  matcher: ["/((?!_next/|bot/|favicon.ico|.*\\.(?:svg|png|jpg|webp|ico)$).*)"],
};
