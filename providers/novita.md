---
layout: default
title: 'Novita AI free tier: limits, free models, verified 2026-11-16'
description: OpenAI-compatible inference API with a documented voucher for first-time users. Check for the voucher in Billing and Payments before making requests with your API key. Novita does not state when the voucher expires.
permalink: /providers/novita/
last_modified_at: 2026-12-09
crumb: Novita AI
---

{% raw %}

# Novita AI free tier

🎁 Trials (no card when possible) · no card · **live** — last verified by a probe on 2026-11-16; the 2 probes since have not found that evidence, and 3 misses in a row archive the row · [novita.ai](https://novita.ai/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI-compatible inference API with a documented voucher for first-time users

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

New-user voucher: One-time credits allowance: amount not published per account

Check for the voucher in Billing and Payments before making requests with your API key. Novita does not state when the voucher expires.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://novita.ai/legal/terms-of-service), read 2026-12-09).

## Connect

- Base URL: `https://api.novita.ai/openai/v1`
- Key: `NOVITA_API_KEY` — get one at <https://novita.ai/settings/key-management>
- Callable ids: none listed — Novita does not publish which model IDs the voucher covers.

Check your key from your terminal — with it in `NOVITA_API_KEY`, the vendor's catalog lists the models it can call:

```sh
curl -s https://api.novita.ai/openai/v1/models \
  -H "Authorization: Bearer $NOVITA_API_KEY"
```

## Evidence

- Probe: the page at <https://docs.novita.ai/guides/LLM-FAQ>, anchored on `New User Voucher: Available to first-time registered users`; ids checked in <https://api.novita.ai/openai/v1/models>
- Source: <https://novita.ai/pricing>
- Source: <https://docs.novita.ai/guides/quickstart>
- Source: <https://docs.novita.ai/guides/faq>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-09` — Free models changed: dropped apodex-1.1-mini
- `2026-11-09` — Free models changed: added apodex-1.1-mini
- `2026-10-26` — Restored: Inference cloud with a zero-priced chat model through an OpenAI-compatible API, including tool calling and structured output
- `2026-08-14` — Delisted
- `2026-07-19` — Added: Inference cloud for 200+ open models; selected models priced Free plus a small signup trial credit

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
