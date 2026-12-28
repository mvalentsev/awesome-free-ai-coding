---
layout: default
title: 'Reflection API free tier: limits, free models, verified 2026-12-28'
description: Beam on the free public beta. Some organizations must verify a card before using API keys. Check your dashboard for remaining input and output tokens and the next reset. The pricing page and API guide disagree on when the allowance renews and who shares it. Unused tokens expire at reset. Check…
permalink: /providers/reflection/
last_modified_at: 2026-12-28
crumb: Reflection API
---

{% raw %}

# Reflection API free tier

🔌 LLM APIs with free tier · card required · provisional — added on 2026-12-27, a regular row from the first probe it passes on or after 2027-01-10 · **live** — last verified by a probe on 2026-12-28 · [reflection.ai](https://reflection.ai/legal/beta-pricing-information) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Beam on the free public beta. Some organizations must verify a card before using API keys

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Beta pricing: Daily tokens per account (published sources disagree). 12:00 AM Pacific Time

API guide: Daily tokens per organization (published sources disagree). 00:00 UTC

Check your dashboard for remaining input and output tokens and the next reset. The pricing page and API guide disagree on when the allowance renews and who shares it. Unused tokens expire at reset. Check that your project has beta access before using a paid plan. The commercial terms allow training on free requests.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://reflection.ai/legal/commercial-terms-of-service), read 2026-12-27).

## What happens to what you send

What you send may be used to train or improve models. In the vendor's words: “including to train, fine-tune, evaluate, and modify the Reflection Models” ([source](https://reflection.ai/legal/commercial-terms-of-service)).

## Connect

- Base URL: `https://api.reflection.ai/openai/v1`
- Key: `REFLECTION_API_KEY` — get one at <https://platform.reflection.ai/>
- Callable ids: `Beam-1.0-501B-A23B`
- Note: Use a project key. Check that the model appears in your plan before sending code. Follow the coding agent guide for clients that enable hosted web search.

Try it from your terminal with your key in `REFLECTION_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.reflection.ai/openai/v1/chat/completions \
  -H "Authorization: Bearer $REFLECTION_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"Beam-1.0-501B-A23B","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://reflection.ai/legal/beta-pricing-information>, anchored on `During the beta, access is free but subject to daily usage limits`, `Limits apply per account`; model names checked in <https://developers.reflection.ai/models.md>
- Source: <https://developers.reflection.ai/authentication.md>
- Source: <https://developers.reflection.ai/models.md>
- Source: <https://developers.reflection.ai/rate-limits.md>
- Source: <https://reflection.ai/legal/commercial-terms-of-service>
- Source: <https://developers.reflection.ai/coding-agents-quickstart.md>
- Source: <https://developers.reflection.ai/openai-compatibility.md>
- Source: <https://reflection.ai/how-we-keep-our-api-safe>
- Source: <https://reflection.ai/blog/beam-is-available>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-27` — Added: Beam on the free public beta. Some organizations must verify a card before using API keys

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
