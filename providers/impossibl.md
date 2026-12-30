---
layout: default
title: 'Impossibl free tier: limits, free models, verified 2026-12-28'
description: An OpenAI-compatible gateway with limited starting credit for accounts created through the API. Check the returned balance before making a request. Daily and per-address limits can leave a new account with no credit. Until someone claims the account or buys credits, only GPT-4o mini is available…
permalink: /providers/impossibl/
last_modified_at: 2026-12-30
crumb: Impossibl
---

{% raw %}

# Impossibl free tier

🎁 Trials (no card when possible) · no card · **live** — last verified by a probe on 2026-12-28 · [impossibl.com](https://impossibl.com) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

An OpenAI-compatible gateway with limited starting credit for accounts created through the API.

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

Starting credit: Up to $0.05 once per account

Check the returned balance before making a request. Daily and per-address limits can leave a new account with no credit. Until someone claims the account or buys credits, only GPT-4o mini is available. Some models still require a purchase after a claim. The email verification bonus depends on an eligible first card top-up. Optional top-ups start “from $5, plus a fixed 5% platform fee” before tax. The gateway may log prompts and responses for debugging.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://impossibl.com/terms), read 2026-09-26).

## What happens to what you send

Training policy not established. In the vendor's words: “by default, requests can go to providers that are not verified to exclude them from training” ([source](https://api.impossibl.com/auth.md)).

## Connect

- Base URL: `https://api.impossibl.com/v1`
- Key: `IMPOSSIBL_API_KEY` — get one at <https://impossibl.com/dashboard>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://api.impossibl.com`
- Callable ids: `openai/gpt-4o-mini`
- Note: Run function tools locally. Gateway tools, web search and personal provider keys are unavailable before a claim or purchase. For Claude Code, set ANTHROPIC_BASE_URL to the gateway root and clear ANTHROPIC_API_KEY to use the bearer token.

Try it from your terminal with your key in `IMPOSSIBL_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.impossibl.com/v1/chat/completions \
  -H "Authorization: Bearer $IMPOSSIBL_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"openai/gpt-4o-mini","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://impossibl.com/docs/api-reference/create-a-funded-account-agent-onboarding.md>, anchored on `The account starts with up to $0.05`, `runs openai/gpt-4o-mini only, until a person claims it or credits are bought`, `Past that an account starts at $0.`; ids checked in <https://api.impossibl.com/v1/models>
- Source: <https://impossibl.com/docs/api-reference/create-a-funded-account-agent-onboarding.md>
- Source: <https://impossibl.com/llms.txt>
- Source: <https://api.impossibl.com/auth.md>
- Source: <https://impossibl.com/docs/billing>
- Source: <https://impossibl.com/docs/integrations>
- Source: <https://impossibl.com/privacy>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-09-17` — Added: Prepaid gateway at provider list prices over 128 models, Claude, GPT, Gemini, DeepSeek and GLM among them, whose keyless sign-up funds an account with $0.05 and adds $1 once a person claims it by email — no card

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
