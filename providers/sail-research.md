---
layout: default
title: 'Sail Research free tier: limits, free models, verified 2026-11-30'
description: Open-weight models for long-running agents — Kimi K3, GLM-5.3, DeepSeek V4 Pro — behind OpenAI- and Anthropic-compatible APIs, with $5 of free credit every month once a payment method is on the account. Attaching a payment method is required for recurring free credit. Credit spends at per-token…
permalink: /providers/sail-research/
last_modified_at: 2026-12-07
crumb: Sail Research
---

{% raw %}

# Sail Research free tier

🔌 LLM APIs with free tier · card required · not offered in Russia, Iran, Syria and 2 more places · **live** — last verified by a probe on 2026-11-30; the 2 probes since have not found that evidence, and 3 misses in a row archive the row · [sailresearch.com](https://www.sailresearch.com) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Open-weight models for long-running agents — Kimi K3, GLM-5.3, DeepSeek V4 Pro — behind OpenAI- and Anthropic-compatible APIs, with $5 of free credit every month once a payment method is on the account

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

$5/month per account

Attaching a payment method is required for recurring free credit. Credit spends at per-token prices that depend on the requested completion window. The vendor states "No strict rate limits" and says request and response data is not used to train models without written consent.

## Where it is offered

Not offered in Russia, Iran, Syria, Cuba and North Korea ([source](https://www.sailresearch.com/terms), read 2026-09-26). That leaves out 2.4% of the developers GitHub counts, beyond the countries under comprehensive US embargo ([Innovation Graph](https://innovationgraph.github.com/), 2026 Q1). In the vendor's words: “access or use the Services in or for the benefit of any embargoed or sanctioned country, region, or person (including Cuba, Iran, North Korea, Syria, the Crimea, Donetsk, and Luhansk regions, and Russia)”.

## What happens to what you send

What you send is not used to train models. In the vendor's words: “We do not use inference request or response data to train, fine-tune, or improve models without your written consent.” ([source](https://docs.sailresearch.com/security)).

## Connect

- Base URL: `https://api.sailresearch.com/v1`
- Key: `SAIL_RESEARCH_API_KEY` — get one at <https://app.sailresearch.com>
- Callable ids: `deepseek-ai/DeepSeek-V4-Flash-0731`, `deepseek-ai/DeepSeek-V4-Pro-0813`, `moonshotai/Kimi-K3`, `zai-org/GLM-5.3`, `zai-org/GLM-5.3-Flash`
- Note: Select an ID from the current models page and confirm availability with authenticated /v1/models. The vendor documents Responses, Chat Completions and Messages APIs. A balanced or flex completion window trades latency for lower token prices; some models are flex-only. The listed examples use the default window.

Try it from your terminal with your key in `SAIL_RESEARCH_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.sailresearch.com/v1/chat/completions \
  -H "Authorization: Bearer $SAIL_RESEARCH_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"moonshotai/Kimi-K3","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://docs.sailresearch.com/pricing>, anchored on `$5/month in free credits when you attach a payment method`
- Source: <https://www.sailresearch.com/>
- Source: <https://docs.sailresearch.com/pricing>
- Source: <https://docs.sailresearch.com/models>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-09-25` — Free models changed: dropped deepseek-v4-flash, deepseek-v4-pro, glm-5.3, glm-5.3-flash, kimi-k3
- `2026-09-21` — Added: Open-weight models for long-running agents — Kimi K3, GLM-5.3, DeepSeek V4 Pro — behind OpenAI- and Anthropic-compatible APIs, with $5 of free credit every month once a payment method is on the account

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
