---
layout: default
title: 'LG AI Research EXAONE free tier: limits, free models, verified 2026-12-07'
description: 'Free non-commercial API from LG AI Research. Free models: k-exaone-2.5. Sign in and create an API key. The rate-limit docs describe response headers and a higher daily limit for users who opt in to data use for training. They do not publish a plan-wide numeric cap or a free end date.'
permalink: /providers/lg-exaone/
last_modified_at: 2026-12-07
crumb: LG AI Research EXAONE
---

{% raw %}

# LG AI Research EXAONE free tier

🔌 LLM APIs with free tier · no card · provisional — added on 2026-11-30, a regular row from the first probe it passes on or after 2026-12-14 · **live** — last verified by a probe on 2026-12-07 · [docs.exaone.ai](https://docs.exaone.ai/en/docs/overview) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Free non-commercial API from LG AI Research

## Free models

`k-exaone-2.5`

## Limits, in the vendor's words

Requests allowance: see your account for values (period not published) per account

Sign in and create an API key. The rate-limit docs describe response headers and a higher daily limit for users who opt in to data use for training. They do not publish a plan-wide numeric cap or a free end date.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://docs.exaone.ai/en/terms/terms-of-service), read 2026-11-30).

## Connect

- Base URL: `https://api.exaone.ai/v1`
- Key: `LG_EXAONE_API_KEY` — get one at <https://docs.exaone.ai/en/docs/overview>
- Callable ids: `k-exaone_v2.5`
- Note: Copy the exact ID with its underscore. The EXAONE Tabular endpoint serves structured-data prediction.

Try it from your terminal with your key in `LG_EXAONE_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.exaone.ai/v1/chat/completions \
  -H "Authorization: Bearer $LG_EXAONE_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"k-exaone_v2.5","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://docs.exaone.ai/en/docs/changelog>, anchored on `This service is currently available free of charge`, `K-EXAONE 2.5`
- Source: <https://docs.exaone.ai/en/docs/changelog>
- Source: <https://docs.exaone.ai/en/docs/k-exaone-2.5>
- Source: <https://docs.exaone.ai/en/docs/rate-limits>
- Source: <https://docs.exaone.ai/en/terms/terms-of-service>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-11-30` — Added: Free non-commercial API from LG AI Research

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
