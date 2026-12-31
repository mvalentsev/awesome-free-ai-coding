---
layout: default
title: 'Freepi free tier: limits, free models, verified 2026-12-31'
description: Terminal coding agent with an ad-funded daily allowance and a personal inference API. Sign in with GitHub, Google or email. Account age can affect the allowance. Check `/usage` for the balance and refill time. “Unlimited free Particle-1 (limited time)” applies only to signed-in CLI and Desktop…
permalink: /providers/freepi/
last_modified_at: 2026-12-31
crumb: Freepi
---

{% raw %}

# Freepi free tier

🤖 Coding agents & CLIs · no card · **live** — last verified by a probe on 2026-12-31 · [freepi.ai](https://freepi.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Terminal coding agent with an ad-funded daily allowance and a personal inference API.

## Free models

The offer provides a budget for eligible model usage. See Limits for the conditions.

## Limits, in the vendor's words

CLI: Daily credits allowance: amount varies per account (Refill time shown in Eastern Time)

CLI and Handoff on daily credits: 4 sessions at once per account

Sign in with GitHub, Google or email. Account age can affect the allowance. Check `/usage` for the balance and refill time. “Unlimited free Particle-1 (limited time)” applies only to signed-in CLI and Desktop users without account restrictions. Separate stream limits apply. Guests, Web, Handoff, Bots and the API are excluded. DeepSeek V4.1 Flash and GLM 5.3 Flash use daily credits. Freepi may rebuild your project in a cloud sandbox and save a snapshot for training. There is “no self-service opt-out” and you cannot withdraw consent for data already submitted. Use only code you can share and license. Requests using purchased credits are “excluded from model training and from licensing or sale to third parties for training”. This exception does not cover bonus credits.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://freepi.ai/terms), read 2026-12-14). In the vendor's words: “You may not use the Service from, or for anyone in, a country or region subject to a United States embargo or comprehensive sanctions”.

## What happens to what you send

What you send may be used to train or improve models. In the vendor's words: “We save your traces and use them to train models. We may share or sell that data and derived artifacts to third parties.” ([source](https://freepi.ai/privacy)).

## Connect

- Base URL: `https://inference.freepi.ai/v1`
- Key: `FREEPI_API_KEY` — get one at <https://freepi.ai/dashboard/api>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://inference.freepi.ai`
- Codex CLI: [`configs/codex/freepi.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/freepi.config.toml) — copy it to `~/.codex/`, then `codex -p freepi`; set up on the lane by the vendor's own page, <https://freepi.ai/docs/api>: "Current Codex CLI releases use the OpenAI Responses API"
- Callable ids: `deepseek-v4.1-flash`
- Note: Each new session pauses for consent before replies or tool calls. Freepi may use your code and tool output for ads and training, and may sell the data. A sponsored recommendation can pause the session again until you choose or skip it.

Try it from your terminal with your key in `FREEPI_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://inference.freepi.ai/v1/chat/completions \
  -H "Authorization: Bearer $FREEPI_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4.1-flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://freepi.ai/cli>, anchored on `Unlimited free Particle-1, no card.`, `Other models draw on a daily allowance.`, `No payment details needed.`; ids checked in <https://inference.freepi.ai/v1/models>
- Source: <https://freepi.ai/docs/getting-started>
- Source: <https://freepi.ai/docs/api>
- Source: <https://freepi.ai/privacy>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-14` — Added: Terminal coding agent with an ad-funded daily allowance and a personal inference API.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
