# Harness tasks from the citron review of 21-22 December 2026

Source: "Citron and DevFlow review, 22 December" (https://claude.ai/artifact/MoLGBZLBt2Eu2QKmitXfR6).
Data behind it: /home/arun/aiengine/myCitron/baselines/2026-12-21-review (request log copy, join and analysis scripts).

For the Claude session in VS Code: **verify each item against the current code before changing anything**
(the review was a read of the live data, not of this exact checkout), then implement them in the order below.
The engine side (citron) is being built separately; do not change citron or Arun's model server.

## Rules for every item

- Never make another engine or hosted API worse off. Each change must either help every provider
  (pure reorder, fewer tokens) or be gated per server/provider (settings already kept per server, or
  the harness's own model diagnosis).
- Put behaviour changes behind a switch, as the harness already does for such changes.
- Items 2, 4 and 5 change what the model reads or how long it thinks: they need an A/B on pass rate,
  not only on tokens. Item 3 is a pure reorder and can be judged by drafting's cache share alone.
- Report times in JST.

## Schedule (ranked; gains are in card time on citron)

### 1. Size concurrent runs from the server's slots (6 -> 8 on citron)
- Evidence: 5.2 of 8 slots active on average; both cards full for only 1.4 of 17.5 h; queue waits 1.15 h of 93 request-hours.
- Gain: 10-20% more output per hour (ceiling ~23% at 4 slots per card).
- Do: MAX_CONCURRENT_RUNS is one number today. Derive it from the slots the endpoint reports in /props
  (citron and llama.cpp publish total_slots there); keep hosted APIs on their own rate limit.
- Note: pairs with the engine's eviction work (more runs = more conversations held at once).
  If citron later gets 6-8 decode rows per card, this goes to 10-12 runs.

### 2. Tighter reasoning budget on tool-loop steps
- Evidence: 564 high-effort replies reasoned >4,000 tokens and then only made a tool call <300 tokens:
  4.2M reasoning tokens, 14.5% of all output, 10.9 of 72.4 decode hours. Step budget today: 8,000 of 20,000.
- Gain: a 4,000-token step budget removes ~1.95M tokens (6.7% of output, ~4.5% of card time).
- Do: only for servers the harness diagnosis found to enforce budgets (as today, src/app/models/reasoning_budget.py,
  STEP_SIZED_REASONING_BUDGET). Anthropic takes it as its thinking budget; a server without budgets is sent nothing new.
- Needs an A/B on pass rate.

### 3. Put what differs last in fan-out prompts
- Evidence: drafting names its file at character 179 of a ~17,000-token prompt; 664 drafting requests computed
  10.7M tokens at 4.6% cached, though over half of each prompt's lines are in its sibling's too.
  Acceptance reviews share 82% of lines with a sibling but only 31% as an identical opening.
- Gain: ~7.5M tokens/day (5.4% of computed, ~1.8% of card time); first-token wait on a draft ~8 s -> ~4 s.
- Where: `draft_request` in src/app/graph/drafting.py starts with the file sentence and mixes per-file parts with
  parts every file of the run shares (facts section, naming standard, dependency and release notes).
  Order: shared parts first, then the work order, then the file. Check the acceptance-author prompts the same way.
- Safe for all: a pure reorder; hosted APIs cache identical openings, Anthropic via the existing cache_hints marks.

### 4. Send the workspace listing only when it changed
- Evidence: the note appended to every call averages 1,460 tokens and is new on each of ~6,200 follow-up calls
  (~9M tokens/day, 6.4% of computed). It also makes each follow-up part from the previous prompt before its end.
- Gain: up to 6M tokens (4.5% of computed, ~1.3% of card time) if an unchanged listing becomes one line.
- Where: `WorkspaceDigestMiddleware` in src/app/agents/workspace_digest.py appends the listing and already-read
  lines as a last user message on every call.
- Needs an A/B: the note was added to stop repeated listing calls. Behind a switch.

### 5. Rewrite old messages less often on a server with a large window
- Evidence: 476 follow-up calls (7%) rewrote six or more earlier messages and computed 10.0M tokens (21,000 each).
  Decode speed on citron does not depend on context length (100-107 tok/s from 16K to 64K); the window is
  100,000 while each citron slot holds 170,000.
- Gain: up to 5M tokens (3.5% of computed, ~1% of card time) by doubling the fold step and the window for this server.
- Per-server setting only; hosted per-token APIs keep today's values. Needs an A/B.

### 6. Keep one effort name through a conversation
- Evidence: 62 high->low switches inside one conversation recomputed 2.65M tokens. Calls sent as low already
  carry a 256-token budget, which does the work.
- Gain: 1.9% of computed (~0.6% of card time).
- Only where the server enforces budgets (send the budget, keep the effort name); elsewhere nothing changes.
- Note: the engine is also making low/high keep the same first prompt line; either fix alone is enough,
  so this one is lowest priority of the quick items.

### 7. Shared project memory before role text in review stages (design question, not a quick win)
- Evidence: architecture, milestone, security and advice reviews each open a new conversation on ~55,000 tokens
  of the same documents and code; 60-80% of lines shared, only 18-20% as an identical opening.
  New keys there cost 10.7M tokens and evictions 5.9M.
- Gain: up to 6M tokens (4%), but quality risk; on citron it also needs the same tool list across those stages.
- Propose a design first; don't build without Arun's go-ahead.

## Checked and dropped
- Giving one-call helpers their own cache key: citron already keeps both conversations of a key in most cases
  (50 of 82 returns were served live), and the helpers' prompts are new text either way.
