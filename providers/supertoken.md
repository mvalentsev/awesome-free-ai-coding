---
layout: default
title: 'SuperToken free tier: limits, free models, verified 2026-12-28'
description: Free chat models with a personal API key for Chat Completions and Messages. Sign in with Google or Telegram. The public demo shares a daily quota across users. SuperToken does not specify a quota for personal keys. It records usage counts and says “Request contents are forwarded to the upstream…
permalink: /providers/supertoken/
last_modified_at: 2026-12-31
crumb: SuperToken
---

{% raw %}

# SuperToken free tier

🧭 Aggregators (one key, many providers) · no card · provisional — added on 2026-12-25, a regular row from the first probe it passes on or after 2027-01-08 · **live** — last verified by a probe on 2026-12-28; the probe since has not found that evidence, and 3 misses in a row archive the row · [std.ai.id](https://std.ai.id/en/free/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Free chat models with a personal API key for Chat Completions and Messages.

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Sign in with Google or Telegram. The public demo shares a daily quota across users. SuperToken does not specify a quota for personal keys. It records usage counts and says “Request contents are forwarded to the upstream model provider and not kept.” Check upstream policies before sending private code.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://std.ai.id/en/terms/), read 2026-12-25).

## Connect

- Base URL: `https://std.ai.id/v1`
- Key: `SUPERTOKEN_API_KEY` — get one at <https://std.ai.id/login>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://std.ai.id`
- Callable ids: `st/auto`, `st/deepseek-ai/DeepSeek-V4-Flash-0731-free`, `st/deepseek-v4.1-flash-free`, `st/MiniMaxAI/MiniMax-M2.7:FREE`, `st/zai-org/GLM-5.3-Flash:FREE`
- Note: Create a key under Dashboard → API keys. Copy the full ID from a “Registered Free Models” row. Similar IDs can require prepaid credit. The automatic option lets the gateway choose the model.

Try it from your terminal with your key in `SUPERTOKEN_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://std.ai.id/v1/chat/completions \
  -H "Authorization: Bearer $SUPERTOKEN_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"st/deepseek-v4.1-flash-free","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://std.ai.id/en/free/>, anchored on `Free models with your own key`, `Sign in and use an API key from the dashboard for these models.`; model eligibility checked in <https://std.ai.id/en/models/>
- Source: <https://std.ai.id/en/free/>
- Source: <https://std.ai.id/en/models/>
- Source: <https://std.ai.id/en/docs/>
- Source: <https://std.ai.id/en/about/>
- Source: <https://std.ai.id/en/pricing/>
- Source: <https://std.ai.id/en/privacy/>
- Source: <https://std.ai.id/en/terms/>
- Source: <https://std.ai.id/models.json>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-25` — Added: Free chat models with a personal API key for Chat Completions and Messages.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
