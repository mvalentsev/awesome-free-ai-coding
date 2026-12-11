---
layout: default
title: 'Logfare (Standard models) free tier: limits, free models, verified 2026-12-10'
description: 'Free OpenAI-compatible model gateway operated by Solexsis Research LLC, with a Standard tier and optional data-consent tiers. Free models: deepseek-v4.1-flash. One account per person; Discord verification and continued server membership are required. New-account limits apply for the first 24…'
permalink: /providers/logfare/
last_modified_at: 2026-12-11
crumb: Logfare (Standard models)
---

{% raw %}

# Logfare (Standard models) free tier

🧭 Aggregators (one key, many providers) · no card · **live** — last verified by a probe on 2026-12-10 · [logfare.ai](https://logfare.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Free OpenAI-compatible model gateway operated by Solexsis Research LLC, with a Standard tier and optional data-consent tiers

## Free models

[`deepseek-v4.1-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v4.1-flash/)

## Limits, in the vendor's words

Regular account: 2,500 requests/day; 3 requests at once per account

Premium account: 5,000 requests/day; 6 requests at once per account

Pro account: 10,000 requests/day; 12 requests at once per account

New account: 500 requests/day; 1 request at once per account

Shared network / IP: 40,000 requests/day per IP (a window bypasses the network counter when the account's own allowance is higher or unlimited)

One account per person; Discord verification and continued server membership are required. New-account limits apply for the first 24 hours. Account limits are shared across models, keys and apps; minute/hour, network and provider caps also apply. Models marked request-limit exempt bypass request allowances, while concurrency and provider caps still apply. Automation is allowed. Honor Retry-After on 429/503. Standard traffic is logged for internal evaluation, with an evaluation opt-out. Optional Premium requires training consent; Pro additionally requires data-sale consent. Raw prompts reach changing upstream providers under their own policies. The privacy policy says API keys are stored in plain text, while current docs describe fingerprints only. “To have your account and logs deleted, now or after the shutdown, email support@logfare.ai with your username.”

The vendor announced a shutdown on 2026-12-17.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://logfare.ai/tos), read 2026-11-11).

## What happens to what you send

What you send may be used to train or improve models. In the vendor's words: “If — and only if — you opt in at /consent, your post-scrub request and response content may also be used to train and fine-tune the models we operate.” ([source](https://logfare.ai/privacy)).

## Connect

- Base URL: `https://logfare.ai/v1`
- Key: `LOGFARE_API_KEY` — get one at <https://logfare.ai/register>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://logfare.ai`
- Callable ids: `deepseek-v4.1-flash`, `amazon/ergo-1.0`, `qwen-3.8-27b`
- Note: Register, link Discord and keep server membership. The listed IDs have an active Standard route with tools. Chat and streaming use /chat/completions. Messages use /v1/messages. Premium and Pro require separate data consents.

Try it from your terminal with your key in `LOGFARE_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://logfare.ai/v1/chat/completions \
  -H "Authorization: Bearer $LOGFARE_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4.1-flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://logfare.ai/docs>, anchored on `There are three tiers, and every one is free`, `New accounts use the new-account budget for their first 24 hours`; ids and model names checked in <https://logfare.ai/v1/models>
- Source: <https://logfare.ai/>
- Source: <https://logfare.ai/docs>
- Source: <https://logfare.ai/v1/models>
- Source: <https://logfare.ai/tos>
- Source: <https://logfare.ai/privacy>
- Source: <https://logfare.ai/register>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-11` — Free models changed: added deepseek-v4.1-flash
- `2026-11-11` — Added: Free OpenAI-compatible model gateway operated by Solexsis Research LLC, with a Standard tier and optional data-consent tiers

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
