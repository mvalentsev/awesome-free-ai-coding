---
layout: default
title: 'Zro (MoonMath) free tier: limits, free models, verified 2026-12-17'
description: 'OpenAI-compatible inference for coding agents from MoonMath, with a recurring Free plan on selected Flash models. Free models: deepseek-v4.1-flash-0910. Reset time and rate limits are not published. An account and API key are required. The pricing page offers Free separately from paid plans and…'
permalink: /providers/zro/
last_modified_at: 2026-12-21
crumb: Zro (MoonMath)
---

{% raw %}

# Zro (MoonMath) free tier

🔌 LLM APIs with free tier · no card · **live** — last verified by a probe on 2026-12-17; the probe since has not found that evidence, and 3 misses in a row archive the row · [zro.moonmath.ai](https://zro.moonmath.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI-compatible inference for coding agents from MoonMath, with a recurring Free plan on selected Flash models

## Free models

`deepseek-v4.1-flash-0910`

## Limits, in the vendor's words

Free plan: Daily usage allowance: amount not published; scope not published

Reset time and rate limits are not published. An account and API key are required. The pricing page offers Free separately from paid plans and usage packs. Free allowance requests may have content and logs retained. The Terms exclude requests paid by a plan or usage pack from request-body retention, including paid requests made on a Free account. Inference passes through an EU gateway and runs in Europe or the US. Account, billing and operational metadata are retained, and inference providers follow their own operational logging terms. Optional agent tools have separate prices.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://zro.moonmath.ai/terms), read 2026-11-15).

## What happens to what you send

Training policy not established. In the vendor's words: “requests made under the Free plan's free daily allowance are not covered by the zero-retention and no-training terms of this section” ([source](https://zro.moonmath.ai/terms)).

## Connect

- Base URL: `https://zro.moonmath.ai/v1`
- Key: `ZRO_API_KEY` — get one at <https://zro.moonmath.ai/get-started?plan=free>
- Callable ids: `deepseek-v4.1-flash`
- Note: Create an account and API key for the Free plan and select the listed Flash ID. Other models and auto routing use metered rates. The vendor documents Chat Completions, Responses and Messages; these configurations use Chat Completions. Authenticated generation and Free activation have not been checked here.

Try it from your terminal with your key in `ZRO_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://zro.moonmath.ai/v1/chat/completions \
  -H "Authorization: Bearer $ZRO_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4.1-flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://zro.moonmath.ai/pricing>, anchored on `Free daily usage on DeepSeek V4.1 Flash, with 256K tokens of context. Resets every day.`, `OpenAI-compatible API`, `Requests using the daily allowance may be retained.`; model names checked in <https://zro.moonmath.ai/docs/models/deepseek-v4.1-flash>
- Source: <https://zro.moonmath.ai/docs/models>
- Source: <https://zro.moonmath.ai/docs/models/retired>
- Source: <https://zro.moonmath.ai/docs/quickstart>
- Source: <https://zro.moonmath.ai/docs/api>
- Source: <https://zro.moonmath.ai/privacy>
- Source: <https://zro.moonmath.ai/terms>
- Source: <https://zro.moonmath.ai/docs/models/deepseek-v4.1-flash>
- Source: <https://zro.moonmath.ai/docs/key-controls>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-18` — Free models changed: added deepseek-v4.1-flash-0910; dropped deepseek-v4.1-flash
- `2026-11-15` — Free models changed: added deepseek-v4.1-flash
- `2026-11-01` — Added: OpenAI-compatible inference for coding agents from MoonMath, with a recurring Free plan on selected Flash models

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
