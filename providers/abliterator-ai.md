---
layout: default
title: 'Abliterator.ai free tier: limits, free models, verified 2026-12-12'
description: One-time inference credit for eligible new Google sign-ups, with Chat Completions and Messages endpoints. The credit “expires 24 hours after it is granted.” The provider issues “a limited number each day.” Email-code registration creates an account without the credit. Confirm the credit in Account…
permalink: /providers/abliterator-ai/
last_modified_at: 2026-12-12
crumb: Abliterator.ai
---

{% raw %}

# Abliterator.ai free tier

🎁 Trials (no card when possible) · no card · provisional — added on 2026-12-12, a regular row from the first probe it passes on or after 2026-12-26 · **live** — last verified by a probe on 2026-12-12 · [abliterator.ai](https://abliterator.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

One-time inference credit for eligible new Google sign-ups, with Chat Completions and Messages endpoints.

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

$5 once per person

The credit “expires 24 hours after it is granted.” The provider issues “a limited number each day.” Email-code registration creates an account without the credit. Confirm the credit in Account before using the API. Requests use the model’s listed token prices.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://abliterator.ai/terms), read 2026-12-12).

## What happens to what you send

What you send is not used to train models. In the vendor's words: “We do not train models on your Input or Output.” ([source](https://abliterator.ai/terms)).

## Connect

- Base URL: `https://abliterator.ai/v1`
- Key: `ABLITERATOR_AI_API_KEY` — get one at <https://abliterator.ai/keys>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://abliterator.ai`
- Callable ids: `deepseek-v4.1-flash-abliterated`, `kimi-k3.1-pro-abliterated`

Try it from your terminal with your key in `ABLITERATOR_AI_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://abliterator.ai/v1/chat/completions \
  -H "Authorization: Bearer $ABLITERATOR_AI_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4.1-flash-abliterated","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://abliterator.ai/keys>, anchored on `Sign up with Google to get the welcome credit`; ids checked in <https://abliterator.ai/v1/models>
- Source: <https://abliterator.ai/free-uncensored-llm-api>
- Source: <https://abliterator.ai/docs/usage-and-billing>
- Source: <https://abliterator.ai/uncensored-model-for-claude-code>
- Source: <https://abliterator.ai/privacy>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-12` — Added: One-time inference credit for eligible new Google sign-ups, with Chat Completions and Messages endpoints.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
