import { createBrowserClient } from "@supabase/ssr";

// Browser client: the session lives in cookies so proxy.ts can see it. Row-level security limits every query to the user's organisation.
export const supabase = createBrowserClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!,
);
