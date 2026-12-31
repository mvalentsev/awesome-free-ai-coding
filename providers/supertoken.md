---
layout: default
title: 'SuperToken free tier: limits, free models, verified 2026-12-28'
description: Free chat models with a private API key for registered accounts. Sign in with Google or Telegram. Free Models use a daily allowance per account. The separate Free Tier pool is shared across users. Use the access label and quota multiplier in the live list. The ID prefix alone can be misleading…
permalink: /providers/supertoken/
last_modified_at: 2026-12-31
crumb: SuperToken
---

{% raw %}

# SuperToken free tier

🧭 Aggregators (one key, many providers) · no card · provisional — added on 2026-12-25, a regular row from the first probe it passes on or after 2027-01-08 · **live** — last verified by a probe on 2026-12-28; the probe since has not found that evidence, and 3 misses in a row archive the row · [supertoken.id](https://supertoken.id/en/free/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Free chat models with a private API key for registered accounts.

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Sign in with Google or Telegram. Free Models use a daily allowance per account. The separate Free Tier pool is shared across users. Use the access label and quota multiplier in the live list. The ID prefix alone can be misleading. SuperToken records usage counts and says “Request contents are forwarded to the upstream model provider and not kept.” Check upstream policies before sending private code.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://supertoken.id/en/terms/), read 2026-12-31).

## Connect

- Base URL: `https://api.supertoken.id/v1`
- Key: `SUPERTOKEN_API_KEY` — get one at <https://supertoken.id/login>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://api.supertoken.id`
- Callable ids: `supertoken/step-3.5-flash`, `supertoken/step-3.5-flash-2603`, `supertoken/step-3.7-flash`, `supertoken/step-5`
- Note: Create a private key under Dashboard → API keys. Copy the full ID from the Free Models list. A similar name can require prepaid credit.

Try it from your terminal with your key in `SUPERTOKEN_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.supertoken.id/v1/chat/completions \
  -H "Authorization: Bearer $SUPERTOKEN_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"supertoken/step-3.5-flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://supertoken.id/en/free/>, anchored on `The SuperToken free AI API requires a registered account and a private API key from the dashboard`, `Free Models (st/*:FREE) use a per-account daily allowance.`; ids checked in <https://supertoken.id/api/models>
- Source: <https://supertoken.id/en/free/>
- Source: <https://supertoken.id/en/models/>
- Source: <https://supertoken.id/en/docs/>
- Source: <https://supertoken.id/en/about/>
- Source: <https://supertoken.id/en/pricing/>
- Source: <https://supertoken.id/en/privacy/>
- Source: <https://supertoken.id/en/terms/>
- Source: <https://supertoken.id/api/models>
- Source: <https://supertoken.id/api/free>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-25` — Added: Free chat models with a personal API key for Chat Completions and Messages.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
