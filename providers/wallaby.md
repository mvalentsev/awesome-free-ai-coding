---
layout: default
title: 'Wallaby free tier: limits, free models, verified 2026-12-24'
description: OpenAI-compatible Kimi API from an Australian open-weight inference gateway, with $0.50 of signup credit and no card or initial payment. One trial per person or organisation, with a verified email and human check. The trial credit does not expire; requests stop when it is exhausted. For optional…
permalink: /providers/wallaby/
last_modified_at: 2026-12-28
crumb: Wallaby
---

{% raw %}

# Wallaby free tier

🎁 Trials (no card when possible) · no card · **live** — last verified by a probe on 2026-12-24; the probe since has not found that evidence, and 3 misses in a row archive the row · [wallabytoken.com](https://wallabytoken.com) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI-compatible Kimi API from an Australian open-weight inference gateway, with $0.50 of signup credit and no card or initial payment

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

Signup trial credit: $0.5 once per account (No card or top-up required)

Trial rate limit: Requests allowance: amount not published (period not published) per account

One trial per person or organisation, with a verified email and human check. The trial credit does not expire; requests stop when it is exhausted. For optional paid use, "an eligible first top-up is $5, then regular top-ups start at $10". Trial access may have lower rate limits or model restrictions; the vendor publishes no numeric trial rate. Wallaby says it does not log or train on prompts, but its privacy policy does not establish the upstream providers' retention or training rules. Users must be at least 18.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://wallabytoken.com/aup), read 2026-10-08).

## Connect

- Base URL: `https://api.wallabytoken.com/v1`
- Key: `WALLABY_API_KEY` — get one at <https://api.wallabytoken.com/register>
- Callable ids: `kimi-k3`, `kimi-k3.1-pro`, `kimi-k3.1-pro-highspeed`
- Note: Create an account, verify your email and create a token under Tokens → Add token. The docs demonstrate trial calls with kimi-k3.1-pro, streaming, tools and structured output. Both K3.1 Pro IDs accept low, high or max reasoning_effort. The catalog requires a key; trial credit is a spending balance.

Try it from your terminal with your key in `WALLABY_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.wallabytoken.com/v1/chat/completions \
  -H "Authorization: Bearer $WALLABY_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"kimi-k3","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://wallabytoken.com/docs>, anchored on `New accounts get $0.50 in trial credit.`
- Source: <https://wallabytoken.com/docs>
- Source: <https://wallabytoken.com/blog/p/kimi-k3-free-trial>
- Source: <https://wallabytoken.com/pricing.json>
- Source: <https://wallabytoken.com/about>
- Source: <https://wallabytoken.com/terms>
- Source: <https://wallabytoken.com/privacy>
- Source: <https://wallabytoken.com/aup>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-10-08` — Added: OpenAI-compatible Kimi K3 API from an Australian open-weight inference gateway, with $0.50 of signup credit and no card or initial payment

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
