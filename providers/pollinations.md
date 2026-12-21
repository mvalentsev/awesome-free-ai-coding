---
layout: default
title: 'Pollinations.AI free tier: limits, free models, verified 2026-12-21'
description: Classic OpenAI-compatible text API with an anonymous, rate-limited route. Classic lists gpt-oss-20b as an alias of openai-fast (GPT-6 Luna). Its API reports one reply per network every 45 seconds and a 16,000-character prompt limit including messages and tool definitions. Follow Retry-After. The…
permalink: /providers/pollinations/
last_modified_at: 2026-12-21
crumb: Pollinations.AI
---

{% raw %}

# Pollinations.AI free tier

🔌 LLM APIs with free tier · no card · **live** — last verified by a probe on 2026-12-21 · [pollinations.ai](https://pollinations.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

> ⚠️ **Does not work as published since [2026-12-18](https://github.com/pollinations/pollinations/issues/23417).** Classic chat requests fail with `Invalid model or alias` for `openai/gpt-6-luna:classic`, even on short prompts. Switching to the gpt-oss-20b alias returns the same error.

## What you get

Classic OpenAI-compatible text API with an anonymous, rate-limited route.

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Classic lists gpt-oss-20b as an alias of openai-fast (GPT-6 Luna). Its API reports one reply per network every 45 seconds and a 16,000-character prompt limit including messages and tool definitions. Follow Retry-After. The separate generation API requires a key. Even models with the Free badge "still require a positive eligible balance".

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://pollinations.ai/legal/TERMS_OF_SERVICE.md), read 2026-09-26).

## Connect

- Base URL: `https://text.pollinations.ai/openai`
- Key: none — the lane is anonymous
- Callable ids: `openai-fast`
- OpenCode: A standard agent turn exceeds the Classic prompt limit.

Try it from your terminal — the lane takes no key:

```sh
curl -s https://text.pollinations.ai/openai/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"openai-fast","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://text.pollinations.ai/models>, anchored on `"tier":"anonymous"`, `"name":"openai-fast"`
- Source: <https://raw.githubusercontent.com/pollinations/pollinations/HEAD/enter.pollinations.ai/HELP.md>
- Source: <https://raw.githubusercontent.com/pollinations/pollinations/HEAD/gen.pollinations.ai/src/docs/authentication.md>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-07` — Restored: Classic OpenAI-compatible text API with an anonymous, rate-limited route.
- `2026-12-07` — Archived: 3 failed probes in a row, last passed 2026-11-26
- `2026-09-25` — Free models changed: added gpt-oss-20b; dropped gpt-oss
- `2026-07-19` — Added: Open GenAI text API, no signup, OpenAI-compatible (POST text.pollinations.ai/openai)

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
