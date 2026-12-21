---
layout: default
title: 'FreeAI.com free tier: limits, free models, verified 2026-12-21'
description: OpenAI-compatible Chat Completions with automatic routing across available free models. Sign in with a Cheaper Inference account and create a FreeAI token. "You can create a FreeAI token without adding a card or making a deposit." "FreeAI has no per-minute or daily request limits." Capacity…
permalink: /providers/freeai/
last_modified_at: 2026-12-21
crumb: FreeAI.com
---

{% raw %}

# FreeAI.com free tier

🧭 Aggregators (one key, many providers) · no card · provisional — added on 2026-12-21, a regular row from the first probe it passes on or after 2027-01-04 · **live** — last verified by a probe on 2026-12-21 · [freeai.com](https://www.freeai.com/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI-compatible Chat Completions with automatic routing across available free models.

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Sign in with a Cheaper Inference account and create a FreeAI token. "You can create a FreeAI token without adding a card or making a deposit." "FreeAI has no per-minute or daily request limits." Capacity varies. Follow Retry-After on HTTP 429. The anonymous sample accepts only fixed questions and has a separate daily cap.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://www.freeai.com/privacy), read 2026-12-21).

## What happens to what you send

What you send may be used to train or improve models. In the vendor's words: “Some free providers may train on what they receive, and the models page says which.” ([source](https://www.freeai.com/privacy)).

## Connect

- Base URL: `https://www.freeai.com/api/v1`
- Key: `FREEAI_API_KEY` — get one at <https://www.freeai.com/settings/api>
- Callable ids: `auto/chat:free`, `auto/coding:free`, `auto/reasoning:free`
- Note: Use Chat Completions. Each request can reach a different model, even with a named ID. Check `model` in the response. A forced tool call needs a compatible model.

Try it from your terminal with your key in `FREEAI_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://www.freeai.com/api/v1/chat/completions \
  -H "Authorization: Bearer $FREEAI_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"auto/coding:free","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://www.freeai.com/docs>, anchored on `FreeAI.com charges $0 for input and $0 for output on all three Auto routes.`, `auto/coding:free`, `auto/chat:free`, `auto/reasoning:free`
- Source: <https://www.freeai.com/free-ai-api>
- Source: <https://www.freeai.com/integrations/opencode>
- Source: <https://www.freeai.com/models>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-21` — Added: OpenAI-compatible Chat Completions with automatic routing across available free models.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
