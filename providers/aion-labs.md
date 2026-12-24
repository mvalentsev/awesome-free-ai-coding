---
layout: default
title: 'Aion Labs free tier: limits, free models, verified 2026-12-24'
description: OpenAI-compatible text generation with a daily token allowance shared across the API and browser chat. New accounts activate Free by verifying a card without a charge. One card can activate one account. Aion says “Accounts created before verification became mandatory keep working without a card”…
permalink: /providers/aion-labs/
last_modified_at: 2026-12-24
crumb: Aion Labs
---

{% raw %}

# Aion Labs free tier

🔌 LLM APIs with free tier · card required · **live** — last verified by a probe on 2026-12-24 · [aionlabs.ai](https://www.aionlabs.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI-compatible text generation with a daily token allowance shared across the API and browser chat

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

15 requests/minute; 20,000 tokens/minute; 20,000 tokens/day per account

New accounts activate Free by verifying a card without a charge. One card can activate one account. Aion says “Accounts created before verification became mandatory keep working without a card”. At the daily limit, wait for renewal or switch to prepaid billing. A first top-up also activates the account and switches it to metered use without the daily cap. Aion logs request metadata including IP addresses and token counts.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://www.aionlabs.ai/terms/), read 2026-12-19).

## What happens to what you send

What you send is not used to train models. In the vendor's words: “We do not use your Input or Output to train models and we do not sell them.” ([source](https://www.aionlabs.ai/terms/)).

## Connect

- Base URL: `https://api.aionlabs.ai/v1`
- Key: `AION_LABS_API_KEY` — get one at <https://www.aionlabs.ai/app/api-keys/>
- Callable ids: `aion-labs/aion-2.0`, `aion-labs/aion-3.0`, `aion-labs/aion-3.0-mini`, `aion-labs/aion-3.5`, `aion-labs/aion-3.5-mini`, `aion-labs/aion-rp-llama-3.1-8b`
- Note: Create an API key in the dashboard and send it as a bearer token with the OpenAI Chat Completions format.

Try it from your terminal with your key in `AION_LABS_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.aionlabs.ai/v1/chat/completions \
  -H "Authorization: Bearer $AION_LABS_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"aion-labs/aion-3.5","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://www.aionlabs.ai/pricing/>, anchored on `Try the API and browser chat with 20,000 tokens a day. We verify your card without charging it`, `Your first top-up moves you to prepaid billing`; ids checked in <https://api.aionlabs.ai/v1/models>
- Source: <https://www.aionlabs.ai/pricing/>
- Source: <https://www.aionlabs.ai/docs/>
- Source: <https://www.aionlabs.ai/docs/quickstart/>
- Source: <https://www.aionlabs.ai/docs/rate-limits/>
- Source: <https://api.aionlabs.ai/v1/models>
- Source: <https://www.aionlabs.ai/terms/>
- Source: <https://www.aionlabs.ai/privacy/>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-10-10` — Added: OpenAI-compatible text-model API with a daily credit allowance on its $0 Free tier, no card required

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
