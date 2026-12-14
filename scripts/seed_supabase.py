"""Copy tenants.yaml into Supabase as the demo organisation's agents, plus NUMBERS_<ID> phone routes from .env.

Run: python scripts/seed_supabase.py   (needs SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in .env)
Safe to re-run: agents are upserted by slug, routes by number. Prints counts only, never keys or numbers.
"""

import os
import sys
from pathlib import Path

import httpx
import yaml
from dotenv import load_dotenv

DEMO_ORG = "00000000-0000-0000-0000-000000000001"


def main() -> None:
    load_dotenv()
    url, key = os.getenv("SUPABASE_URL", "").rstrip("/"), os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not url or not key:
        sys.exit("set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in .env")
    h = {"apikey": key, "Authorization": f"Bearer {key}", "Prefer": "resolution=merge-duplicates,return=representation"}
    entries = yaml.safe_load(Path("tenants.yaml").read_text(encoding="utf-8"))["tenants"]
    rows = [{"org_id": DEMO_ORG, "slug": t["id"], "config": {k: v for k, v in t.items() if k not in ("id", "numbers")}} for t in entries]
    r = httpx.post(f"{url}/rest/v1/agents", params={"on_conflict": "slug"}, json=rows, headers=h, timeout=10)
    r.raise_for_status()
    ids = {a["slug"]: a["id"] for a in r.json()}
    routes = [
        {"number": "".join(c for c in n if c.isdigit()), "agent_id": ids[t["id"]]}
        for t in entries
        for n in [*(t.get("numbers") or []), *os.getenv(f"NUMBERS_{t['id'].upper()}", "").split(",")]
        if any(c.isdigit() for c in n)
    ]
    if routes:
        httpx.post(f"{url}/rest/v1/phone_routes", params={"on_conflict": "number"}, json=routes, headers=h, timeout=10).raise_for_status()
    print(f"agents upserted: {len(ids)}, phone routes upserted: {len(routes)}")


if __name__ == "__main__":
    main()
