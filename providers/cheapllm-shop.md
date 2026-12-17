---
layout: default
title: 'cheapllm.shop free tier: limits, free models, verified 2026-12-14'
description: Model API with free Chat Completions and Messages for personal use. Register by email and create an API key. Free requests need no credit. Do not resell or proxy free access. The operator retains request metadata and signed-in chat history.
permalink: /providers/cheapllm-shop/
last_modified_at: 2026-12-17
crumb: cheapllm.shop
---

{% raw %}

# cheapllm.shop free tier

🔌 LLM APIs with free tier · no card · **live** — last verified by a probe on 2026-12-14; the probe since has not found that evidence, and 3 misses in a row archive the row · [cheapllm.shop](https://cheapllm.shop) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Model API with free Chat Completions and Messages for personal use

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Free requests: 4 requests at once per account

Register by email and create an API key. Free requests need no credit. Do not resell or proxy free access. The operator retains request metadata and signed-in chat history.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://cheapllm.shop/terms), read 2026-11-10).

## Connect

- Base URL: `https://cheapllm.shop/v1`
- Key: `CHEAPLLM_SHOP_API_KEY` — get one at <https://cheapllm.shop/signup>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://cheapllm.shop`
- Callable ids: `qwen4-35b-a3b`
- Note: Use the exact Qwen ID for Chat Completions or Messages. DeepSeek requires credit. The free model does not support the native Responses endpoint.

Try it from your terminal with your key in `CHEAPLLM_SHOP_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://cheapllm.shop/v1/chat/completions \
  -H "Authorization: Bearer $CHEAPLLM_SHOP_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen4-35b-a3b","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://cheapllm.shop/docs>, anchored on `qwen4-35b-a3b is free with no hourly limit and needs no credit`; ids checked in <https://cheapllm.shop/v1/models>
- Source: <https://cheapllm.shop/docs>
- Source: <https://cheapllm.shop/integrations>
- Source: <https://cheapllm.shop/terms>
- Source: <https://cheapllm.shop/v1/models>
- Source: <https://cheapllm.shop/privacy>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-17` — Free models changed: dropped deepseek-v4.1-flash-1017
- `2026-11-24` — Free models changed: added deepseek-v4.1-flash-1017
- `2026-11-10` — Added: OpenAI- and Anthropic-compatible model API with free beta access and a permanent hourly Free tier

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
