import { connection } from "next/server";
import { NGROK_SKIP } from "@/lib/ice";

// Bot health checked server-side so the browser never logs a failed request when the bot is off. Always 200.
export async function GET() {
  await connection(); // per request, never prerendered
  const bot = process.env.BOT_URL || (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "");
  if (!bot) return Response.json({ up: false });
  const up = await fetch(`${bot}/health`, { cache: "no-store", headers: NGROK_SKIP, signal: AbortSignal.timeout(2500) }).then((r) => r.ok, () => false);
  return Response.json({ up }, { headers: { "Cache-Control": "no-store" } });
}
