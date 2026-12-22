# Production readiness (checked 2026-12-22)

## In place
- Code-enforced booking confirmation, double-booking blocked in the database.
- Code blocks "booked" without a saved booking and any promised call back or message (word patterns: extend them when a log shows a new wording).
- Reply rules in code, automatic hang-up, a spoken "please say that again" when no model answers in 8 s.
- A second model when the first is slow or fails.
- Spend guard, per-call time limit, signed stream tokens, Plivo signature check, hashed caller numbers, row-level security.
- Tests in CI; scripted call eval run by hand (`tests/smoke/call_eval.py`).

## Missing before a real business relies on it
| Gap | What happens today | Needed |
| --- | --- | --- |
| Hosting | The bot runs on a laptop behind a tunnel. | An always-on server in India. |
| Model quota | Free tiers: slow spells and "high demand" errors; the backup has a small per-minute and daily limit. | A paid tier once there is a client. |
| Caller privacy | No notice that the call is transcribed, no transcript retention or deletion. Google's free tier may use prompts to improve its products. | A spoken or written notice, a retention period, a paid model tier. |
| Monitoring | Failures are visible only in the laptop's log. | An alert when the bot is down or calls fail. |
| Quality | No native Gujarati review; the eval is text only, so speech recognition is not measured. | Recorded real calls (with consent) replayed as a regression set. |
| Call length | Every call is cut at 150 s. A normal booking took 120 s. | A higher limit, with the daily minute cap kept as the spend guard. |
| Callback and human handoff | The agent says it cannot take a message or transfer the call. An upset caller has to reach the business another way. | A message record the owner is alerted to, and call transfer. |
| Silent caller | The call stays open until the time limit. | Ask "are you there?", then end. |
