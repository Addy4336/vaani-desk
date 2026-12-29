import { connection } from "next/server";
import { botUrl } from "@/lib/bot-proxy";
import { NGROK_SKIP } from "@/lib/ice";

// Bot health checked server-side so the browser never logs a failed request when the bot is off. Always 200.
export async function GET() {
  await connection(); // per request, never prerendered
  const bot = botUrl();
  if (!bot) return Response.json({ up: false });
  const health = await fetch(`${bot}/health`, { cache: "no-store", headers: NGROK_SKIP, signal: AbortSignal.timeout(5000) })
    .then((r) => (r.ok ? (r.json() as Promise<{ phone?: string }>) : null))
    .catch(() => null);
  return Response.json({ up: !!health, phone: health?.phone }, { headers: { "Cache-Control": "no-store" } });
}
