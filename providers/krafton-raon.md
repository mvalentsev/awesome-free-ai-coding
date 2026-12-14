---
layout: default
title: 'KRAFTON Raon free tier: limits, free models, verified 2026-12-10'
description: 'KRAFTON''s free text generation API preview. Free models: raon-1-mini. Create a key in the Raon console after signing in with a supported account. The preview end date is unpublished. The console''s Capacity page also shows input and output token limits.'
permalink: /providers/krafton-raon/
last_modified_at: 2026-12-14
crumb: KRAFTON Raon
---

{% raw %}

# KRAFTON Raon free tier

🔌 LLM APIs with free tier · no card · provisional — added on 2026-11-30, a regular row from the first probe it passes on or after 2026-12-14 · **live** — last verified by a probe on 2026-12-10 · [raon.krafton.ai](https://raon.krafton.ai/en/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

KRAFTON's free text generation API preview

## Free models

`raon-1-mini`

## Limits, in the vendor's words

Per-minute requests allowance: see your account for values per organization

Create a key in the Raon console after signing in with a supported account. The preview end date is unpublished. The console's Capacity page also shows input and output token limits.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://raon.krafton.ai/en/terms), read 2026-11-30).

## What happens to what you send

What you send may be used to train or improve models. In the vendor's words: “For Free Use, Krafton may pseudonymize inputs and outputs and use them for AI model research and development, training and improvement, service quality improvement, and new service development.” ([source](https://raon.krafton.ai/en/terms)).

## Connect

- Base URL: `https://raon-api.krafton.ai/v1`
- Key: `KRAFTON_RAON_API_KEY` — get one at <https://raon-console.krafton.ai/>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://raon-api.krafton.ai`
- Codex CLI: [`configs/codex/krafton-raon.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/krafton-raon.config.toml) — copy it to `~/.codex/`, then `codex -p krafton-raon`; set up on the lane by the vendor's own page, <https://raon.krafton.ai/en/docs/codex>: "Run Codex on Raon with a separate profile and command, keeping your own Codex setup."
- Callable ids: `raon-1-mini`
- Note: The API supports Chat Completions, Responses and Messages.

Try it from your terminal with your key in `KRAFTON_RAON_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://raon-api.krafton.ai/v1/chat/completions \
  -H "Authorization: Bearer $KRAFTON_RAON_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"raon-1-mini","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://raon.krafton.ai/en/docs>, anchored on `The model is free for a limited time`, `raon-1-mini`; model names checked in <https://raon.krafton.ai/en/docs/models>
- Source: <https://raon.krafton.ai/en/docs/usage>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-14` — Free models changed: added raon-1-mini
- `2026-11-30` — Added: KRAFTON's free text generation API preview

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
