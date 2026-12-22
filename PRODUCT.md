# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
- **Recruiters and reviewers (first, next month).** VaaniDesk is a portfolio piece shown live. They should sign up, build an agent and talk to it in the browser in a couple of minutes, and leave convinced it is real engineering.
- **Small-business owners in Ahmedabad (right after).** Dental and medical clinics, diagnostic labs, real-estate offices and coaching classes. Non-technical, busy, use both phone and laptop. Their job: get a receptionist that answers calls in Gujarati, Hindi and English and books appointments without them.

## Product Purpose
A self-serve builder for AI phone receptionists. A business picks a template, fills in its details, tests the agent by talking to it in the browser, and the same agent then answers a real Indian phone number. Success: a new account builds a working lab agent in under 10 minutes and talks to it in the browser.

## Positioning
Gujarati first, with Hindi and English inside the same call, for Ahmedabad small businesses. The bot speaks all three (changing language mid-call is not reliable yet) and never books without a spoken read-back and a "yes" (a confirm gate in code, not a prompt). Closest rival (Edesy) is quote-only; developer platforms (Sarvam) are not self-serve for shop owners.

## Operating Context
- Builder: web app (Next.js App Router, shadcn/ui, Supabase auth and Postgres in Mumbai). Agent config is stored as `agents.config` jsonb; the voice bot reads it live.
- Testing: browser call over WebRTC (free), phone call to a Plivo India number (paid, capped).
- Templates: clinic, lab, real estate, coaching.

## Capabilities and Constraints
- Agent fields today (tenants.yaml / agents.config): name, business name, default language (gu/hi/en), voice gender, greeting, services with durations, opening hours and slots, FAQs, booking rules.
- Auth: email code and Google login (planned). Organisations with members and RLS by membership already exist in Supabase.
- UI language: English now; Gujarati UI later. Agent content (greeting, FAQs) is Gujarati/Hindi/English.
- Phone calls cost money; free tier is browser demo plus 3 free 3-minute calls to a shared demo number. No outbound calls.
- Undecided: pricing (Razorpay only after 3 free pilots), custom domain, hosting of the bot (Oracle Mumbai blocked on capacity).

## Brand Commitments
Name: VaaniDesk ("vaani" = voice/speech). No logo or palette yet.

## Evidence on Hand
- Working voice pipeline with a simulated Gujarati to Hindi to English call that books exactly once (logs in tests/smoke, PR #1).
- Two seeded demo agents: Dr Shah Dental and one more in tenants.yaml / Supabase.
- No testimonials, customers, pricing or usage numbers yet: do not fabricate any.

## Product Principles
1. Talk to it within minutes: every screen moves the user toward hearing their own agent.
2. Real over pretend: show real transcripts, languages and bookings, never fake metrics.
3. Gujarati is the proof: regional language is the headline, not a footnote.
4. Safe by default: bookings only after a spoken yes; spend is capped in code.

## Accessibility & Inclusion
WCAG AA contrast and visible focus. Must work at 360 px and on desktop equally. Gujarati and Devanagari text must render well wherever agent content appears.
