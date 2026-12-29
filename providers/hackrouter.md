---
layout: default
title: 'hackrouter free tier: limits, free models, verified 2026-12-29'
description: One-time signup credit for a prepaid model API. Each request draws from the same balance at the selected model’s rates. One grant per email address. Promotional credit may expire or be withdrawn. Requests stop when the balance runs out. The gateway keeps request metadata and retains uploaded files…
permalink: /providers/hackrouter/
last_modified_at: 2026-12-29
crumb: hackrouter
---

{% raw %}

# hackrouter free tier

🎁 Trials (no card when possible) · no card · not offered in mainland China · provisional — added on 2026-12-29, a regular row from the first probe it passes on or after 2027-01-12 · **live** — last verified by a probe on 2026-12-29 · [hackrouter.ai](https://hackrouter.ai/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

One-time signup credit for a prepaid model API. Each request draws from the same balance at the selected model’s rates.

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

$1 once per account

Starting tier: 60 requests/minute per account

One grant per email address. Promotional credit may expire or be withdrawn. Requests stop when the balance runs out. The gateway keeps request metadata and retains uploaded files separately. Users must be at least 18.

## Where it is offered

Not offered in mainland China ([source](https://hackrouter.ai/terms), read 2026-12-29). That leaves out 5.9% of the developers GitHub counts, beyond the countries under comprehensive US embargo ([Innovation Graph](https://innovationgraph.github.com/), 2026 Q1).

## What happens to what you send

What you send is not used to train models. In the vendor's words: “They pass through to the model and back, and they are not used to train models.” ([source](https://hackrouter.ai/)).

## Connect

- Base URL: `https://api.hackrouter.ai/v1`
- Key: `HACKROUTER_API_KEY` — get one at <https://hackrouter.ai/docs/quickstart>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://api.hackrouter.ai`
- Codex CLI: [`configs/codex/hackrouter.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/hackrouter.config.toml) — copy it to `~/.codex/`, then `codex -p hackrouter`; set up on the lane by the vendor's own page, <https://hackrouter.ai/docs/codex>: "Run OpenAI's Codex CLI on any hackrouter model"
- Callable ids: `deepseek-v4.1-flash`, `deepseek-v4.1-flash-uncensored`, `glm-5.3-flash`, `glm-5.3-uncensored`, `kimi-k3.1-pro`, `kimi-k3.1-pro-uncensored`, `qwen4-35b-uncensored`
- Note: Create a key in the console and save it when shown. Use a current catalog ID. Server-side web search is unavailable through Messages. Local tools are supported.

Try it from your terminal with your key in `HACKROUTER_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.hackrouter.ai/v1/chat/completions \
  -H "Authorization: Bearer $HACKROUTER_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4.1-flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://hackrouter.ai/>, anchored on `New accounts get $1.00 of free credit to start, once per email address.`, `Top up by card whenever you like.`; ids checked in <https://api.hackrouter.ai/v1/models>
- Source: <https://hackrouter.ai/>
- Source: <https://hackrouter.ai/docs>
- Source: <https://hackrouter.ai/docs/quickstart>
- Source: <https://hackrouter.ai/docs/rate-limits>
- Source: <https://hackrouter.ai/docs/claude-code>
- Source: <https://hackrouter.ai/docs/codex>
- Source: <https://hackrouter.ai/privacy>
- Source: <https://hackrouter.ai/terms>
- Source: <https://api.hackrouter.ai/v1/models>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-29` — Added: One-time signup credit for a prepaid model API. Each request draws from the same balance at the selected model’s rates.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
