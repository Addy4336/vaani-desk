# Graph Report - vaani-desk  (2026-12-22)

## Corpus Check
- 137 files · ~59,221 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 13 file(s) not represented in the graph (top: .toml 6, (none) 4, .example 1)

## Summary
- 1266 nodes · 2625 edges · 73 communities (54 shown, 19 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 113 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `1064fe35`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- test_core.py
- store.py
- main.py
- test_ice.py
- tenants
- react
- test_api.py
- services
- Voice-bot hosting (proposal, 2026-12-17, awaiting the owner's decision)
- run_bot
- sim_caller.py
- env
- app-shell.tsx
- editor.tsx
- proxy.ts
- templates.ts
- lang.py
- cn
- bot.py
- bookings/page.tsx
- test_call_rules.py
- BookingTools
- test_security.py
- app-shell.tsx
- components.json
- config.py
- dependencies
- os
- compilerOptions
- package.json
- DocTitle
- test_providers.py
- KoyalTTSService
- TinyTTSService
- keepalive.yml
- agents-store.ts
- tools.py
- caller_hash
- agents/page.tsx
- phrases.py
- tabs.tsx
- mount
- test_session_cap_holds_while_the_ice_fetch_yields
- gate.py
- webrtc.py
- run_echo
- app/layout.tsx
- voice_id
- Product
- dialog.tsx
- Deploying the web app to Vercel (Hobby, free)
- pytest
- cf
- VaaniDesk design
- scripts
- HourlyLimit
- product-tester.md
- skill-router.md
- Budget log (update after every paid action)
- Production readiness (checked 2026-12-22)
- web/README.md
- web/AGENTS.md
- AGENTS.md
- CLAUDE.md
- web-app.md

## God Nodes (most connected - your core abstractions)
1. `BookingTools` - 40 edges
2. `Editor()` - 37 edges
3. `useT()` - 35 edges
4. `ConfirmGate` - 34 edges
5. `run_bot()` - 33 edges
6. `react` - 32 edges
7. `Button()` - 27 edges
8. `Calls()` - 25 edges
9. `load_tenants()` - 23 edges
10. `next` - 23 edges

## Surprising Connections (you probably didn't know these)
- `Key engineering decisions` --references--> `CallLanguage`  [INFERRED]
  README.md → app/lang.py
- `Code changes` --references--> `ice_servers()`  [INFERRED]
  docs/BOT-HOSTING.md → app/webrtc.py
- `Overview` --references--> `run_bot()`  [INFERRED]
  docs/ARCHITECTURE.md → app/bot.py
- `Call lifecycle (phone)` --references--> `get_free_slots()`  [INFERRED]
  docs/ARCHITECTURE.md → app/bot.py
- `Call lifecycle (phone)` --references--> `tenant_for_number()`  [INFERRED]
  docs/ARCHITECTURE.md → app/config.py

## Import Cycles
- None detected.

## Communities (73 total, 19 thin omitted)

### Community 0 - "test_core.py"
Cohesion: 0.09
Nodes (23): build_system_prompt(), load_tenants(), tenant_for_number(), main(), tenant(), db(), _fake_httpx(), tenants() (+15 more)

### Community 1 - "store.py"
Cohesion: 0.18
Nodes (11): book(), calls_today(), conn(), free_slots(), log_call(), minutes_today(), recent_bookings(), recent_calls() (+3 more)

### Community 2 - "main.py"
Cohesion: 0.08
Nodes (26): plivo_transport(), answer(), api_bookings(), api_calls(), _auth(), _check_env(), current_tenants(), dashboard() (+18 more)

### Community 3 - "test_ice.py"
Cohesion: 0.19
Nodes (12): ice_servers(), _valid_ice(), run(), test_cloudflare_failure_falls_back_to_stun_and_is_not_retried_at_once(), test_cloudflare_failure_waits_30_seconds_before_retrying(), test_concurrent_stale_reads_make_one_cloudflare_call(), both(), test_credentials_come_from_cloudflare_and_are_cached() (+4 more)

### Community 4 - "tenants"
Cohesion: 0.09
Nodes (22): a, q, en, gu, hi, name, price_note, spoken (+14 more)

### Community 5 - "react"
Cohesion: 0.24
Nodes (9): react, choices, LoginForm(), LoginPage(), Input(), InputOTP(), InputOTPGroup(), InputOTPSlot() (+1 more)

### Community 7 - "services"
Cohesion: 0.15
Nodes (12): generateValue, key, sync, value, services, envVars, healthCheckPath, name (+4 more)

### Community 8 - "Voice-bot hosting (proposal, 2026-12-17, awaiting the owner's decision)"
Cohesion: 0.06
Nodes (29): Cheapest tests (all ₹0), Code changes, Done-check, Options (checked December 2026), Proposal, Risks, Sources, Unknowns (+21 more)

### Community 9 - "run_bot"
Cohesion: 0.05
Nodes (22): deliver(), run_bot(), confirm_booking(), get_free_slots(), on_llm_error(), propose_booking(), say_again(), Call lifecycle (phone) (+14 more)

### Community 10 - "sim_caller.py"
Cohesion: 0.08
Nodes (10): main(), main(), on_track(), Tone, Caller, caller_clip(), main(), bot_active() (+2 more)

### Community 11 - "env"
Cohesion: 0.06
Nodes (36): concurrency, cancel-in-progress, group, run, AZURE_SPEECH_KEY, DEEPGRAM_API_KEY, GEMINI_API_KEY, GROQ_API_KEY (+28 more)

### Community 12 - "app-shell.tsx"
Cohesion: 0.12
Nodes (25): lucide-react, Home(), phrases, sample, TryPage(), arch, eng, Landing() (+17 more)

### Community 13 - "editor.tsx"
Cohesion: 0.09
Nodes (25): Editor(), hear(), renameOnBlur(), startCall(), stopPreview(), EditorSkeleton(), Field(), Module() (+17 more)

### Community 14 - "proxy.ts"
Cohesion: 0.06
Nodes (32): vitest, GET(), TestCallProps, botHeaders(), botUrl(), clientIp(), CallError, offerError() (+24 more)

### Community 15 - "templates.ts"
Cohesion: 0.40
Nodes (4): base, blankConfig, Template, templates

### Community 16 - "lang.py"
Cohesion: 0.15
Nodes (10): on_assistant_turn_stopped(), on_user_turn_stopped(), CallLanguage, detect(), is_ack(), mix_summary(), turn_language(), test_gujarati_pronoun_is_not_hindi_evidence() (+2 more)

### Community 17 - "cn"
Cohesion: 0.14
Nodes (6): cn, radix-ui, ScrollArea(), ScrollBar(), cn@^0.5.2, radix-ui@^1.8.4

### Community 18 - "bot.py"
Cohesion: 0.06
Nodes (18): turn_strategies(), HedgedLLMService, _indexed(), _indexed_stream(), _replay(), _until_answer(), _hedged(), _run() (+10 more)

### Community 19 - "bookings/page.tsx"
Cohesion: 0.15
Nodes (21): Bookings(), name(), section(), BookingsPage(), group(), Calls(), CallsPage(), LangChip() (+13 more)

### Community 20 - "test_call_rules.py"
Cohesion: 0.08
Nodes (27): mute_strategies(), AutoHangup, guard(), _chunk(), _loop(), _run(), run(), _say() (+19 more)

### Community 21 - "BookingTools"
Cohesion: 0.17
Nodes (16): ConfirmGate, BookingTools, run(), frozen(), test_a_date_that_does_not_exist_is_refused_not_crashed(), test_a_supabase_timeout_is_not_reported_as_a_taken_slot(), test_confirm_refuses_a_slot_that_passed_while_the_caller_was_deciding(), test_confirm_refuses_when_the_day_rolled_past_midnight_while_the_caller_was_deciding() (+8 more)

### Community 22 - "test_security.py"
Cohesion: 0.10
Nodes (7): _fake_handler_app(), _req(), test_client_ip_header_is_trusted_only_with_the_proxy_secret(), test_failed_offer_after_the_callback_gives_the_slot_back(), test_failed_offer_closes_the_peer_connection_it_opened(), test_good_offer_leaves_its_connection_open_for_the_session(), test_malformed_offer_closes_the_peer_connection_inside_the_real_handler()

### Community 23 - "app-shell.tsx"
Cohesion: 0.19
Nodes (16): AppLayout(), ShellFallback(), AppShell(), Rail(), ThemeToggle(), Button(), buttonVariants, Sheet() (+8 more)

### Community 24 - "components.json"
Cohesion: 0.09
Nodes (21): aliases, components, hooks, lib, ui, utils, iconLibrary, menuAccent (+13 more)

### Community 25 - "config.py"
Cohesion: 0.10
Nodes (9): _build_tenant(), _clean(), digits(), parse_tenants(), supabase_tenants(), Tenant, reply(), test_after_a_failed_refresh_it_waits_a_full_ttl_before_trying_again() (+1 more)

### Community 26 - "dependencies"
Cohesion: 0.09
Nodes (20): input-otp, @pipecat-ai/client-js, @pipecat-ai/small-webrtc-transport, react-dom, shadcn, @supabase/ssr, @supabase/supabase-js, tw-animate-css (+12 more)

### Community 27 - "os"
Cohesion: 0.19
Nodes (12): build_llm(), _groq_kwargs(), llm_vendor(), missing_env(), _override(), preload(), provider(), stt_vendor() (+4 more)

### Community 28 - "compilerOptions"
Cohesion: 0.11
Nodes (18): compilerOptions, allowJs, esModuleInterop, incremental, isolatedModules, jsx, lib, module (+10 more)

### Community 29 - "package.json"
Cohesion: 0.12
Nodes (22): eslint, eslint-config-next, tailwindcss, @tailwindcss/turbopack, @types/node, @types/react, @types/react-dom, typescript (+14 more)

### Community 30 - "DocTitle"
Cohesion: 0.20
Nodes (12): next, Layout(), metadata, Layout(), metadata, Layout(), metadata, Layout() (+4 more)

### Community 31 - "test_providers.py"
Cohesion: 0.19
Nodes (12): build_stt(), build_tts(), _google_credentials(), test_a_typo_in_a_provider_override_is_refused(), test_azure_is_selected_and_reports_missing_env(), test_google_is_selected_with_a_credentials_file(), test_google_without_credentials_is_refused(), test_sarvam_is_the_default() (+4 more)

### Community 32 - "KoyalTTSService"
Cohesion: 0.20
Nodes (7): KoyalTTSService, _collect(), test_koyal_sends_cleaned_text_and_counts_characters(), handler(), test_koyal_speaks_each_reply_in_the_voice_of_its_script(), say(), test_koyal_turns_a_refused_request_into_an_error_frame()

### Community 33 - "TinyTTSService"
Cohesion: 0.11
Nodes (8): available(), _load(), model_dir(), _render(), TinyTTSService, TinyTTSSettings, warm(), test_tiny_tts_speaks_each_reply_with_the_model_of_its_script()

### Community 34 - "keepalive.yml"
Cohesion: 0.12
Nodes (15): SUPABASE_PUBLISHABLE_KEY, SUPABASE_URL, jobs, ping, name, on, schedule, workflow_dispatch (+7 more)

### Community 36 - "agents-store.ts"
Cohesion: 0.24
Nodes (11): NewAgentPage(), create(), slugify(), createAgent(), getAgent(), listAgents(), orgId(), Row (+3 more)

### Community 37 - "tools.py"
Cohesion: 0.09
Nodes (15): is_closing(), sounds_like_goodbye(), dominant(), closing(), honest(), one_question(), _hours(), _is_yes() (+7 more)

### Community 38 - "caller_hash"
Cohesion: 0.27
Nodes (11): check(), Limits, caller_hash(), end_call(), start_call(), test_guard_per_caller_and_daily_cap(), test_anonymous_callers_not_limited_per_caller(), test_caller_hash_is_hmac_and_salt_required() (+3 more)

### Community 39 - "agents/page.tsx"
Cohesion: 0.29
Nodes (7): AgentsPage(), Page(), Page(), DateLine(), PageHeader(), ComingSoon(), Skeleton()

### Community 40 - "phrases.py"
Cohesion: 0.13
Nodes (14): _clock(), confirmed(), _date(), free_times(), no_callback(), not_booked(), _part(), read_back() (+6 more)

### Community 41 - "tabs.tsx"
Cohesion: 0.22
Nodes (6): class-variance-authority, Badge(), badgeVariants, TabsList(), tabsListVariants, class-variance-authority@^0.7.1

### Community 42 - "mount"
Cohesion: 0.20
Nodes (8): client_ip(), mount(), ice(), offer(), on_connection(), session(), say(), too_many()

### Community 44 - "gate.py"
Cohesion: 0.23
Nodes (4): details_hash(), Pending, test_gate_needs_a_caller_turn_after_proposal(), test_gate_new_proposal_invalidates_old_token()

### Community 46 - "run_echo"
Cohesion: 0.18
Nodes (5): _ClosingConnection, Echo, run_echo(), run_web(), _transport()

### Community 47 - "app/layout.tsx"
Cohesion: 0.19
Nodes (10): next-themes, sonner, anek, metadata, mukta, muktaVaani, RootLayout(), Toaster() (+2 more)

### Community 49 - "Product"
Cohesion: 0.17
Nodes (11): Accessibility & Inclusion, Brand Commitments, Capabilities and Constraints, Evidence on Hand, Operating Context, Platform, Positioning, Product (+3 more)

### Community 50 - "dialog.tsx"
Cohesion: 0.22
Nodes (4): DialogContent(), DialogFooter(), DialogOverlay(), DialogPortal()

### Community 51 - "Deploying the web app to Vercel (Hobby, free)"
Cohesion: 0.22
Nodes (8): 1. Before you start, 2. Vercel click-path, 3. Supabase Auth settings, 4. How BOT_URL works, 5. Keepalive (GitHub Actions), 6. Post-deploy smoke checklist, 7. Rollback, Deploying the web app to Vercel (Hobby, free)

### Community 55 - "VaaniDesk design"
Cohesion: 0.25
Nodes (7): Focus, Landing page (`/`), Motion, Palette (light / dark), Space and shape, Type, VaaniDesk design

### Community 60 - "scripts"
Cohesion: 0.33
Nodes (6): scripts, build, dev, lint, start, test

### Community 64 - "product-tester.md"
Cohesion: 0.50
Nodes (3): How to test, Report, Stay unbiased

### Community 65 - "skill-router.md"
Cohesion: 0.50
Nodes (3): How to decide, Input, Output (under 120 words)

### Community 66 - "Budget log (update after every paid action)"
Cohesion: 0.50
Nodes (3): Budget log (update after every paid action), Log, Phone-call cost plan (decided 2026-12-10)

### Community 67 - "Production readiness (checked 2026-12-22)"
Cohesion: 0.50
Nodes (3): In place, Missing before a real business relies on it, Production readiness (checked 2026-12-22)

### Community 70 - "web/README.md"
Cohesion: 0.50
Nodes (3): Deploy on Vercel, Getting Started, Learn More

## Knowledge Gaps
- **19 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `run_bot()` connect `run_bot` to `test_core.py`, `store.py`, `main.py`, `caller_hash`, `sim_caller.py`, `run_echo`, `lang.py`, `bot.py`, `test_call_rules.py`, `BookingTools`, `config.py`, `os`, `test_providers.py`?**
  _High betweenness centrality (0.034) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `useT()` (e.g. with `read()` and `subscribe()`) actually correct?**
  _`useT()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_core.py` be split into smaller, more focused modules?**
  _Cohesion score 0.08739495798319327 - nodes in this community are weakly interconnected._
- **Why does `react` connect `react` to `dropdown-menu.tsx`, `agents/page.tsx`, `tabs.tsx`, `app-shell.tsx`, `editor.tsx`, `proxy.ts`, `cn`, `dialog.tsx`, `bookings/page.tsx`, `table.tsx`, `app-shell.tsx`, `dependencies`, `package.json`, `DocTitle`?**
  _High betweenness centrality (0.021) - this node is a cross-community bridge._
- **Are the 7 inferred relationships involving `run_bot()` (e.g. with `confirm_booking()` and `get_free_slots()`) actually correct?**
  _`run_bot()` has 7 INFERRED edges - model-reasoned connections that need verification._
- **Should `main.py` be split into smaller, more focused modules?**
  _Cohesion score 0.0782608695652174 - nodes in this community are weakly interconnected._
- **Why does `CallLanguage` connect `lang.py` to `test_core.py`, `tools.py`, `Voice-bot hosting (proposal, 2026-12-17, awaiting the owner's decision)`, `run_bot`, `test_call_rules.py`, `config.py`?**
  _High betweenness centrality (0.020) - this node is a cross-community bridge._