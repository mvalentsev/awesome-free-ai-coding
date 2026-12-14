---
layout: default
title: 'Pollinations.AI free tier: limits, free models, verified 2026-12-10'
description: Classic OpenAI-compatible text API with an anonymous, rate-limited route. The Classic catalog describes openai-fast as GPT-6 Luna. Its gpt-oss-20b alias currently answers as gpt-6-luna-classic. Classic caps the prompt at 16,000 characters, counting messages and tool definitions. The separate…
permalink: /providers/pollinations/
last_modified_at: 2026-12-14
crumb: Pollinations.AI
---

{% raw %}

# Pollinations.AI free tier

🔌 LLM APIs with free tier · no card · **live** — last verified by a probe on 2026-12-10 · [pollinations.ai](https://pollinations.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Classic OpenAI-compatible text API with an anonymous, rate-limited route.

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Classic anonymous text: Usage allowance: amount not published (period not published); scope not published

The Classic catalog describes openai-fast as GPT-6 Luna. Its gpt-oss-20b alias currently answers as gpt-6-luna-classic. Classic caps the prompt at 16,000 characters, counting messages and tool definitions. The separate current API requires a personal key for generation. Its FAQ says "the blue Free badge and ∞ / $1 mean requests cost nothing" and describes which badges require a positive balance.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://pollinations.ai/legal/TERMS_OF_SERVICE.md), read 2026-09-26).

## Connect

- Base URL: `https://text.pollinations.ai/openai`
- Key: none — the lane is anonymous
- Callable ids: `openai-fast`
- OpenCode: A standard agent turn exceeds the Classic request limit. Short API requests work.

Try it from your terminal — the lane takes no key:

```sh
curl -s https://text.pollinations.ai/openai/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"openai-fast","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://text.pollinations.ai/models>, anchored on `"tier":"anonymous"`, `"name":"openai-fast"`
- Source: <https://text.pollinations.ai/models>
- Source: <https://raw.githubusercontent.com/pollinations/pollinations/HEAD/enter.pollinations.ai/POLLEN_FAQ.md>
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
