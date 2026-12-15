import { NextResponse, type NextRequest } from "next/server";
import { createServerClient } from "@supabase/ssr";

// The default Supabase email carries a sign-in link (custom SMTP is needed to edit it). The link lands here with ?code=, which becomes a session cookie.
export async function GET(request: NextRequest) {
  const code = request.nextUrl.searchParams.get("code");
  // dev only: a link minted with the admin API, no email sent. Not bound to this browser, so never in production (login CSRF).
  const tokenHash = process.env.NODE_ENV !== "production" ? request.nextUrl.searchParams.get("token_hash") : null;
  const response = NextResponse.redirect(new URL(code || tokenHash ? "/agents" : "/login", request.url));
  if (!code && !tokenHash) return response;
  const supabase = createServerClient(process.env.NEXT_PUBLIC_SUPABASE_URL!, process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!, {
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll: (list) => list.forEach(({ name, value, options }) => response.cookies.set(name, value, options)),
    },
  });
  const { error } = code ? await supabase.auth.exchangeCodeForSession(code) : await supabase.auth.verifyOtp({ token_hash: tokenHash!, type: "magiclink" });
  return error ? NextResponse.redirect(new URL("/login?error=link", request.url)) : response;
}
