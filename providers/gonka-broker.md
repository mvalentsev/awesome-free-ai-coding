---
layout: default
title: 'Gonka Broker free tier: limits, free models, verified 2026-12-07'
description: Monthly inference credit on the Gonka network. Activate the grant by verifying a mobile number by SMS. Free funds are spent first and expire at renewal. Free-only accounts have a lower request rate shown in the dashboard. The catalog charges its per-model rates against the allowance.
permalink: /providers/gonka-broker/
last_modified_at: 2026-12-07
crumb: Gonka Broker
---

{% raw %}

# Gonka Broker free tier

🔌 LLM APIs with free tier · no card · provisional — added on 2026-11-30, a regular row from the first probe it passes on or after 2026-12-14 · **live** — last verified by a probe on 2026-12-07 · [gonkabroker.com](https://gonkabroker.com/free-llm-api/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Monthly inference credit on the Gonka network

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

Advertised minimum at grant-time model prices: 1,000,000 tokens/month per account. renewed on the 1st of each calendar month

Activate the grant by verifying a mobile number by SMS. Free funds are spent first and expire at renewal. Free-only accounts have a lower request rate shown in the dashboard. The catalog charges its per-model rates against the allowance.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://app.gonkabroker.com/terms-of-service), read 2026-11-30).

## What happens to what you send

Training policy not established. In the vendor's words: “We do not store inference prompts, model outputs, or any content of inference requests, as all inference is performed externally by Gonka.ai.” ([source](https://app.gonkabroker.com/privacy-policy)).

## Connect

- Base URL: `https://proxy.gonkabroker.com/v1`
- Key: `GONKA_BROKER_API_KEY` — get one at <https://app.gonkabroker.com/signup>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://proxy.gonkabroker.com`
- Callable ids: `deepseek-ai/DeepSeek-V4-Flash-0731`, `MiniMaxAI/MiniMax-M2.7`, `zai-org/GLM-5.3-Flash`
- Note: Create a dashboard API key after activation. The catalog also includes an embedding model.

Try it from your terminal with your key in `GONKA_BROKER_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://proxy.gonkabroker.com/v1/chat/completions \
  -H "Authorization: Bearer $GONKA_BROKER_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"MiniMaxAI/MiniMax-M2.7","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://gonkabroker.com/free-llm-api/>, anchored on `at least 1M tokens of any model`, `no credit card`
- Source: <https://gonkabroker.com/free-llm-api/>
- Source: <https://docs.gonkabroker.com/guides/billing-and-deposits/>
- Source: <https://docs.gonkabroker.com/reference/limits-and-quotas/>
- Source: <https://docs.gonkabroker.com/reference/supported-models/>
- Source: <https://app.gonkabroker.com/terms-of-service>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-11-30` — Added: Monthly inference credit on the Gonka network

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
