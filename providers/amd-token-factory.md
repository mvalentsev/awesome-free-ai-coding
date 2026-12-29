---
layout: default
title: 'AMD Radeon Cloud Token Factory free tier: limits, free models, verified 2026-12-28'
description: 'Free shared model API on AMD Radeon GPUs, with a recurring account-specific daily usage allowance. Free models: deepseek-v4-flash-0731, deepseek-v4.1-flash-1214, gemma-4-31b, glm-5.3-flash, mimo-v2.6-flash, minicpm5-2b and 5 more. China-site AMD AI Developer Program account and API key required…'
permalink: /providers/amd-token-factory/
last_modified_at: 2026-12-29
crumb: AMD Radeon Cloud Token Factory
model_sort: true
---

{% raw %}

# AMD Radeon Cloud Token Factory free tier

🔌 LLM APIs with free tier · no card · **live** — last verified by a probe on 2026-12-28 · [developer.amd.com.cn](https://developer.amd.com.cn/login?source=bjOVsdlfc) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Free shared model API on AMD Radeon GPUs, with a recurring account-specific daily usage allowance

## Free models

<span data-model-sort-inline><span data-model-family="deepseek-v4-flash-0731">`deepseek-v4-flash-0731`</span>, <span data-model-family="deepseek-v4.1-flash-1214">[`deepseek-v4.1-flash-1214`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v4.1-flash-1214/)</span>, <span data-model-family="gemma-4-31b">[`gemma-4-31b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemma-4-31b/)</span>, <span data-model-family="glm-5.3-flash">[`glm-5.3-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-5.3-flash/)</span>, <span data-model-family="mimo-v2.6-flash">[`mimo-v2.6-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/mimo-v2.6-flash/)</span>, <span data-model-family="minicpm5-2b">`minicpm5-2b`</span>, <span data-model-family="minicpm-v-4.7-1b">`minicpm-v-4.7-1b`</span>, <span data-model-family="minicpm-v-4.7-35b-a3b">`minicpm-v-4.7-35b-a3b`</span>, <span data-model-family="qwen3.8-27b">[`qwen3.8-27b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/qwen3.8-27b/)</span>, <span data-model-family="qwen3.8-flash">[`qwen3.8-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/qwen3.8-flash/)</span>, <span data-model-family="qwen4-35b-a3b">[`qwen4-35b-a3b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/qwen4-35b-a3b/)</span></span>

## Limits, in the vendor's words

Shared API usage: Daily points allowance: see your account for values per account. 00:00 Beijing time

Typical gateway limit: 20 requests/minute per account (typical; current limits are returned in response headers)

Typical platform limit: 30 requests/minute; 8 requests at once per key (typical; current limits are returned in response headers)

China-site AMD AI Developer Program account and API key required. Registration asks for name, email and phone, with email or phone verification; some accounts need approval before receiving a key. Points meter shared API usage, carry no monetary value and are separate from GPU-instance credits. All models share the daily cap and rate limits; response headers and the usage endpoint report current allowances. For evaluation, prototyping and development; production workloads and reselling access are prohibited. Prompts and outputs are logged for two days, with longer retention for abuse or legal investigations; metadata is retained longer.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://amd-aim.github.io/radeon-cloud-docs/guides/login/), read 2026-11-18).

## What happens to what you send

What you send is not used to train models. In the vendor's words: “We do not train models on your data” ([source](https://amd-aim.github.io/radeon-cloud-docs/api/terms/)).

## Connect

- Base URL: `https://developer.amd.com.cn/radeon/api/v1`
- Key: `AMD_TOKEN_FACTORY_API_KEY` — get one at <https://developer.amd.com.cn/login?source=bjOVsdlfc>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://developer.amd.com.cn/radeon/api`
- Callable ids: `DeepSeek-V4-Flash`, `DeepSeek-V4.1-Flash`, `Gemma-4-31B-IT`, `GLM-5.3-Flash`, `MiMo-V2.6-Flash`, `MiniCPM5-2B`, `MiniCPM-V-4.7-1B`, `MiniCPM-V-4.7-35B-A3B`, `Qwen3.8-27B`, `Qwen3.8-Flash-Next`, `Qwen4-35B-A3B`, `Hy4.1-flash`, `Muse-Glimmer-1.5-30B`, `ROCm-Handbook-27B`
- Note: Use the listed IDs even when a card title differs. Chat Completions and Messages share the account allowance. For ROCm Handbook, ask in Chinese and include reference text with each question.

Try it from your terminal with your key in `AMD_TOKEN_FACTORY_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://developer.amd.com.cn/radeon/api/v1/chat/completions \
  -H "Authorization: Bearer $AMD_TOKEN_FACTORY_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"MiMo-V2.6-Flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://amd-aim.github.io/radeon-cloud-docs/guides/token-factory/>, anchored on `Token Factory is free, but usage is capped`, `no credits to spend`, `OpenAI-compatible API`, `00:00 Beijing time`
- Source: <https://amd-aim.github.io/radeon-cloud-docs/api/rate-limits/>
- Source: <https://amd-aim.github.io/radeon-cloud-docs/api/usage/>
- Source: <https://amd-aim.github.io/radeon-cloud-docs/api/terms/>
- Source: <https://amd-aim.github.io/radeon-cloud-docs/guides/login/>
- Source: <https://amd-aim.github.io/radeon-cloud-docs/api/messages/>
- Source: <https://amd-aim.github.io/radeon-cloud-docs/models/overview/>
- Source: <https://amd-aim.github.io/radeon-cloud-docs/models/qwen4-35b-a3b/>
- Source: <https://amd-aim.github.io/radeon-cloud-docs/models/hy4-1-flash/>
- Source: <https://amd-aim.github.io/radeon-cloud-docs/models/muse-glimmer-1-5-30b/>
- Source: <https://amd-aim.github.io/radeon-cloud-docs/models/rocm-handbook-27b/>
- Source: <https://developer.amd.com.cn/radeon/api/tokenfactory/model?id=model_gateway%3AMiMo-V2.6-Flash>
- Source: <https://developer.amd.com.cn/radeon/api/tokenfactory/model?id=model_gateway%3ADeepSeek-V4.1-Flash>
- Source: <https://developer.amd.com.cn/radeon/api/tokenfactory/model?id=model_gateway%3ADeepSeek-V4-Flash>
- Source: <https://developer.amd.com.cn/radeon/api/tokenfactory/model?id=model_gateway%3AGLM-5.3-Flash>
- Source: <https://developer.amd.com.cn/radeon/api/tokenfactory/model?id=model_gateway%3AQwen3.8-27B>
- Source: <https://developer.amd.com.cn/radeon/api/tokenfactory/model?id=model_gateway%3AGemma-4-31B-IT>
- Source: <https://developer.amd.com.cn/radeon/api/tokenfactory/model?id=model_gateway%3AMiniCPM-V-4.7-35B-A3B>
- Source: <https://developer.amd.com.cn/radeon/api/tokenfactory/model?id=model_gateway%3AMiniCPM-V-4.7-1B>
- Source: <https://developer.amd.com.cn/radeon/api/tokenfactory/model?id=model_gateway%3AMiniCPM5-2B>
- Source: <https://developer.amd.com.cn/radeon/api/tokenfactory/model?id=model_gateway%3AHy4.1-flash>
- Source: <https://developer.amd.com.cn/radeon/api/tokenfactory/model?id=model_gateway%3AQwen4-35B-A3B>
- Source: <https://developer.amd.com.cn/radeon/api/tokenfactory/model?id=model_gateway%3AQwen3.8-Flash-Next>
- Source: <https://developer.amd.com.cn/radeon/api/tokenfactory/model?id=model_gateway%3AMuse-Glimmer-1.5-30B>
- Source: <https://developer.amd.com.cn/radeon/api/tokenfactory/model?id=model_gateway%3AROCm-Handbook-27B>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-29` — Free models changed: added qwen4-35b-a3b; dropped hy4-flash
- `2026-12-18` — Free models changed: added deepseek-v4.1-flash-1214; dropped deepseek-v4.1-flash-1017
- `2026-12-16` — Free models changed: added hy4-flash, qwen3.8-flash
- `2026-12-02` — Free models changed: added deepseek-v4-flash-0731, deepseek-v4.1-flash-1017, gemma-4-31b, glm-5.3-flash, mimo-v2.6-flash, minicpm-v-4.7-1b, minicpm-v-4.7-35b-a3b, minicpm5-2b, qwen3.8-27b
- `2026-11-18` — Added: Free shared model API on AMD Radeon GPUs, with a recurring account-specific daily usage allowance

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
