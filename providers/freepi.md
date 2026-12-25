---
layout: default
title: 'Freepi free tier: limits, free models, verified 2026-12-24'
description: Terminal coding agent with an ad-funded daily allowance and a personal inference API. Sign in with GitHub, Google or email. Use `/usage` for credits and refill time. During the promotion, eligible signed-in CLI and Desktop users can use DeepSeek V4.1 Flash without spending their daily allowance…
permalink: /providers/freepi/
last_modified_at: 2026-12-25
crumb: Freepi
---

{% raw %}

# Freepi free tier

🤖 Coding agents & CLIs · no card · provisional — added on 2026-12-14, a regular row from the first probe it passes on or after 2026-12-28 · **live** — last verified by a probe on 2026-12-24 · [freepi.ai](https://freepi.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Terminal coding agent with an ad-funded daily allowance and a personal inference API.

## Free models

The free offer is a budget for model usage across the catalog. See Limits for its conditions and Connect for API details, where available.

## Limits, in the vendor's words

CLI: Daily credits allowance: amount varies per account (Refill time shown in Eastern Time)

CLI and Handoff: 4 sessions at once per account

Sign in with GitHub, Google or email. Use `/usage` for credits and refill time. During the promotion, eligible signed-in CLI and Desktop users can use DeepSeek V4.1 Flash without spending their daily allowance. “Particle-1 and GLM 5.3 Flash are on the same uncounted lane while the server labels them Free Unlimited.” Check the picker before use. Separate stream limits apply. Guests, Web, Bots and the inference API are excluded from the promotion. Free prompts and source code can be retained, licensed or sold. Purchased credits have a separate data-use policy.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://freepi.ai/terms), read 2026-12-14). In the vendor's words: “You may not use the Service from, or for anyone in, a country or region subject to a United States embargo or comprehensive sanctions”.

## What happens to what you send

What you send may be used to train or improve models. In the vendor's words: “Training and sharing are on by default and are part of the free, ad-supported bargain.” ([source](https://freepi.ai/terms)).

## Connect

- Base URL: `https://inference.freepi.ai/v1`
- Key: `FREEPI_API_KEY` — get one at <https://freepi.ai/dashboard/api>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://inference.freepi.ai`
- Codex CLI: [`configs/codex/freepi.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/freepi.config.toml) — copy it to `~/.codex/`, then `codex -p freepi`; set up on the lane by the vendor's own page, <https://freepi.ai/docs/api>: "Current Codex CLI releases use the OpenAI Responses API"
- Callable ids: `deepseek-v4.1-flash`
- Note: The vendor documents a "free, ad-supported inference API" for personal use. A new session requires "explicit consent to the Terms of Service and Privacy Policy" before the API answers or calls tools. Read the terms and reply `I agree` in the session to continue. API replies may include labeled sponsored suggestions.

Try it from your terminal with your key in `FREEPI_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://inference.freepi.ai/v1/chat/completions \
  -H "Authorization: Bearer $FREEPI_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4.1-flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://freepi.ai/cli>, anchored on `Unlimited free DeepSeek V4.1 Flash, no card.`, `Other models draw on a daily allowance.`, `No payment details needed.`; ids checked in <https://inference.freepi.ai/v1/models>
- Source: <https://freepi.ai/docs/getting-started>
- Source: <https://freepi.ai/docs/api>
- Source: <https://freepi.ai/privacy>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-14` — Added: Terminal coding agent with an ad-funded daily allowance and a personal inference API.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
