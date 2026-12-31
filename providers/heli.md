---
layout: default
title: 'Heli free tier: limits, free models, verified 2026-12-29'
description: OpenAI-compatible API for testing and prototyping after email verification. The free model guide allows a zero balance with verified email. The general terms say zero-balance calls return HTTP 402. Check the free route before funding an account. Models can change without notice. Upstream providers…
permalink: /providers/heli/
last_modified_at: 2026-12-31
crumb: Heli
---

{% raw %}

# Heli free tier

🔌 LLM APIs with free tier · no card · provisional — added on 2026-12-29, a regular row from the first probe it passes on or after 2027-01-12 · **live** — last verified by a probe on 2026-12-29 · [getheli.ru](https://getheli.ru/free) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI-compatible API for testing and prototyping after email verification.

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Before a top-up: 4 requests/minute; 20 requests/day per account

10 requests/minute; 60 requests/day per account (After a top-up)

The free model guide allows a zero balance with verified email. The general terms say zero-balance calls return HTTP 402. Check the free route before funding an account. Models can change without notice. Upstream providers receive request content and may process it abroad.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://getheli.ru/legal/terms), read 2026-12-29).

## Connect

- Base URL: `https://getheli.ru/v1`
- Key: `HELI_API_KEY` — get one at <https://getheli.ru/register>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://getheli.ru`
- Callable ids: `google/gemma-4-26b-a4b-it:free`, `google/gemma-4-31b-it:free`, `liquid/lfm-3-1.7b:free`, `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`, `nvidia/nemotron-3-ultra-550b-a55b:free`, `nvidia/nemotron-3.5-lightning:free`, `nvidia/nemotron-3.5-super-vl:free`, `particle-ai/particle-1:free`, `prime-intellect/intellect-4:free`, `recursive/flint-v1.1:free`, `z-ai/glm-5.3:free`
- Note: Keep the `:free` suffix. Removing it can select a paid model. At peak load, retry later if the API returns HTTP 429.

Try it from your terminal with your key in `HELI_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://getheli.ru/v1/chat/completions \
  -H "Authorization: Bearer $HELI_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"z-ai/glm-5.3:free","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://getheli.ru/free>, anchored on `модели с суффиксом :free можно вызывать с балансом 0 ₽ после подтверждения электронной почты`, `z-ai/glm-5.3:free`, `prime-intellect/intellect-4:free`, `recursive/flint-v1.1:free`, `liquid/lfm-3-1.7b:free`, `particle-ai/particle-1:free`, `nvidia/nemotron-3.5-super-vl:free`, `nvidia/nemotron-3.5-lightning:free`, `nvidia/nemotron-3-ultra-550b-a55b:free`, `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`, `google/gemma-4-26b-a4b-it:free`, `google/gemma-4-31b-it:free`
- Source: <https://getheli.ru/free>
- Source: <https://getheli.ru/docs>
- Source: <https://getheli.ru/legal/privacy>
- Source: <https://getheli.ru/docs/security>
- Source: <https://getheli.ru/legal/terms>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-29` — Added: OpenAI-compatible API for testing and prototyping after email verification.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
