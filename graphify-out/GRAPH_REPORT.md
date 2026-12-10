# Graph Report - vaani-desk  (2026-12-08)

## Corpus Check
- 15 files · ~4,405 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: (none) 3, .example 1, .ini 1)

## Summary
- 192 nodes · 379 edges · 9 communities
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 17 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- test_core.py
- store.py
- main.py
- bot.py
- tenants
- ConfirmGate
- test_api.py
- services
- VaaniDesk

## God Nodes (most connected - your core abstractions)
1. `run_bot()` - 23 edges
2. `ConfirmGate` - 15 edges
3. `answer()` - 15 edges
4. `BookingTools` - 13 edges
5. `tenants` - 13 edges
6. `Tenant` - 12 edges
7. `load_tenants()` - 12 edges
8. `conn()` - 11 edges
9. `make_token()` - 8 edges
10. `services` - 8 edges

## Surprising Connections (you probably didn't know these)
- `test_bad_default_language_rejected()` --calls--> `load_tenants()`  [EXTRACTED]
  tests/test_core.py → app/config.py
- `test_config_text_is_sanitised()` --calls--> `load_tenants()`  [EXTRACTED]
  tests/test_core.py → app/config.py
- `test_prompt_has_facts_and_safety()` --calls--> `build_system_prompt()`  [EXTRACTED]
  tests/test_core.py → app/config.py
- `run_bot()` --uses--> `Tenant`  [INFERRED]
  app/bot.py → app/config.py
- `build_tts()` --uses--> `Tenant`  [INFERRED]
  app/services.py → app/config.py

## Import Cycles
- None detected.

## Communities (9 total, 0 thin omitted)

### Community 0 - "test_core.py"
Cohesion: 0.10
Nodes (14): build_system_prompt(), _clean(), digits(), load_tenants(), Tenant, tenant_for_number(), detect(), mix_summary() (+6 more)

### Community 1 - "store.py"
Cohesion: 0.12
Nodes (15): details_hash(), Pending, check(), Limits, make_token(), read_token(), book(), caller_hash() (+7 more)

### Community 2 - "main.py"
Cohesion: 0.11
Nodes (17): answer(), api_bookings(), api_calls(), _auth(), dashboard(), health(), _params(), public_base() (+9 more)

### Community 3 - "bot.py"
Cohesion: 0.10
Nodes (4): run_bot(), build_llm(), build_stt(), build_tts()

### Community 4 - "tenants"
Cohesion: 0.10
Nodes (20): a, q, en, gu, hi, name, price_note, tenants (+12 more)

### Community 5 - "ConfirmGate"
Cohesion: 0.29
Nodes (7): ConfirmGate, free_slots(), BookingTools, test_booking_flow_and_double_booking(), test_gate_needs_a_caller_turn_after_proposal(), test_gate_new_proposal_invalidates_old_token(), test_unknown_service_rejected()

### Community 6 - "test_api.py"
Cohesion: 0.18
Nodes (3): client(), test_ws_rejects_bad_token(), test_bad_default_language_rejected()

### Community 7 - "services"
Cohesion: 0.17
Nodes (11): key, sync, value, services, envVars, healthCheckPath, name, plan (+3 more)

### Community 8 - "VaaniDesk"
Cohesion: 0.40
Nodes (4): Run locally, Status (honest), VaaniDesk, What makes it production-shaped

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `run_bot()` connect `bot.py` to `test_core.py`, `store.py`, `main.py`, `ConfirmGate`?**
  _High betweenness centrality (0.096) - this node is a cross-community bridge._
- **Are the 4 inferred relationships involving `run_bot()` (e.g. with `confirm_booking()` and `get_free_slots()`) actually correct?**
  _`run_bot()` has 4 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_core.py` be split into smaller, more focused modules?**
  _Cohesion score 0.10084033613445378 - nodes in this community are weakly interconnected._
- **Why does `answer()` connect `main.py` to `test_core.py`, `store.py`, `bot.py`?**
  _High betweenness centrality (0.042) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `BookingTools` (e.g. with `Tenant` and `ConfirmGate`) actually correct?**
  _`BookingTools` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `store.py` be split into smaller, more focused modules?**
  _Cohesion score 0.12477718360071301 - nodes in this community are weakly interconnected._
- **Why does `ConfirmGate` connect `ConfirmGate` to `test_core.py`, `store.py`, `bot.py`?**
  _High betweenness centrality (0.038) - this node is a cross-community bridge._