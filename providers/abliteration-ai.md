---
layout: default
title: 'abliteration.ai free tier: limits, free models, verified 2026-12-24'
description: OpenAI- and Anthropic-compatible API for uncensored reasoning models, with possible promotional credit for eligible new accounts. A free account can explore the console without a card. The vendor gives no public eligibility criteria for promotional credit. API usage outside the credit requires a…
permalink: /providers/abliteration-ai/
last_modified_at: 2026-12-24
crumb: abliteration.ai
---

{% raw %}

# abliteration.ai free tier

🎁 Trials (no card when possible) · no card · **live** — last verified by a probe on 2026-12-24 · [abliteration.ai](https://abliteration.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI- and Anthropic-compatible API for uncensored reasoning models, with possible promotional credit for eligible new accounts

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

Introductory promotional credit: One-time credits allowance: amount not published per account

A free account can explore the console without a card. The vendor gives no public eligibility criteria for promotional credit. API usage outside the credit requires a prepaid balance or plan. The models stream, call tools and think before answering by default.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://abliteration.ai/terms-of-service), read 2026-09-26).

## What happens to what you send

What you send is not used to train models. In the vendor's words: “Prompts, completions, and images are processed in memory and never stored by default. They are never used to train or fine-tune any model.” ([source](https://abliteration.ai/data-handling)).

## Connect

- Base URL: `https://api.abliteration.ai/v1`
- Key: `ABLITERATION_AI_API_KEY` — get one at <https://abliteration.ai/console>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://api.abliteration.ai`
- Codex CLI: [`configs/codex/abliteration-ai.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/abliteration-ai.config.toml) — copy it to `~/.codex/`, then `codex -p abliteration-ai`; set up on the lane by the vendor's own page, <https://docs.abliteration.ai/integrations/codex>: "Connect the Codex CLI to Abliteration and use arlen-1 for coding tasks."
- Callable ids: `abliterated-model`, `abliterated-model-large`, `abliterated-model-large-flash`, `abliterated-model-large-flash-v2`, `abliterated-model-large-v2`, `arlen-1`
- Note: Use a Global project key for arlen-1 and both Flash versions. Use the model list for your project to check availability and output limits. The Large models without Flash are text-only. The original Large model is deprecated. Chat Completions, Responses and Messages are supported.

Try it from your terminal with your key in `ABLITERATION_AI_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.abliteration.ai/v1/chat/completions \
  -H "Authorization: Bearer $ABLITERATION_AI_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"abliterated-model-large-flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://abliteration.ai/pricing>, anchored on `Eligible new accounts may receive introductory promotional credit to try the playground or API`
- Source: <https://abliteration.ai/pricing>
- Source: <https://docs.abliteration.ai/models.md>
- Source: <https://docs.abliteration.ai/pricing.md>
- Source: <https://docs.abliteration.ai/api-reference/credits/get-the-credit-balance-for-the-api-keys-organization.md>
- Source: <https://docs.abliteration.ai/integrations/claude-code.md>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-09-17` — Added: OpenAI- and Anthropic-compatible API for three uncensored reasoning models, the large one derived from GLM-5.3, that opens with a one-credit free preview and no card

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
