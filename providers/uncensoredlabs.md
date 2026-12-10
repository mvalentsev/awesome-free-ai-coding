---
layout: default
title: 'UncensoredLabs free tier: limits, free models, verified 2026-12-10'
description: One-time signup credit for an OpenAI-compatible coding API. Eligible new accounts can sign up with an anonymous account key. Repeat trial claims may require email verification. Requests spend the credit at published model prices. The configured inference provider receives prompts and generates…
permalink: /providers/uncensoredlabs/
last_modified_at: 2026-12-10
crumb: UncensoredLabs
---

{% raw %}

# UncensoredLabs free tier

🎁 Trials (no card when possible) · no card · provisional — added on 2026-12-04, a regular row from the first probe it passes on or after 2026-12-18 · **live** — last verified by a probe on 2026-12-10 · [uncensoredlabs.dev](https://uncensoredlabs.dev/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

One-time signup credit for an OpenAI-compatible coding API

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

Signup trial: $0.1 once per account

Eligible new accounts can sign up with an anonymous account key. Repeat trial claims may require email verification. Requests spend the credit at published model prices. The configured inference provider receives prompts and generates replies.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://uncensoredlabs.dev/terms), read 2026-12-04).

## Connect

- Base URL: `https://uncensoredlabs.dev/v1`
- Key: `UNCENSOREDLABS_API_KEY` — get one at <https://uncensoredlabs.dev/dashboard/keys>
- Callable ids: `deepseek-v4.1-flash-fast`
- Note: Create an application API key in the dashboard. Chat Completions supports tool calls and streaming. The gateway reserves credit before each request.

Try it from your terminal with your key in `UNCENSOREDLABS_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://uncensoredlabs.dev/v1/chat/completions \
  -H "Authorization: Bearer $UNCENSOREDLABS_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4.1-flash-fast","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://uncensoredlabs.dev/terms>, anchored on `New accounts receive a one-time $0.10 usage credit grant.`; ids checked in <https://uncensoredlabs.dev/v1/models>
- Source: <https://uncensoredlabs.dev/docs>
- Source: <https://uncensoredlabs.dev/changelog>
- Source: <https://uncensoredlabs.dev/privacy>
- Source: <https://uncensoredlabs.dev/docs/providers/guide>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-04` — Added: One-time signup credit for an OpenAI-compatible coding API

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
