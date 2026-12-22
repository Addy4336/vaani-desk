# Budget log (update after every paid action)

| Provider | Start | Spent | Left | Notes |
|---|---|---|---|---|
| Sarvam | ₹100 (docs figure, confirm on dashboard) | ₹0 | ₹100 | ~₹3-4 per 2.5 min browser call (estimate) |
| Plivo | ~₹1000 signup credit (unverified); expires about 3 weeks after signup | ₹236.60 (verified on the usage page) | ₹764 (user-read from console) | India local number rented, KYC approved via DigiLocker |
| Groq | free tier | ₹0 | - | 30 req/min, 1K req/day, 8K tokens/min on gpt-oss-120b |

## Log
| Date | Action | Cost | Provider | Balance after |
|---|---|---|---|---|
| 2026-12-09 | Earlier Sarvam browser test calls (approx.; confirm on the Sarvam dashboard) | ~₹1 | Sarvam | ~₹99 |
| 2026-12-09 | Deepgram Nova-3 tests + 3 simulated calls (STT only, a few minutes of audio) | $0, from the $200 signup credit (confirm on the Deepgram usage page) | Deepgram | ~$200 |
| 2026-12-09 | Azure F0, Tiny TTS, Groq free tier | ₹0 | - | - |
| 2026-12-10 | India local voice number rented, KYC approved (user did it in the Plivo console; ₹200 rental reported by user) | ~₹200 | Plivo | ₹764 (Plivo usage page: Number Charges ₹236 = ₹200 + 18% GST, plus ₹0.60 other charges; the console balance shows ₹764 and the API shows 9.54 credits) |
| 2026-12-10 | Gemini `gemini-3.5-flash-lite` as the LLM (free AI Studio tier) | ₹0 | Google | - |
| 2026-12-10 | Koyal listening test: 2 Gujarati voices x 5 lines (700 characters, HTTP stream API) | ~₹0.45 estimated at ₹0.65 per 1,000 characters (confirm on the Plivo usage page) | Plivo | ~₹763.5 |
| 2026-12-10 | Koyal adapter check through the real service: 1 sentence, 42 characters | ~₹0.03 estimated | Plivo | ~₹763.4 |
| 2026-12-21 | Two phone test calls of 155 s each (Plivo call records: 0.01425 credits each) plus Koyal voice (~₹0.36 each, from the bot log) | ~₹3 estimated | Plivo | 9.456 credits (`plivo auth whoami`) |
| 2026-12-22 | Latency work: Gemini, Groq and Deepgram test requests (free tiers or signup credit), replayed calls with the local voice | ₹0 | - | - |

## Phone-call cost plan (decided 2026-12-10)
Koyal Hiren is the opt-in voice for **phone calls only** (`PHONE_TTS=koyal`). The browser bench and the default stay on Tiny (free).
All figures are estimates from published rates; confirm each on the Plivo usage page after the first real calls.

| Per 150 s call (a typical booking; the `MAX_CALL_SECONDS` cap is 300 s) | Rs | Basis |
|---|---|---|
| Plivo carrier, inbound India | 0.95 | ₹0.38/min in 30 s pulses = 5 pulses. Audio streaming is included |
| Koyal voice | 0.3 to 1.6 | ₹0.65 per 1,000 characters (about 400 to 700 spoken per call) or, if billed per minute, ₹0.65 x 2.5 min |
| Deepgram STT | 0 | $200 signup credit |
| Gemini free tier, Tiny, hosting (laptop/Oracle free) | 0 | free |
| **Total** | **about 1.3 to 2.6** | |

| Money | Rs |
|---|---|
| Balance now | ~763 |
| Number rental renews (₹236/month incl. 18% GST, first renewal about 10 Jan) | -236 |
| Reserve for debugging, failed and test calls | -150 |
| **Available for demo calls** | **~375** |

At the worst case (₹2.6) that is about 150 calls; at ₹1.4 about 290. **Plan: at most 100 phone calls (about ₹260 worst case)**, which leaves about ₹150 spare. Guards already in the app: 300 s per call (raised from 150 on 2026-12-22, so the longest call costs about twice the figures above), 3 calls per caller per day, 40 minutes per day. Stop and re-plan if the usage page shows a per-call cost above ₹3.
Sarvam (~₹99) stays untouched, for a special recruiter demo only.
| 2026-12-10 | First real phone call: 99 s answered, billed 120 s (4 x 30 s pulses), Tiny voice, Gemini free, Deepgram from credit | ~₹0.9 (Plivo record: 0.0095 credits for the call; balance dropped 0.0112 credits; at the console rate of about ₹80 per credit) | Plivo | ~₹763 |
| 2026-12-11 | Koyal Hindi (Aman, Ritika) and English (Karan, Prerna) samples: 4 requests, 2 of them refused for a bad language code (no charge seen) and redone. 360 characters sent in all | ~₹0.27 (credits 9.50308 -> 9.49971 = 0.00338 at about ₹80 each). **Billing is per character**: 184 characters cost 0.00176 credits, about ₹0.14, in line with ₹0.65 per 1,000 | Plivo | ~₹762.7 |
| 2026-12-11 | M9 checks: Deepgram streaming tests (about 10 short clips), Azure free-tier caller voice, 4 simulated calls with Gemini | ₹0 (free credit and free tiers) | Deepgram, Azure, Google | - |
| 2026-12-11 | Supabase project "vaanidesk" (Mumbai, free plan) | ₹0 | Supabase | - |
