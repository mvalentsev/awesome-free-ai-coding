---
layout: default
title: 'Experiential Labs free tier: limits, free models, verified 2026-12-23'
description: Open-source AI gateway backed by Y Combinator; its pricing page advertises a recurring Free core-model pool, separate from paid wallet credits. Pricing lists GPT-6 Luna, DeepSeek V4.1 Flash 1017 and Clef in the Free core pool. The DeepSeek Flash Latest card names 1214. Check the version and…
permalink: /providers/experiential-labs/
last_modified_at: 2026-12-24
crumb: Experiential Labs
---

{% raw %}

# Experiential Labs free tier

🧭 Aggregators (one key, many providers) · card required · requires $1 one-time card verification · **live** — last verified by a probe on 2026-12-23; the probe since has not found that evidence, and 3 misses in a row archive the row · [experientiallabs.ai](https://www.experientiallabs.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Open-source AI gateway backed by Y Combinator; its pricing page advertises a recurring Free core-model pool, separate from paid wallet credits

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Free core models: 10 requests/minute; 250,000 input tokens/minute per organization per model

Free core models: 1,000,000 tokens/day per service plan. Daily windows reset at 00:00 UTC

Pricing lists GPT-6 Luna, DeepSeek V4.1 Flash 1017 and Clef in the Free core pool. The DeepSeek Flash Latest card names 1214. Check the version and allowance before use. Clef uses a decision API. Verification can be a temporary hold or a charge credited to your balance. A settled purchase also verifies the organization. Free prompt and response storage cannot be disabled.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://www.experientiallabs.ai/terms), read 2026-09-26).

## Connect

- Base URL: `https://api.experientiallabs.ai/v1`
- Key: `EXPERIENTIAL_LABS_API_KEY` — get one at <https://platform.experientiallabs.ai>
- Callable ids: none listed — The available free-only IDs depend on your organization and active promotions.
- Note: Core requests can spend credits after the free allowance. Use an exact :free ID from your organization’s catalog for a promotion that stops at its limit.

Check your key from your terminal — with it in `EXPERIENTIAL_LABS_API_KEY`, the vendor's catalog lists the models it can call:

```sh
curl -s https://api.experientiallabs.ai/v1/models \
  -H "Authorization: Bearer $EXPERIENTIAL_LABS_API_KEY"
```

## Evidence

- Probe: the page at <https://www.experientiallabs.ai/pricing>, anchored on `tokens/day shared across GPT-6 Luna, DeepSeek V4.1 Flash 1017 and Clef`
- Source: <https://www.experientiallabs.ai/pricing>
- Source: <https://www.experientiallabs.ai/>
- Source: <https://platform.experientiallabs.ai/models>
- Source: <https://platform.experientiallabs.ai/llms.txt>
- Source: <https://api.experientiallabs.ai/api/models/gpt-6-luna>
- Source: <https://api.experientiallabs.ai/api/models/deepseek-v4.1-flash>
- Source: <https://api.experientiallabs.ai/api/models/clef-flash>
- Source: <https://api.experientiallabs.ai/api/models/gpt-6-astra>
- Source: <https://api.experientiallabs.ai/api/models/claude-fable-5.1>
- Source: <https://docs.experientiallabs.ai/kb/free-models>
- Source: <https://docs.experientiallabs.ai/kb/credits-and-billing>
- Source: <https://platform.experientiallabs.ai/models/deepseek-flash-latest>
- Source: <https://api.experientiallabs.ai/api/models/deepseek-v4.1-flash-1214-uncensored>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-10-26` — Restored: Open-source AI gateway backed by Y Combinator with recurring model-specific free quotas after a settled payment, separate from its paid credit wallet
- `2026-10-26` — Archived: delisted on 2026-10-26: no confirmed free chat allowance after the general monthly credit was withdrawn
- `2026-09-21` — Added: An open-source AI gateway backed by Y Combinator — every hosted provider behind one OpenAI-compatible key at the providers' list prices — whose free plan carries 500 credits ($5) a month after a one-time $1 card check

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
