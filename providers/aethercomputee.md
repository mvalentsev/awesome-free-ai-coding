---
layout: default
title: 'AetherComputee free tier: limits, free models, verified 2026-12-07'
description: OpenAI-compatible gateway with a recurring Free token pool for the models included in its base plan. Sign in, create a key and claim the daily allocation in the console. Calls draw from the shared pool, subject to its monthly cap. The catalog publishes separate metered rates. The terms say request…
permalink: /providers/aethercomputee/
last_modified_at: 2026-12-10
crumb: AetherComputee
---

{% raw %}

# AetherComputee free tier

🔌 LLM APIs with free tier · no card · provisional — added on 2026-12-07, a regular row from the first probe it passes on or after 2026-12-21 · **live** — last verified by a probe on 2026-12-07 · [aethercomputee.com](https://aethercomputee.com/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI-compatible gateway with a recurring Free token pool for the models included in its base plan.

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

50,000,000 tokens/month; 30 requests/minute per account

Manual claim: 5,000,000 tokens/day per account

Sign in, create a key and claim the daily allocation in the console. Calls draw from the shared pool, subject to its monthly cap. The catalog publishes separate metered rates. The terms say request payloads and completions are retained "for a rolling 30-day window". The site lists both a Fable-specific request cap and a shared frontier pool. Check your console before using frontier models.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://aethercomputee.com/terms), read 2026-12-07).

## What happens to what you send

Training policy not established. In the vendor's words: “AetherComputee does not use your prompts, code snippets, or completions to train or fine-tune public foundation models.” ([source](https://aethercomputee.com/)).

## Connect

- Base URL: `https://api.aethercomputee.com/v1`
- Key: `AETHERCOMPUTEE_API_KEY` — get one at <https://aethercomputee.com/>
- Callable ids: `deepseek-v4.1-flash`, `glm-5.3-flash`, `gpt-6-luna`, `mimo-2.6-flash`
- Note: Use a console API key for Chat Completions. Check your Free balance in the console before use.

Try it from your terminal with your key in `AETHERCOMPUTEE_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.aethercomputee.com/v1/chat/completions \
  -H "Authorization: Bearer $AETHERCOMPUTEE_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4.1-flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://aethercomputee.com/>, anchored on `with zero credit card required`, `claim daily free tokens`; ids checked in <https://api.aethercomputee.com/v1/models>
- Source: <https://aethercomputee.com/docs>
- Source: <https://aethercomputee.com/privacy>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-07` — Added: OpenAI-compatible gateway with a recurring Free token pool for the models included in its base plan.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
