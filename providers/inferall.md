---
layout: default
title: 'InferAll free tier: limits, free models, verified 2026-12-31'
description: Open models hosted on NVIDIA NIM with a shared daily allowance and an account API key. The daily allowance is shared across keys and models. Burst and shared-network limits also apply. Starting checkout can interrupt free access. An optional starter purchase becomes spendable credit. The gateway…
permalink: /providers/inferall/
last_modified_at: 2027-01-01
crumb: InferAll
---

{% raw %}

# InferAll free tier

🧭 Aggregators (one key, many providers) · no card · provisional — added on 2026-12-25, a regular row from the first probe it passes on or after 2027-01-08 · **live** — last verified by a probe on 2026-12-31 · [inferall.ai](https://inferall.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Open models hosted on NVIDIA NIM with a shared daily allowance and an account API key.

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Free without payment: 25 requests/day per account. The daily count starts at 00:00 UTC and includes any trial calls made that day.

Chat: 50 requests/day per account (After the $5 starter pack)

The daily allowance is shared across keys and models. Burst and shared-network limits also apply. Starting checkout can interrupt free access. An optional starter purchase becomes spendable credit. The gateway logs metadata and has not confirmed how long request content is retained.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://inferall.ai/security), read 2026-12-25).

## Connect

- Base URL: `https://api.inferall.ai/v1`
- Key: `INFERALL_API_KEY` — get one at <https://inferall.ai/keys>
- Routing header: `X-Inferall-Routing: exact` to prevent model substitution
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://api.inferall.ai`
- Callable ids: `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning`, `nvidia/nemotron-3-ultra-550b-a55b`, `nvidia/nemotron-3.5-lightning-30b-a3b`, `nvidia/nemotron-3.5-super-vl-120b-a12b`, `poolside/laguna-xs-2.1`, `qwen/qwen4-35b-a3b`, `thinkingmachines/inkling-2-mini`, `thinkingmachines/inkling-2-small`, `z-ai/glm-5.3-flash`
- Note: By default the gateway may switch models. The generated configurations disable substitution. If a request fails, retry later or choose another free ID.

Try it from your terminal with your key in `INFERALL_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.inferall.ai/v1/chat/completions \
  -H "Authorization: Bearer $INFERALL_API_KEY" \
  -H 'Content-Type: application/json' \
  -H 'X-Inferall-Routing: exact' \
  -d '{"model":"nvidia/nemotron-3.5-super-vl-120b-a12b","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the models catalog at <https://api.inferall.ai/v1/models>, each listed family checked for its free mark on the vendor's free list at <https://api.inferall.ai/ai/v1/models>
- Source: <https://inferall.ai/pricing>
- Source: <https://inferall.ai/models>
- Source: <https://inferall.ai/docs>
- Source: <https://inferall.ai/docs/rate-limits>
- Source: <https://inferall.ai/docs/opencode>
- Source: <https://inferall.ai/security>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-25` — Added: Open models hosted on NVIDIA NIM with a shared daily allowance and an account API key.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
