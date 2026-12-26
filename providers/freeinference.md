---
layout: default
title: 'FreeInference (Harvard SEAS) free tier: limits, free models, verified 2026-12-24'
description: 'Free access to open models through Harvard SEAS MadSys Lab''s OpenAI-compatible and Anthropic-compatible APIs. Free models: glm-5.3-flash, deepseek-v4-flash, qwen3.6. For adults with a free account. No card required. The allowance depends on usage and system load. Prompts and responses are logged…'
permalink: /providers/freeinference/
last_modified_at: 2026-12-26
crumb: FreeInference (Harvard SEAS)
model_sort: true
---

{% raw %}

# FreeInference (Harvard SEAS) free tier

🔌 LLM APIs with free tier · no card · **live** — last verified by a probe on 2026-12-24 · [freeinference.org](https://freeinference.org) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Free access to open models through Harvard SEAS MadSys Lab's OpenAI-compatible and Anthropic-compatible APIs.

## Free models

<span data-model-sort-inline><span data-model-family="glm-5.3-flash">[`glm-5.3-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-5.3-flash/)</span>, <span data-model-family="deepseek-v4-flash">[`deepseek-v4-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v4-flash/)</span>, <span data-model-family="qwen3.6">[`qwen3.6`](https://mvalentsev.github.io/awesome-free-ai-coding/models/qwen3.6/)</span></span>

## Limits, in the vendor's words

Daily usage allowance: amount varies per account. Renews at 00:00 UTC.

For adults with a free account. No card required. The allowance depends on usage and system load. Prompts and responses are logged for research. Anonymized data may be published.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://freeinference.org/terms), read 2026-09-26).

## Connect

- Base URL: `https://freeinference.org/v1`
- Key: `FREEINFERENCE_API_KEY` — get one at <https://freeinference.org>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://freeinference.org/anthropic`
- Callable ids: `glm-5.3-flash`, `deepseek-v4-flash`, `qwen3.6-35b`, `qwen4-35b-a3b`
- Note: Choose a model marked Free in the documentation and listed by `GET /v1/models` with your key. A key or project restriction can hide a model and return `404 Model not found` for it. Catalog prices measure quota usage.

Try it from your terminal with your key in `FREEINFERENCE_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://freeinference.org/v1/chat/completions \
  -H "Authorization: Bearer $FREEINFERENCE_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"glm-5.3-flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://doc.freeinference.org/models>, anchored on `Models marked Free work for every account`, `FreeInference does not charge you`
- Source: <https://freeinference.org/>
- Source: <https://doc.freeinference.org/models>
- Source: <https://doc.freeinference.org/claude-code.html>
- Source: <https://freeinference.org/terms>
- Source: <https://freeinference.org/v1/models>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-07` — Restored: Harvard SEAS's MadSys Lab serving open models free to every account behind both an OpenAI-shaped and an Anthropic-shaped endpoint, with a documented Claude Code setup
- `2026-12-07` — Archived: 3 failed probes in a row, last passed 2026-11-19
- `2026-10-26` — Free models changed: dropped diffusiongemma, glm-5.1, minimax-m2.5
- `2026-09-24` — Free models changed: added diffusiongemma, minimax-m2.5
- `2026-09-05` — Added: Harvard SEAS's MadSys Lab serving frontier open models — DeepSeek V4 Flash, GLM-5.1, GLM 5.3 Flash, MiniMax M3, Qwen3.6 35B — free to every account behind both an OpenAI-shaped and an Anthropic-shaped endpoint, with a documented Claude Code setup

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
