---
layout: default
title: 'Regolo AI free tier: limits, free models, verified 2026-12-24'
description: 'EU (Italian) zero-retention inference; a month of full model access on a daily token allowance, no card. Free models: apertus-70b, gemma-4-31b, gpt-oss-20b, gpt-oss-120b, mistral-small-4, qwen3.5-9b and 2 more. The trial covers "All Core Models" and requires no card. "Full access for 30 days, then…'
permalink: /providers/regolo/
last_modified_at: 2026-12-24
crumb: Regolo AI
model_sort: true
---

{% raw %}

# Regolo AI free tier

🎁 Trials (no card when possible) · no card · **live** — last verified by a probe on 2026-12-24 · [regolo.ai](https://regolo.ai/pricing/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

EU (Italian) zero-retention inference; a month of full model access on a daily token allowance, no card

## Free models

<span data-model-sort-inline><span data-model-family="apertus-70b">`apertus-70b`</span>, <span data-model-family="gemma-4-31b">[`gemma-4-31b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemma-4-31b/)</span>, <span data-model-family="gpt-oss-20b">[`gpt-oss-20b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gpt-oss-20b/)</span>, <span data-model-family="gpt-oss-120b">[`gpt-oss-120b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gpt-oss-120b/)</span>, <span data-model-family="mistral-small-4">`mistral-small-4`</span>, <span data-model-family="qwen3.5-9b">[`qwen3.5-9b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/qwen3.5-9b/)</span>, <span data-model-family="qwen3.5-122b-a10b">[`qwen3.5-122b-a10b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/qwen3.5-122b-a10b/)</span>, <span data-model-family="qwen3.8-27b">[`qwen3.8-27b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/qwen3.8-27b/)</span></span>

## Limits, in the vendor's words

30-day trial: 1,000,000 tokens/day per account

The trial covers "All Core Models" and requires no card. "Full access for 30 days, then choose a plan". "Fair usage throttling applies". The daily token allowance ends with the trial.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://regolo.ai/terms-and-conditions/), read 2026-09-26).

## What happens to what you send

What you send is not used to train models. In the vendor's words: “Zero Data Retention means Regolo does not store, log, or retain any of the data you send through our APIs — including prompts, completions, and any attached files. … It is never used for model training, analytics, or any other purpose.” ([source](https://regolo.ai/faq/)).

## Connect

- Base URL: `https://api.regolo.ai/v1`
- Key: `REGOLO_API_KEY` — get one at <https://dashboard.regolo.ai>
- Callable ids: `apertus-70b`, `gemma4-31b`, `gpt-oss-20b`, `gpt-oss-120b`, `mistral-small-4-119b`, `qwen3.5-9b`, `qwen3.5-122b`, `qwen3.8-27b`, `glm5.3`
- Note: GET /v1/models is public and publishes IDs without prices; use pricing for trial eligibility. Brick v1 Beta is a prompt-complexity classifier and is excluded from coding configs.

Try it from your terminal with your key in `REGOLO_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.regolo.ai/v1/chat/completions \
  -H "Authorization: Bearer $REGOLO_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"glm5.3","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://regolo.ai/pricing/>, anchored on `1M tokens per day`, `No credit card required, no commitment`; ids checked in <https://api.regolo.ai/v1/models>
- Source: <https://api.regolo.ai/v1/models>
- Source: <https://docs.regolo.ai/>
- Source: <https://regolo.ai/models-archive/brick-v1-beta/>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-21` — Free models changed: dropped glm-5.2
- `2026-09-27` — Free models changed: added qwen3.5-122b-a10b
- `2026-09-27` — Free models changed: added gemma-4-31b, gpt-oss-20b, mistral-small-4, qwen3.5-9b
- `2026-09-25` — Free models changed: added gpt-oss-120b; dropped gpt-oss
- `2026-09-22` — Free models changed: added glm-5.2; dropped glm-5
- `2026-09-21` — Free models changed: dropped llama-3.3
- `2026-09-17` — Free models changed: added qwen3.8-27b; dropped qwen3.8
- `2026-08-30` — Added: EU (Italian) zero-retention inference; a month of full model access on a daily token allowance, no card

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
