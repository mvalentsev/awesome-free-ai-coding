---
layout: default
title: 'Merkium free tier: limits, free models, verified 2026-12-17'
description: Free OpenAI-compatible API access to Merkium's own listed models. Create a free API key in the Console without a credit card. Space out each request, including follow-ups to tool calls. Honor Retry-After on HTTP 429.
permalink: /providers/merkium/
last_modified_at: 2026-12-20
crumb: Merkium
---

{% raw %}

# Merkium free tier

🔌 LLM APIs with free tier · no card · **live** — last verified by a probe on 2026-12-17 · [merkium.nl](https://www.merkium.nl) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

> ⚠️ **Does not work as published since 2026-12-20.** The model catalog responds, but chat requests returned HTTP 500 on every listed free model. Streaming returned an error event without a reply.

## What you get

Free OpenAI-compatible API access to Merkium's own listed models

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

30 requests/minute; 1 request/rolling 2 seconds per key

Create a free API key in the Console without a credit card. Space out each request, including follow-ups to tool calls. Honor Retry-After on HTTP 429.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://www.merkium.nl/legal), read 2026-12-17).

## What happens to what you send

What you send is not used to train models. In the vendor's words: “Your conversations are never used to train, fine-tune or evaluate Merkium models.” ([source](https://www.merkium.nl/privacy)).

## Connect

- Base URL: `https://chat.merkium.nl/api/v1`
- Key: `MERKIUM_API_KEY` — get one at <https://chat.merkium.nl>
- Callable ids: `charon-1.2`, `charon-1.2-rp`, `neptune-1.1`
- Note: Check `/models` with your key and select an ID marked `is_free` before using `/chat/completions`. The public pricing page lists older IDs.

Try it from your terminal with your key in `MERKIUM_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://chat.merkium.nl/api/v1/chat/completions \
  -H "Authorization: Bearer $MERKIUM_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"charon-1.2","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://www.merkium.nl/docs/models>, anchored on `Charon and Neptune are free.`
- Source: <https://www.merkium.nl/docs/models>
- Source: <https://www.merkium.nl/docs/pricing>
- Source: <https://www.merkium.nl/docs/rate-limits>
- Source: <https://www.merkium.nl/docs/authentication>
- Source: <https://www.merkium.nl/privacy>
- Source: <https://www.merkium.nl/legal>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-20` — Free models changed: dropped ceres-1.0, ceres-1.0-pro, ganymede-1.1, pluto-1.1-flash, pluto-1.1-pro, pluto-1.2-flash, pluto-1.2-pro
- `2026-11-19` — Free models changed: added ceres-1.0, ceres-1.0-pro, ganymede-1.1, pluto-1.1-flash, pluto-1.1-pro, pluto-1.2-flash, pluto-1.2-pro
- `2026-11-05` — Added: Independent model developer with a free OpenAI-compatible API and chat service; current API models have no per-request or per-token charge

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
