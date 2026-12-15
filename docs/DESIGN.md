# VaaniDesk design

One world for the whole web app: the shop's **day register (khata bahi) that answers the phone**. It refuses the grey-and-one-blue AI dashboard and the purple-gradient AI landing page. Tokens live in `web/app/globals.css`; this file records why.

## Palette (light / dark)

| Role | Light | Dark | Use |
|---|---|---|---|
| Ledger page (background) | `#f7f1e3` | `#121a30` | page ground |
| Indigo ink (foreground) | `#1d2b4f` | `#efe7d3` | text |
| Card | `#fffdf7` | `#18223d` | ruled modules |
| Crimson cloth (primary, rail) | `#9e1b2b` | `#c8394a` fill, `#6e1320` rail | binding, primary actions, the landing hero field |
| Turmeric | `#e8a317` | same | the binding edge, the active step, the live call, the "posted" stamp; nothing else |
| Posted green | `#2f6b3a` | `#7cc28a` | confirmed bookings |
| Hairline | `#c9bfa8` | `#34405f` | every divider; one-pixel rules, no shadows |
| Ink panel | `#1d2b4f` | `#0a1020` | dense technical band (landing architecture) |

Strategy: restrained inside the app (Operate). The landing page (Persuade) is **committed**: the crimson cloth owns the whole first viewport, bound by a 6 px turmeric edge, then the page turns to ledger paper and one indigo ink band.

Contrast: body text on page/card ≥ 7:1; muted text ≥ 4.5:1; in dark mode `.text-primary` is lifted to `#ee8590` for small text. On the crimson field, text is cream (`--rail-foreground`) at full or 85% opacity (≥ 5.6:1).

## Type

- **Anek Latin**, condensed (`font-stretch: 80-82%`), bold to extrabold: headings, the wordmark, small-caps labels (`label-caps`).
- **Mukta Vaani** (Gujarati + Latin) body, **Mukta** for Devanagari. Letter-spacing is removed under `:lang(gu)` because tracking breaks Gujarati conjuncts.
- Scale (px): 12 / 13 / 15 / 17 / 19 / 22 / 28 / 34 / 44 / 56. Tabular numerals everywhere.

## Space and shape

- 4 px base; components use 8 / 12 / 16 / 24 / 32, sections 64 / 96.
- Radius 6 px (`--radius: 0.375rem`). Borders, never shadows.
- Lists are ruled register rows (hairline between rows), not card grids.
- Language chips: a bordered `abbr` with the code (GU / HI / EN), always with the language name as its title.

## Motion

One authored moment per screen, exponential ease-out:
- `line-in` (260 ms) for transcript lines arriving; on the landing hero they arrive in sequence.
- `stamp-land` (420 ms, slight overshoot) when a booking is posted.
- Everything is static under `prefers-reduced-motion: reduce`.

## Focus

`:focus-visible` is a 2 px solid ring in `--ring` (indigo on light, turmeric on dark) with 2 px offset. On the crimson field, controls use a cream outline.

## Landing page (`/`)

1. Crimson hero: wordmark, language switch, GitHub link; headline and two actions (cream "Talk to it in your browser", outlined "Build your own agent"); beside it a ruled register page replaying a sample call that moves Gujarati → Hindi → English and ends with the posted stamp.
2. How it works: three ruled numbered rows, then the phone-number row.
3. Why it is real engineering: a two-column ruled definition list.
4. Architecture: indigo ink band, browser/phone → voice bot → Supabase, with the repo link.
5. Close: one line and the primary action again.

No invented metrics, customers, testimonials, prices or phone numbers.
