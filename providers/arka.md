---
layout: default
title: 'Arka API free tier: limits, free models, verified 2026-12-28'
description: One-time token grant for the BuildItOmi API and playground. No top-up required. Input and output share the grant. “The balance and the free tokens do not expire while your account is open.” A request that exceeds the remaining grant can spend your prepaid balance. If funds are insufficient, the…
permalink: /providers/arka/
last_modified_at: 2026-12-28
crumb: Arka API
---

{% raw %}

# Arka API free tier

🎁 Trials (no card when possible) · no card · provisional — added on 2026-12-26, a regular row from the first probe it passes on or after 2027-01-09 · **live** — last verified by a probe on 2026-12-28 · [arka.builditomi.com](https://arka.builditomi.com) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

One-time token grant for the BuildItOmi API and playground. No top-up required.

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

1,000,000 tokens once per account

Input and output share the grant. “The balance and the free tokens do not expire while your account is open.” A request that exceeds the remaining grant can spend your prepaid balance. If funds are insufficient, the API returns `429 insufficient_quota`. BuildItOmi keeps token counts, timestamps, model names and account details for billing.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://builditomi.com/terms), read 2026-12-26).

## What happens to what you send

What you send is not used to train models. In the vendor's words: “We do not train any AI model on your requests, on the answers or on what you save, and no outside AI company receives them.” ([source](https://help.builditomi.com/articles/what-we-keep-and-never-keep)).

## Connect

- Base URL: `https://api.builditomi.com/v1`
- Key: `ARKA_API_KEY` — get one at <https://arka.builditomi.com/keys>
- Callable ids: `arka-1.2-max`
- Note: Sign up with Google or an email link. Copy the key when it appears and send it as a Bearer token. Use Chat Completions for streaming and tool calls. Set `max_tokens` to limit the amount reserved for output.

Try it from your terminal with your key in `ARKA_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.builditomi.com/v1/chat/completions \
  -H "Authorization: Bearer $ARKA_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"arka-1.2-max","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://arka.builditomi.com/llms.txt>, anchored on `Every account gets 1,000,000 tokens once (input plus output)`, `No card needed`, `arka-1.2-max`
- Source: <https://arka.builditomi.com/llms.txt>
- Source: <https://arka.builditomi.com/pricing>
- Source: <https://arka.builditomi.com/docs>
- Source: <https://help.builditomi.com/articles/get-started-with-arka-api>
- Source: <https://auth.builditomi.com/signup>
- Source: <https://builditomi.com/privacy>
- Source: <https://builditomi.com/terms>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-26` — Added: One-time token grant for the BuildItOmi API and playground. No top-up required.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
