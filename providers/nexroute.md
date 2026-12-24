---
layout: default
title: 'NexRoute free tier: limits, free models, verified 2026-12-24'
description: One-time API credit for linking Telegram after email registration. Registration alone adds no credit. Check your dashboard balance before sending a request. The service limits signups from the same IP address. Calls spend the balance at each model’s listed rate. The gateway records usage metadata…
permalink: /providers/nexroute/
last_modified_at: 2026-12-24
crumb: NexRoute
---

{% raw %}

# NexRoute free tier

🎁 Trials (no card when possible) · no card · provisional — added on 2026-12-24, a regular row from the first probe it passes on or after 2027-01-07 · **live** — last verified by a probe on 2026-12-24 · [nexroute.run](https://nexroute.run/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

One-time API credit for linking Telegram after email registration.

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

Telegram bonus: $0.3 once per account (Once per Telegram account)

Trial: 3 requests/second per key

Registration alone adds no credit. Check your dashboard balance before sending a request. The service limits signups from the same IP address. Calls spend the balance at each model’s listed rate. The gateway records usage metadata and sends prompts to the selected provider, whose retention policy may differ.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://nexroute.run/terms), read 2026-12-24).

## What happens to what you send

Training policy not established. In the vendor's words: “The Service does not use request content to train models and does not pass it to anyone except the provider the request is addressed to.” ([source](https://nexroute.run/privacy)).

## Connect

- Base URL: `https://nexroute.run/v1`
- Key: `NEXROUTE_API_KEY` — get one at <https://nexroute.run/register>
- Callable ids: `gemma-4-26b-a4b-it`, `gemma-sea-lion-v4-27b-it`, `glm-4.7-flash`, `gpt-oss-120b`, `gpt-oss-20b`, `granite-4.0-h-micro`, `llama-3.3-70b-instruct-fp8-fast`, `llama-4-scout-17b-16e-instruct`, `moondream3.1-9b-a2b`, `phonellm-mini-alpha-2`, `qwen2.5-coder-32b-instruct`, `qwen3.8-27b`
- Note: Create an API key in the dashboard and use it with Chat Completions.

Try it from your terminal with your key in `NEXROUTE_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://nexroute.run/v1/chat/completions \
  -H "Authorization: Bearer $NEXROUTE_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"glm-4.7-flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://nexroute.run/>, anchored on `No balance is credited at sign-up: link Telegram in your dashboard, and $0.30 will land in your balance — one per Telegram account.`, `Without a top-up (Trial) 3 RPS`, `No cards and no subscriptions`; ids checked in <https://nexroute.run/v1/models>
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
