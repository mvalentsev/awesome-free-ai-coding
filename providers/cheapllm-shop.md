---
layout: default
title: 'cheapllm.shop free tier: limits, free models, verified 2026-12-07'
description: 'OpenAI- and Anthropic-compatible model API with a permanent Free allowance. Free models: deepseek-v4.1-flash-1017. Email registration and an API key are required. All keys and signed-in chat share the account allowance. Beyond it, paid use draws on purchased priority credit. Free requests are for…'
permalink: /providers/cheapllm-shop/
last_modified_at: 2026-12-11
crumb: cheapllm.shop
---

{% raw %}

# cheapllm.shop free tier

🔌 LLM APIs with free tier · no card · **live** — last verified by a probe on 2026-12-07; the probe since has not found that evidence, and 3 misses in a row archive the row · [cheapllm.shop](https://cheapllm.shop) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI- and Anthropic-compatible model API with a permanent Free allowance

## Free models

[`deepseek-v4.1-flash-1017`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v4.1-flash-1017/)

## Limits, in the vendor's words

Current allowance: 25,000 input tokens/rolling hour; 2,000 output tokens/rolling hour per account per model; for `deepseek-v4.1-flash-1017`

Guaranteed minimum: 5,000 input tokens/rolling hour; 1,000 output tokens/rolling hour per account per model; for `deepseek-v4.1-flash-1017`

Email registration and an API key are required. All keys and signed-in chat share the account allowance. Beyond it, paid use draws on purchased priority credit. Free requests are for personal use and may not be resold or proxied for other users. Busy requests can return 503 with Retry-After. The operator says API prompts and answers are not stored. Request metadata and signed-in chat history are retained.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://cheapllm.shop/terms), read 2026-11-10).

## Connect

- Base URL: `https://cheapllm.shop/v1`
- Key: `CHEAPLLM_SHOP_API_KEY` — get one at <https://cheapllm.shop/signup>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://cheapllm.shop`
- Codex CLI: [`configs/codex/cheapllm-shop.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/cheapllm-shop.config.toml) — copy it to `~/.codex/`, then `codex -p cheapllm-shop`; set up on the lane by the vendor's own page, <https://cheapllm.shop/docs>: "Tools built for the OpenAI Responses API (Codex CLI, recent OpenAI SDK code) can call POST /v1/responses"
- Callable ids: `deepseek-v4.1-flash-1017`, `qwen4-35b-a3b`
- Note: Use the exact model ID with your account key. DeepSeek supports all listed endpoints. Qwen supports Chat Completions and Messages without an hourly token limit. Choose DeepSeek for Responses and Codex CLI. Responses is stateless.

Try it from your terminal with your key in `CHEAPLLM_SHOP_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://cheapllm.shop/v1/chat/completions \
  -H "Authorization: Bearer $CHEAPLLM_SHOP_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4.1-flash-1017","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://cheapllm.shop/docs>, anchored on `permanent free tier`, `per account over a rolling hour`, `qwen4-35b-a3b is free with no hourly limit`; ids checked in <https://cheapllm.shop/v1/models>
- Source: <https://cheapllm.shop/docs>
- Source: <https://cheapllm.shop/integrations>
- Source: <https://cheapllm.shop/terms>
- Source: <https://cheapllm.shop/v1/models>
- Source: <https://cheapllm.shop/privacy>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-11-24` — Free models changed: added deepseek-v4.1-flash-1017
- `2026-11-10` — Added: OpenAI- and Anthropic-compatible model API with free beta access and a permanent hourly Free tier

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
