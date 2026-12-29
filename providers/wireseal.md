---
layout: default
title: 'Wireseal free tier: limits, free models, verified 2026-12-29'
description: Shared Kilo Gateway chat and tools. Availability changes frequently. The pool is shared, so its capacity estimates do not guarantee a personal allowance. Use only non-sensitive test code. Other routes may require separate credentials.
permalink: /providers/wireseal/
last_modified_at: 2026-12-29
crumb: Wireseal
---

{% raw %}

# Wireseal free tier

🧭 Aggregators (one key, many providers) · no card · not offered in Iran, Syria, Cuba and 1 more place · provisional — added on 2026-12-29, a regular row from the first probe it passes on or after 2027-01-12 · **live** — last verified by a probe on 2026-12-29 · [wireseal.dev](https://wireseal.dev/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Shared Kilo Gateway chat and tools

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Shared Kilo Gateway pool: Requests allowance: amount not published (period not published) per IP

Availability changes frequently. The pool is shared, so its capacity estimates do not guarantee a personal allowance. Use only non-sensitive test code. Other routes may require separate credentials.

## Where it is offered

Not offered in Iran, Syria, Cuba and North Korea ([source](https://kilo.ai/terms), read 2026-12-29). That leaves out under 0.1% of the developers GitHub counts, beyond the countries under comprehensive US embargo ([Innovation Graph](https://innovationgraph.github.com/), 2026 Q1). In the vendor's words: “including Cuba, Iran, North Korea, Syria, or the Crimea, so-called Donetsk People’s Republic, or so-called Luhansk People’s Republic regions of Ukraine”.

## What happens to what you send

What you send may be used to train or improve models. In the vendor's words: “Non-ZDR / Trains (may archive or train on free traffic)” ([source](https://wireseal.dev/privacy)).

## Connect

- Base URL: `https://api.wireseal.dev/v1`
- Key: `WIRESEAL_API_KEY` — get one at <https://wireseal.dev/keys>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://api.wireseal.dev`
- Codex CLI: [`configs/codex/wireseal.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/wireseal.config.toml) — copy it to `~/.codex/`, then `codex -p wireseal`; set up on the lane by the vendor's own page, <https://wireseal.dev/guides/free-codex-cli-api>: "How to Run Codex CLI Free (OpenAI /v1/responses Gateway)"
- Callable ids: `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`, `nvidia/nemotron-3.5-super-vl:free`
- Note: Sign in for a Wireseal key. These routes need no separate provider key. Allow the non-ZDR pool and check /v1/models with your key before use. The :zdr option excludes this pool. To restrict Chat Completions to Kilo Gateway, send `"provider": {"only": ["kilo-gateway"]}`.

Try it from your terminal with your key in `WIRESEAL_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.wireseal.dev/v1/chat/completions \
  -H "Authorization: Bearer $WIRESEAL_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"nvidia/nemotron-3.5-super-vl:free","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://wireseal.dev/pricing>, anchored on `and zero credit card required.`, `Inference runs on your own connected free-tier quotas or explicit zero-signup pools.`; ids checked in <https://api.wireseal.dev/v1/models>
- Source: <https://wireseal.dev/pricing>
- Source: <https://wireseal.dev/terms>
- Source: <https://wireseal.dev/providers/kilo-gateway>
- Source: <https://wireseal.dev/privacy>
- Source: <https://wireseal.dev/guides/free-claude-code-api>
- Source: <https://wireseal.dev/guides/free-codex-cli-api>
- Source: <https://wireseal.dev/guides/free-opencode-api>
- Source: <https://kilo.ai/terms>
- Source: <https://kilo.ai/docs/gateway/usage-and-billing>
- Source: <https://api.wireseal.dev/v1/models>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-29` — Added: Shared Kilo Gateway chat and tools

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
