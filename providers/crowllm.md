---
layout: default
title: 'CrowLLM (free models) free tier: limits, free models, verified 2026-12-24'
description: 'Free OpenAI-compatible Chat Completions with an account API key. Free models: nemotron-3.5-super-vl-120b-a12b, glm-4.6v-flash, laguna-xs-2.1, nemotron-3-ultra, nemotron-3-ultra-550b-a55b-uncensored, nemotron-3.5-bolt-e4b and 7 more. The Free account queues requests with a low request ceiling and…'
permalink: /providers/crowllm/
last_modified_at: 2026-12-25
crumb: CrowLLM (free models)
model_sort: true
---

{% raw %}

# CrowLLM (free models) free tier

🧭 Aggregators (one key, many providers) · no card · **live** — last verified by a probe on 2026-12-24 · [crowllm.com](https://crowllm.com) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Free OpenAI-compatible Chat Completions with an account API key

## Free models

<span data-model-sort-inline><span data-model-family="nemotron-3.5-super-vl-120b-a12b">[`nemotron-3.5-super-vl-120b-a12b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/nemotron-3.5-super-vl-120b-a12b/)</span>, <span data-model-family="glm-4.6v-flash">[`glm-4.6v-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-4.6v-flash/)</span>, <span data-model-family="laguna-xs-2.1">[`laguna-xs-2.1`](https://mvalentsev.github.io/awesome-free-ai-coding/models/laguna-xs-2.1/)</span>, <span data-model-family="nemotron-3-ultra">[`nemotron-3-ultra`](https://mvalentsev.github.io/awesome-free-ai-coding/models/nemotron-3-ultra/)</span>, <span data-model-family="nemotron-3-ultra-550b-a55b-uncensored">`nemotron-3-ultra-550b-a55b-uncensored`</span>, <span data-model-family="nemotron-3.5-bolt-e4b">[`nemotron-3.5-bolt-e4b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/nemotron-3.5-bolt-e4b/)</span>, <span data-model-family="nemotron-3.5-lightning">[`nemotron-3.5-lightning`](https://mvalentsev.github.io/awesome-free-ai-coding/models/nemotron-3.5-lightning/)</span>, <span data-model-family="nemotron-3.5-lightning-30b-a3b-uncensored">`nemotron-3.5-lightning-30b-a3b-uncensored`</span>, <span data-model-family="particle-1">[`particle-1`](https://mvalentsev.github.io/awesome-free-ai-coding/models/particle-1/)</span>, <span data-model-family="particle-1-uncensored">`particle-1-uncensored`</span>, <span data-model-family="solar-mini-4">[`solar-mini-4`](https://mvalentsev.github.io/awesome-free-ai-coding/models/solar-mini-4/)</span>, <span data-model-family="step-5-preview-600b-a27b">[`step-5-preview-600b-a27b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/step-5-preview-600b-a27b/)</span>, <span data-model-family="typhoon-v2.5-30b-a3b-instruct">`typhoon-v2.5-30b-a3b-instruct`</span></span>

## Limits, in the vendor's words

The Free account queues requests with a low request ceiling and no burst headroom. The free model cards specify no credit card and no trial timer. Other models in the same account group may be metered.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://crowllm.com/terms-of-service), read 2026-11-23).

## Connect

- Base URL: `https://crowllm.com/v1`
- Key: `CROWLLM_API_KEY` — get one at <https://crowllm.com/keys>
- Callable ids: `nemotron-3.5-super-vl-120b-a12b:free`, `nemotron-3.5-super-vl:free`, `glm-4.6v-flash:free`, `laguna-xs-2.1:free`, `nemotron-3-ultra-550b-a55b:free`, `nemotron-3-ultra-550b-a55b-uncensored:free`, `nemotron-3.5-bolt-e4b:free`, `nemotron-3.5-lightning-30b-a3b:free`, `nemotron-3.5-lightning-30b-a3b-uncensored:free`, `particle-1:free`, `particle-1-uncensored:free`, `solar-mini4:free`, `step-5-preview:free`, `typhoon-v2.5-30b-a3b-instruct`, `deepseek-v4-flash-0731:free`, `glm-5.3-flash:free`, `minimax-m2.7:free`
- Note: Create a Free account and API key. Use the exact ID with Chat Completions. Check the model card before choosing a variant. A colon suffix alone does not establish the price.

Try it from your terminal with your key in `CROWLLM_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://crowllm.com/v1/chat/completions \
  -H "Authorization: Bearer $CROWLLM_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"glm-4.6v-flash:free","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the models catalog at <https://crowllm.com/v1/models>, each listed family checked for its free mark on the vendor's free list at <https://crowllm.com/api/pricing>
- Source: <https://crowllm.com/pricing>
- Source: <https://crowllm.com/v1/models>
- Source: <https://crowllm.com/docs/authentication>
- Source: <https://crowllm.com/terms-of-service>
- Source: <https://crowllm.com/models/deepseek-v4-flash-0731%3Afree>
- Source: <https://crowllm.com/models/minimax-m2.7%3Afree>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-25` — Free models changed: added glm-4.6v-flash, laguna-xs-2.1, nemotron-3-ultra, nemotron-3-ultra-550b-a55b-uncensored, nemotron-3.5-bolt-e4b, nemotron-3.5-lightning, nemotron-3.5-lightning-30b-a3b-uncensored, nemotron-3.5-super-vl-120b-a12b, particle-1, particle-1-uncensored, solar-mini-4, step-5-preview-600b-a27b, typhoon-v2.5-30b-a3b-instruct
- `2026-12-11` — Restored: Free OpenAI-compatible Chat Completions with an account API key
- `2026-12-10` — Archived: 3 failed probes in a row, last passed 2026-11-30
- `2026-11-23` — Added: Free OpenAI-compatible Chat Completions with an account API key

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
