---
layout: default
title: 'Standard Compute free tier: limits, free models, verified 2026-12-21'
description: One-time trial for eligible accounts on a model gateway supporting OpenAI Chat Completions and Anthropic Messages. A finite platform-compute trial, not a recurring budget or fixed token count. No card is required, but eligibility and availability are discretionary; contact support if activation…
permalink: /providers/standardcompute/
last_modified_at: 2026-12-21
crumb: Standard Compute
---

{% raw %}

# Standard Compute free tier

🎁 Trials (no card when possible) · no card · **live** — last verified by a probe on 2026-12-21 · [standardcompute.com](https://standardcompute.com) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

One-time trial for eligible accounts on a model gateway supporting OpenAI Chat Completions and Anthropic Messages

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

Platform compute: $0.25 once per account

A finite platform-compute trial, not a recurring budget or fixed token count. No card is required, but eligibility and availability are discretionary; contact support if activation offers no grant. No expiry or per-token conversion is published. The vendor recommends a small connection test and warns that a longer coding comparison may need paid allowance.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://standardcompute.com/free-trial), read 2026-09-26).

## What happens to what you send

Training policy not established. In the vendor's words: “Standard Compute does not use your prompts or outputs to train models. The Regions & privacy page shows whether no-training and zero data retention enforcement are active for your keys. When active, both are required for upstream routing.” ([source](https://standardcompute.com)).

## Connect

- Base URL: `https://api.stdcmpt.com/v1`
- Key: `STANDARDCOMPUTE_API_KEY` — get one at <https://standardcompute.com/signup>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://api.stdcmpt.com`
- Callable ids: `anthropic/claude-standardcompute`, `StandardCompute`
- Note: Use the same key with both protocols. Claude Code uses the Anthropic base without /v1. Check Regions & privacy for the routing rules on your key before sending code.

Try it from your terminal with your key in `STANDARDCOMPUTE_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.stdcmpt.com/v1/chat/completions \
  -H "Authorization: Bearer $STANDARDCOMPUTE_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"anthropic/claude-standardcompute","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://standardcompute.com/free-trial>, anchored on `$0.25 of trial compute`, `no card required`
- Source: <https://standardcompute.com/free-trial>
- Source: <https://standardcompute.com/pricing>
- Source: <https://standardcompute.com/integrations/claude-code>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-09-07` — Added: A one-time $0.25 of smart-routed compute on a flat-rate agent gateway, no card — a real key on both wires, OpenAI-compatible Chat Completions and an Anthropic Messages base Claude Code takes as it is

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
