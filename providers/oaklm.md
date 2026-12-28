---
layout: default
title: 'OakLM free tier: limits, free models, verified 2026-12-24'
description: One-time API credit for eligible new accounts. Check the prepaid balance before sending a request. OakLM reserves the estimated input at the uncached rate and the maximum output cost before each request. Reasoning counts as output. A request can fail if the balance cannot cover the reservation…
permalink: /providers/oaklm/
last_modified_at: 2026-12-28
crumb: OakLM
---

{% raw %}

# OakLM free tier

🎁 Trials (no card when possible) · no card · provisional — added on 2026-12-23, a regular row from the first probe it passes on or after 2027-01-06 · **live** — last verified by a probe on 2026-12-24; the probe since has not found that evidence, and 3 misses in a row archive the row · [oaklm.com](https://oaklm.com) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

One-time API credit for eligible new accounts. Check the prepaid balance before sending a request.

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

Signup credit: $0.25 once per account (Subject to a daily cap on new grants and about one grant per network per month)

OakLM reserves the estimated input at the uncached rate and the maximum output cost before each request. Reasoning counts as output. A request can fail if the balance cannot cover the reservation. OakLM keeps request metadata.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://oaklm.com/terms), read 2026-12-23).

## What happens to what you send

Training policy not established. In the vendor's words: “Our zero retention commitment covers OakLM only. The provider may process or retain content under its own policies.” ([source](https://oaklm.com/privacy)).

## Connect

- Base URL: `https://api.oaklm.com/v1`
- Key: `OAKLM_API_KEY` — get one at <https://oaklm.com/#login>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://api.oaklm.com`
- Callable ids: `deepseek-flash-4.1-cyber`, `deepseek-v4.1-flash-1214`, `glm-5.3`, `glm-5.3-flash-cyber`, `nemotron-3-super-120b`
- Note: Save the sign-in code when you create the account. It has no email reset. Generate a separate API key in the console. Chat Completions, Responses and Messages accept text and tool calls. Send the full conversation with each request.

Try it from your terminal with your key in `OAKLM_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.oaklm.com/v1/chat/completions \
  -H "Authorization: Bearer $OAKLM_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4.1-flash-1214","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://oaklm.com/pricing>, anchored on `New accounts can start with $0.25 of free credit.`, `No card needed`, `We give each network one free credit about once a month and only a limited number each day, so an account can start without it.`
- Source: <https://oaklm.com/pricing>
- Source: <https://oaklm.com/docs>
- Source: <https://oaklm.com/models>
- Source: <https://oaklm.com/faq>
- Source: <https://oaklm.com/terms>
- Source: <https://oaklm.com/privacy>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-23` — Added: One-time API credit for eligible new accounts. Check the prepaid balance before sending a request.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
