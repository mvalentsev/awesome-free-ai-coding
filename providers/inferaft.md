---
layout: default
title: 'Inferaft free tier: limits, free models, verified 2026-12-29'
description: 'Daily token allowance for coding and chat with Google sign-in, subject to available capacity. Free models: deepseek-v4.1-flash-1214. One account per person. Check eligibility in the console. Input and output count together. The reserved speed option and other models require a plan or prepaid…'
permalink: /providers/inferaft/
last_modified_at: 2026-12-31
crumb: Inferaft
---

{% raw %}

# Inferaft free tier

🔌 LLM APIs with free tier · no card · provisional since 2026-12-29 · **live** — last verified by a probe on 2026-12-29; the probe since has not found that evidence, and 3 misses in a row archive the row · [inferaft.com](https://inferaft.com/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Daily token allowance for coding and chat with Google sign-in, subject to available capacity.

## Free models

[`deepseek-v4.1-flash-1214`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v4.1-flash-1214/) (until 2027-01-08 UTC)

## Limits, in the vendor's words

10,000,000 tokens/day per workspace (Limited to the first 25,000 workspaces, subject to capacity). reset at 00:00 UTC

4,000,000 tokens/rolling 5 hours per workspace

Queued and running combined: 2 requests at once per workspace

One account per person. Check eligibility in the console. Input and output count together. The reserved speed option and other models require a plan or prepaid credit. Request metadata is logged. Keep confidential material out of prompts.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://inferaft.com/terms), read 2026-12-29).

## Connect

- Base URL: `https://inferaft.com/v1`
- Key: `INFERAFT_API_KEY` — get one at <https://inferaft.com/dashboard/keys>
- Codex CLI: [`configs/codex/inferaft.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/inferaft.config.toml) — copy it to `~/.codex/`, then `codex -p inferaft`; set up on the lane by the vendor's own page, <https://inferaft.com/docs/agents/codex.md>: "Codex speaks the Responses API, which Inferaft serves statelessly."
- Callable ids: `deepseek-v4.1-flash`
- `deepseek-v4.1-flash`: free until 2027-01-08 UTC ([conditions](https://inferaft.com/))
- Note: Use the standard model ID for Chat Completions. For Responses, send `store: false`. For Claude Code, follow the vendor setup guide for the `custom/` prefix and API key settings.

Try it from your terminal with your key in `INFERAFT_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://inferaft.com/v1/chat/completions \
  -H "Authorization: Bearer $INFERAFT_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4.1-flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://inferaft.com/>, anchored on `Free every day with Google sign-in:`, `No card needed.`, `Subject to available capacity.`
- Source: <https://inferaft.com/>
- Source: <https://inferaft.com/pricing>
- Source: <https://inferaft.com/docs>
- Source: <https://inferaft.com/llms.txt>
- Source: <https://inferaft.com/models/deepseek-v4.1-flash>
- Source: <https://inferaft.com/docs/agents/codex.md>
- Source: <https://inferaft.com/docs/agents/claude-code.md>
- Source: <https://inferaft.com/privacy>
- Source: <https://inferaft.com/terms>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-29` — Added: Daily token allowance for coding and chat with Google sign-in, subject to available capacity.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
