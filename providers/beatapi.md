---
layout: default
title: 'BeatAPI (free models) free tier: limits, free models, verified 2026-12-31'
description: 'A no-top-up API for free text-model variants. Free models: deepseek-v4.1-flash, glm-5.3-flash. Only successful calls count. Free requests have a separate counter, but reaching the ordinary account limit can also block them. On HTTP 429, wait for `Retry-After`. The paid versions have different…'
permalink: /providers/beatapi/
last_modified_at: 2026-12-31
crumb: BeatAPI (free models)
model_sort: true
---

{% raw %}

# BeatAPI (free models) free tier

🧭 Aggregators (one key, many providers) · no card · **live** — last verified by a probe on 2026-12-31 · [beatapi.io](https://beatapi.io) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

A no-top-up API for free text-model variants

## Free models

<span data-model-sort-inline><span data-model-family="deepseek-v4.1-flash">[`deepseek-v4.1-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v4.1-flash/)</span>, <span data-model-family="glm-5.3-flash">[`glm-5.3-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-5.3-flash/)</span></span>

## Limits, in the vendor's words

1 request/minute per account (before the first top-up)

10 requests/minute per account (after any top-up)

Possible daily cap: Daily requests allowance: amount not published per account

Only successful calls count. Free requests have a separate counter, but reaching the ordinary account limit can also block them. On HTTP 429, wait for `Retry-After`. The paid versions have different limits and can incur charges.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://beatapi.io/terms-of-service), read 2026-11-08).

## Connect

- Base URL: `https://direct.beatapi.io/v1`
- Key: `BEATAPI_API_KEY` — get one at <https://beatapi.io/dashboard/apikeys>
- Callable ids: `deepseek-v4.1-flash-free`, `glm-5.3-flash-free`, `hy4.1-flash-free`, `kimi-k3.2-flash-free`
- Note: Use Chat Completions with a key in the default `auto` group, even at zero balance. Keep the `-free` suffix. Hunyuan and Kimi use part of the output budget for reasoning. BeatAPI recommends setting `max_tokens` to “2000 or more” for those models.

Try it from your terminal with your key in `BEATAPI_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://direct.beatapi.io/v1/chat/completions \
  -H "Authorization: Bearer $BEATAPI_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"glm-5.3-flash-free","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://docs.beatapi.io/free-models>, anchored on `A zero balance is fine, and so is an account that has never topped up`, `glm-5.3-flash-free`, `deepseek-v4.1-flash-free`, `hy4.1-flash-free`, `kimi-k3.2-flash-free`; ids checked in <https://api.beatapi.io/v1/text/models>
- Source: <https://beatapi.io/pricing>
- Source: <https://beatapi.io/terms-of-service>
- Source: <https://docs.beatapi.io/free-models>
- Source: <https://docs.beatapi.io/faq/account-billing>
- Source: <https://docs.beatapi.io/text-api>
- Source: <https://api.beatapi.io/v1/free-tier>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-26` — Free models changed: dropped hy4-flash
- `2026-12-03` — Free models changed: added hy4-flash
- `2026-11-22` — Free models changed: added deepseek-v4.1-flash, glm-5.3-flash
- `2026-11-08` — Added: A no-top-up API for free text-model variants

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
