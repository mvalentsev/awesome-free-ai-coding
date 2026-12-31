---
layout: default
title: 'BlockRun (free models) free tier: limits, free models, verified 2026-12-28'
description: Keyless OpenAI-compatible chat and tools. Both IP limits apply across all free models. HTTP 429 can mean an IP limit or exhausted capacity. Follow `Retry-After`. On a rerouted request, compare `X-Original-Model` with `X-Served-Model` or `X-Fallback-Model`. Paid models use a separate x402 payment…
permalink: /providers/blockrun/
last_modified_at: 2026-12-31
crumb: BlockRun (free models)
---

{% raw %}

# BlockRun (free models) free tier

🧭 Aggregators (one key, many providers) · no card · **live** — last verified by a probe on 2026-12-28; the probe since has not found that evidence, and 3 misses in a row archive the row · [blockrun.ai](https://blockrun.ai/free) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Keyless OpenAI-compatible chat and tools

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

10 requests/minute; 100 requests/hour per IP

Both IP limits apply across all free models. HTTP 429 can mean an IP limit or exhausted capacity. Follow `Retry-After`. On a rerouted request, compare `X-Original-Model` with `X-Served-Model` or `X-Fallback-Model`. Paid models use a separate x402 payment flow.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://blockrun.ai/terms), read 2026-11-19).

## What happens to what you send

What you send may be used to train or improve models. In the vendor's words: “Free models run on free tiers whose terms may let the host use prompts to improve its service” ([source](https://blockrun.ai/privacy)).

## Connect

- Base URL: `https://blockrun.ai/api/v1`
- Key: none — the lane is anonymous
- Callable ids: `nvidia/nemotron-3-super-120b`
- Note: BlockRun can switch models during a task. Check `model` in each response.

Try it from your terminal — the lane takes no key:

```sh
curl -s https://blockrun.ai/api/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"nvidia/nemotron-3-super-120b","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the models catalog at <https://blockrun.ai/api/v1/models>, each listed family checked for a zero price
- Source: <https://blockrun.ai/docs/api-reference/models>
- Source: <https://blockrun.ai/docs/api-reference/chat-completions>
- Source: <https://blockrun.ai/docs/api-reference/rate-limits>
- Source: <https://blockrun.ai/docs/getting-started/sdk-developers>
- Source: <https://blockrun.ai/faq>
- Source: <https://blockrun.ai/privacy>
- Source: <https://blockrun.ai/terms>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-11-19` — Added: Keyless OpenAI-compatible chat and tools

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
