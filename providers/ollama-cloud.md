---
layout: default
title: 'Ollama Cloud free tier: limits, free models, verified 2026-12-31'
description: Cloud models with per-token pricing. A free monthly allowance is unconfirmed. The launch announcement described monthly usage for selected models. Current pricing says “Pay as you go accounts pay for each request with usage credits.” It lists monthly credits for Pro, Max and Team. Running models…
permalink: /providers/ollama-cloud/
last_modified_at: 2026-12-31
crumb: Ollama Cloud
---

{% raw %}

# Ollama Cloud free tier

🔌 LLM APIs with free tier · no card · **live** — last verified by a probe on 2026-12-31 · [ollama.com](https://ollama.com/cloud) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Cloud models with per-token pricing. A free monthly allowance is unconfirmed.

## Free models

The vendor does not identify which models the free offer includes. See Limits for the published conditions.

## Limits, in the vendor's words

Monthly credits per account (published sources disagree)

The launch announcement described monthly usage for selected models. Current pricing says “Pay as you go accounts pay for each request with usage credits.” It lists monthly credits for Pro, Max and Team. Running models locally is free.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://ollama.com/terms), read 2026-09-26).

## What happens to what you send

What you send is not used to train models. In the vendor's words: “Prompt or response data is never logged or trained on. … When Ollama partners with providers, we require no logging, no training, and zero data retention policies in place.” ([source](https://ollama.com/pricing)).

## Connect

- Base URL: `https://ollama.com/v1`
- Key: `OLLAMA_CLOUD_API_KEY` — get one at <https://ollama.com/settings/keys>
- Callable ids: none listed — The catalog does not identify models covered by free usage.
- Note: Check `GET /api/balance` on ollama.com with your key. For credit plans, `included.allowance_usd` covers the full period. `included.balance_usd` is what remains. `purchased.balance_usd` is prepaid. Confirm model coverage before sending prompts.

Check your key from your terminal — with it in `OLLAMA_CLOUD_API_KEY`, the vendor's catalog lists the models it can call:

```sh
curl -s https://ollama.com/v1/models \
  -H "Authorization: Bearer $OLLAMA_CLOUD_API_KEY"
```

## Evidence

- Probe: the page at <https://ollama.com/blog/transparent-pricing>, anchored on `The free plan now includes a small amount of monthly usage for a set of starter models.`; ids checked in <https://ollama.com/v1/models>
- Source: <https://ollama.com/cloud>
- Source: <https://ollama.com/pricing>
- Source: <https://ollama.com/blog/transparent-pricing>
- Source: <https://docs.ollama.com/cloud>
- Source: <https://docs.ollama.com/api/balance>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-08-14` — Free models changed: dropped gpt-oss, minimax-3, nemotron
- `2026-07-20` — Free models changed: added minimax-3, nemotron; dropped qwen3-coder
- `2026-07-19` — Added: Cloud-hosted open models with free usage tier

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
