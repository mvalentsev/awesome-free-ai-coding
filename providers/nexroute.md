---
layout: default
title: 'NexRoute free tier: limits, free models, verified 2026-12-28'
description: Daily chat API quota with email signup. Linking Telegram triples both daily limits. All keys share the daily allowance for chat and embeddings. Send one request at a time. Once either limit is reached, further calls automatically spend any available balance at the listed rates. With no balance…
permalink: /providers/nexroute/
last_modified_at: 2026-12-31
crumb: NexRoute
---

{% raw %}

# NexRoute free tier

🔌 LLM APIs with free tier · no card · provisional — added on 2026-12-24, a regular row from the first probe it passes on or after 2027-01-07 · **live** — last verified by a probe on 2026-12-28; the probe since has not found that evidence, and 3 misses in a row archive the row · [nexroute.run](https://nexroute.run/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Daily chat API quota with email signup. Linking Telegram triples both daily limits.

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Free tier by email: 10,000 tokens/day per account

Free tier by email: 20 requests/day per account. The quota resets daily at 00:00 UTC

Free models: 1 request/second per key

Telegram bonus: $0.3 once per account (Once per Telegram account)

Paid models before the first top-up: 3 requests/second per key

All keys share the daily allowance for chat and embeddings. Send one request at a time. Once either limit is reached, further calls automatically spend any available balance at the listed rates. With no balance, the API returns `429 free_quota_exceeded`. Check `Retry-After` before trying again. The gateway records usage metadata and forwards prompts to the selected provider, whose retention policy may differ.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://nexroute.run/terms), read 2026-12-24).

## What happens to what you send

Training policy not established. In the vendor's words: “The Service does not use request content to train models and does not pass it to anyone except the provider the request is addressed to.” ([source](https://nexroute.run/privacy)).

## Connect

- Base URL: `https://nexroute.run/v1`
- Key: `NEXROUTE_API_KEY` — get one at <https://nexroute.run/register>
- Callable ids: `granite-4.0-h-micro`
- Note: Create a key in the dashboard. Check the remaining quota before sending requests. For granite-4.0-h-micro, set max_tokens to 512 or less.

Try it from your terminal with your key in `NEXROUTE_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://nexroute.run/v1/chat/completions \
  -H "Authorization: Bearer $NEXROUTE_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"granite-4.0-h-micro","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://nexroute.run/>, anchored on `A permanent free level alongside the trial credit.`, `always free Models granite-4.0-h-micro`, `With Telegram × 3 more tokens and requests`, `Past the quota the free models continue for the balance`, `No balance is credited at sign-up: link Telegram in your dashboard, and $0.30 will land in your balance — one per Telegram account.`, `Without a top-up (Trial) 3 requests per second (RPS)`, `No cards and no subscriptions`; ids checked in <https://nexroute.run/v1/models>
- Source: <https://nexroute.run/register>
- Source: <https://nexroute.run/docs>
- Source: <https://nexroute.run/terms>
- Source: <https://nexroute.run/privacy>
- Source: <https://nexroute.run/api/public/config>
- Source: <https://nexroute.run/v1/models>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-24` — Added: One-time API credit for linking Telegram after email registration.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
