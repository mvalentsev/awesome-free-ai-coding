---
layout: default
title: 'Modelis free tier: limits, free models, verified 2026-12-30'
description: One-time API credit for new accounts on the direct gateway. Named models draw from the same balance at their token rates. Modelis keeps usage metadata and sends requests to upstream providers under their own policies. Check the price before sending a large context.
permalink: /providers/modelis/
last_modified_at: 2026-12-30
crumb: Modelis
---

{% raw %}

# Modelis free tier

🎁 Trials (no card when possible) · no card · provisional — added on 2026-12-30, a regular row from the first probe it passes on or after 2027-01-13 · **live** — last verified by a probe on 2026-12-30 · [modelishub.com](https://modelishub.com/pricing) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

One-time API credit for new accounts on the direct gateway.

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

$0.2 once per account

Named models draw from the same balance at their token rates. Modelis keeps usage metadata and sends requests to upstream providers under their own policies. Check the price before sending a large context.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://modelishub.com/user-agreement), read 2026-12-30).

## Connect

- Base URL: `https://modelishub.com/v1`
- Key: `MODELIS_API_KEY` — get one at <https://modelishub.com/keys>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://modelishub.com`
- Codex CLI: [`configs/codex/modelis.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/modelis.config.toml) — copy it to `~/.codex/`, then `codex -p modelis`; set up on the lane by the vendor's own page, <https://modelishub.com/llm/guides/codex-cli/>: "the router rewrites only POST /v1/chat/completions, and Codex calls /v1/responses"
- Callable ids: `deepseek-v4-flash`, `deepseek-v4-pro`
- Note: Sign in and create a direct API key. RapidAPI uses a separate key and plan. Use the listed model IDs with Chat Completions, Messages or Responses.

Try it from your terminal with your key in `MODELIS_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://modelishub.com/v1/chat/completions \
  -H "Authorization: Bearer $MODELIS_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4-flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://modelishub.com/pricing>, anchored on `New accounts receive $0.20 of free credit`, `Card payments are not available yet.`
- Source: <https://modelishub.com/pricing>
- Source: <https://modelishub.com/llm/guides/>
- Source: <https://modelishub.com/llm/>
- Source: <https://modelishub.com/llm/deepseek-v4-flash/>
- Source: <https://modelishub.com/llm/deepseek-v4-pro/>
- Source: <https://modelishub.com/llm/guides/cline/>
- Source: <https://modelishub.com/llm/guides/claude-code/>
- Source: <https://modelishub.com/llm/guides/codex-cli/>
- Source: <https://modelishub.com/privacy-policy>
- Source: <https://modelishub.com/user-agreement>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-30` — Added: One-time API credit for new accounts on the direct gateway.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
