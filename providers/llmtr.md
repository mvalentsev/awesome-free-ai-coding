---
layout: default
title: 'LLMTR free tier: limits, free models, verified 2026-12-24'
description: 'Turkish OpenAI-compatible gateway with free models on a zero balance and dated previews; some previews require a previous top-up. Free models: inkling-2-mini, nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra, qwen3.8-27b. Some free chat routes are available with zero balance before a top-up. Paid…'
permalink: /providers/llmtr/
last_modified_at: 2026-12-24
crumb: LLMTR
model_sort: true
---

{% raw %}

# LLMTR free tier

🧭 Aggregators (one key, many providers) · no card · **live** — last verified by a probe on 2026-12-24 · [llmtr.com](https://llmtr.com) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Turkish OpenAI-compatible gateway with free models on a zero balance and dated previews; some previews require a previous top-up

## Free models

<span data-model-sort-inline><span data-model-family="inkling-2-mini">[`inkling-2-mini`](https://mvalentsev.github.io/awesome-free-ai-coding/models/inkling-2-mini/)</span>, <span data-model-family="nemotron-3.5-super-vl-120b-a12b">[`nemotron-3.5-super-vl-120b-a12b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/nemotron-3.5-super-vl-120b-a12b/)</span>, <span data-model-family="nemotron-3-ultra">[`nemotron-3-ultra`](https://mvalentsev.github.io/awesome-free-ai-coding/models/nemotron-3-ultra/)</span>, <span data-model-family="qwen3.8-27b">[`qwen3.8-27b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/qwen3.8-27b/) (until 2026-12-30)</span></span>

## Limits, in the vendor's words

Nemotron Ultra: Daily usage allowance: amount not published; scope not published; for `nvidia/nemotron-3-ultra-550b-a55b`

Heabsy Qwen3.8 27B: Daily usage allowance: amount not published per account (Text only. Allow data transfer to Heabsy in Settings. Omit reasoning_effort.); for `heabsy/qwen3.8-27b-heabsy-free`

Nemotron3.5 Super VL: Daily usage allowance: amount not published; scope not published (The provider may retain text, images and videos to improve the model.); for `nvidia/nemotron-3.5-super-vl-free`

LFM3: One-time tokens allowance: amount not published; scope not published (Input and output count together, including reasoning. No refill. The offer can end early.); for `liquid/lfm3-1.7b-free`

Parallel: Usage allowance: amount not published (period not published) per account (Shared with Parallel Search. Up to 20,000 characters across all messages. Chat ignores tools. Inputs and outputs may be stored and used for training. The offer can end early.); for `parallel/parallel-free`

North Alpha preview: Usage allowance: amount not published (period not published); scope not published (The provider may store prompts and responses for training.); for `sybil/north-alpha-1`

Some free chat routes are available with zero balance before a top-up. Paid use is prepaid; an 8% margin applies once at top-up, not to model prices. Prompt and response bodies are not permanently written to the usage and billing database.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://llmtr.com/en/terms), read 2026-09-26).

## What happens to what you send

What you send may be used to train or improve models. In the vendor's words: “Training is decided per model, not per gateway” ([source](https://llmtr.com/en/blog/veri-egitim-riski-olmadan-coklu-llm-gateway)).

## Connect

- Base URL: `https://llmtr.com/v1`
- Key: `LLMTR_API_KEY` — get one at <https://llmtr.com/dashboard/api-keys>
- Callable ids: `thinkingmachines/inkling-2-mini-free`, `nvidia/nemotron-3.5-super-vl-free`, `nvidia/nemotron-3-ultra-550b-a55b`, `heabsy/qwen3.8-27b-heabsy-free`, `liquid/lfm3-1.7b-free`, `parallel/parallel-free`, `sybil/north-alpha-1`
- `heabsy/qwen3.8-27b-heabsy-free`: free until 2026-12-30 07:31+03:00 ([conditions](https://llmtr.com/docs/en/gateway/heabsy/))
- `liquid/lfm3-1.7b-free`: free until 2026-12-30 23:59+03:00 ([conditions](https://llmtr.com/docs/en/gateway/liquid/))
- `parallel/parallel-free`: free until 2027-01-04 23:59+03:00 ([conditions](https://llmtr.com/docs/en/gateway/parallel/))
- Note: On Nemotron3.5 VL, omit reasoning_effort and use reasoning: false to disable thinking. Tool calling is unreliable on North Alpha.

Try it from your terminal with your key in `LLMTR_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://llmtr.com/v1/chat/completions \
  -H "Authorization: Bearer $LLMTR_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"nvidia/nemotron-3-ultra-550b-a55b","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the models catalog at <https://llmtr.com/v1/models>, each listed family checked for a zero price
- Source: <https://llmtr.com/docs/migration/openai-openrouter/>
- Source: <https://llmtr.com/docs/en/billing/>
- Source: <https://llmtr.com/docs/en/gateway/poolside-laguna/>
- Source: <https://llmtr.com/privacy>
- Source: <https://llmtr.com/v1/models>
- Source: <https://llmtr.com/models/minimax/minimax-m3.1-flash-preview>
- Source: <https://llmtr.com/models/inclusionai/ling-3.1-flash>
- Source: <https://llmtr.com/models/motif/motif-3>
- Source: <https://llmtr.com/models/tesseracted/kolibri-1>
- Source: <https://llmtr.com/models/qwen/qwen3.8-27b-free>
- Source: <https://llmtr.com/models/apodex/apodex-1.1-mini-free>
- Source: <https://llmtr.com/models/anthropic/claude-haiku-5.5-free>
- Source: <https://llmtr.com/docs/en/gateway/system-one/>
- Source: <https://llmtr.com/models/nace/drex-v1.0-free>
- Source: <https://llmtr.com/models/nace/drex-v1.5-free>
- Source: <https://llmtr.com/models/deepseek/deepseek-v4.1-flash-free>
- Source: <https://llmtr.com/models/heabsy/qwen3.8-27b-heabsy-free>
- Source: <https://llmtr.com/docs/en/gateway/heabsy/>
- Source: <https://llmtr.com/models/scaledown/summarize-free>
- Source: <https://llmtr.com/models/scaledown/extract-free>
- Source: <https://llmtr.com/models/scaledown/classify-free>
- Source: <https://llmtr.com/models/nvidia/nemotron-3.5-super-vl-free>
- Source: <https://llmtr.com/docs/en/gateway/nemotron-3-5-super-vl/>
- Source: <https://llmtr.com/models/reflection/beam-1.0-501b-a23b>
- Source: <https://llmtr.com/models/ifm/jais-3-mova-36b-a4b>
- Source: <https://llmtr.com/models/ifm/k2-horizon-375b-a23b>
- Source: <https://llmtr.com/models/nace/drex-max-free>
- Source: <https://llmtr.com/models/minimax/minimax-m3.1-flash-free>
- Source: <https://llmtr.com/models/voltropy/vast-10m-flash-free>
- Source: <https://llmtr.com/models/internlm/intern-s2-free>
- Source: <https://llmtr.com/models/internlm/atria-dawn-free>
- Source: <https://llmtr.com/models/internlm/atria-dawn-preview-free>
- Source: <https://llmtr.com/models/internlm/agents-a1-free>
- Source: <https://llmtr.com/models/internlm/sage-a1.5-free>
- Source: <https://llmtr.com/models/baseten/elephant-1-free>
- Source: <https://llmtr.com/models/baseten/mammoth-1-free>
- Source: <https://llmtr.com/blog/shanghai-ai-lab-modelleri-intern-s2-atria-dawn-agents-a1-sage>
- Source: <https://llmtr.com/blog/shanghai-ai-lab-modellerinde-dusunmeyi-kapatma>
- Source: <https://llmtr.com/blog/shanghai-ai-lab-modelleri-1-kasim-2026-sonrasi>
- Source: <https://llmtr.com/blog/arapca-dil-modeli-api-jais-3>
- Source: <https://llmtr.com/blog/k2-horizon-reasoning-effort-max-tokens>
- Source: <https://llmtr.com/blog/jais-3-vs-k2-horizon>
- Source: <https://llmtr.com/models/poolside/laguna-xs-2.1>
- Source: <https://llmtr.com/models/nvidia/nemotron-3-super-120b-a12b>
- Source: <https://llmtr.com/models/liquid/lfm3-1.7b-free>
- Source: <https://llmtr.com/models/parallel/parallel-free>
- Source: <https://llmtr.com/en/models/lgai/k-exaone-2.5>
- Source: <https://llmtr.com/models/agnes/agnes-3.0-flash>
- Source: <https://llmtr.com/models/agnes/agnes-2.5-flash>
- Source: <https://llmtr.com/models/baidu/ernie-5.5-flash-preview-free>
- Source: <https://llmtr.com/docs/en/gateway/creekside/>
- Source: <https://llmtr.com/models/creekside/qwen3.8-27b-creekside-free>
- Source: <https://llmtr.com/models/creekside/qwen3.6-35b-a3b-creekside-free>
- Source: <https://llmtr.com/models/creekside/gemma-4-31b-it-creekside-free>
- Source: <https://llmtr.com/models/creekside/muse-glimmer-30b-creekside-free>
- Source: <https://llmtr.com/docs/en/gateway/liquid/>
- Source: <https://llmtr.com/docs/en/gateway/parallel/>
- Source: <https://llmtr.com/docs/en/gateway/prime-intellect/>
- Source: <https://llmtr.com/en/models/heabsy/qwen3.8-27b-heabsy-free>
- Source: <https://llmtr.com/docs/en/gateway/sybil/>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-23` — Free models changed: dropped intellect-4
- `2026-12-19` — Free models changed: added intellect-4
- `2026-12-17` — Free models changed: added inkling-2-mini
- `2026-12-16` — Free models changed: dropped sage-s2.1-flash
- `2026-12-16` — Free models changed: dropped muse-ember-1.1
- `2026-12-15` — Free models changed: dropped bienenelfe-1.1
- `2026-12-14` — Free models changed: dropped deepseek-v4.1-flash, kimi-k3.1-pro
- `2026-12-14` — Free models changed: added bienenelfe-1.1, deepseek-v4.1-flash, muse-ember-1.1
- `2026-12-07` — Free models changed: dropped mark-1x-27b
- `2026-12-03` — Free models changed: added kimi-k3.1-pro, mark-1x-27b, sage-s2.1-flash
- `2026-11-23` — Free models changed: dropped gemma-4-31b, muse-glimmer-30b, qwen3.6-35b-a3b
- `2026-11-17` — Free models changed: dropped ernie-5.5-flash-preview
- `2026-11-17` — Free models changed: added gemma-4-31b, muse-glimmer-30b, qwen3.6-35b-a3b
- `2026-11-13` — Free models changed: added ernie-5.5-flash-preview; dropped agnes-2.5-flash, agnes-3.0-flash
- `2026-11-13` — Free models changed: dropped qwen3.8-max
- `2026-11-09` — Free models changed: added qwen3.8-max
- `2026-11-06` — Free models changed: dropped jais-3-mova-36b-a4b, k2-horizon-375b-a23b
- `2026-11-02` — Free models changed: dropped minimax-m3.1-flash
- `2026-10-31` — Free models changed: dropped agents-a1, atria-dawn, atria-dawn-preview, intern-s2-397b, sage-a1.5
- `2026-10-29` — Free models changed: added nemotron-3.5-super-vl-120b-a12b; dropped nemotron-3-super
- `2026-10-27` — Free models changed: dropped laguna-xs-2.1
- `2026-10-26` — Free models changed: dropped vast-10m-flash
- `2026-10-23` — Free models changed: added agents-a1, atria-dawn, atria-dawn-preview, intern-s2-397b, sage-a1.5
- `2026-10-22` — Free models changed: dropped beam-1.0
- `2026-10-22` — Free models changed: added minimax-m3.1-flash, vast-10m-flash
- `2026-10-19` — Free models changed: added jais-3-mova-36b-a4b, k2-horizon-375b-a23b
- `2026-10-17` — Free models changed: added beam-1.0
- `2026-10-16` — Free models changed: dropped deepseek-v4.1-flash
- `2026-10-14` — Free models changed: dropped claude-haiku-5.5
- `2026-10-13` — Free models changed: dropped ling-3.1-flash
- `2026-10-12` — Free models changed: added deepseek-v4.1-flash
- `2026-10-11` — Free models changed: added claude-haiku-5.5
- `2026-10-10` — Free models changed: dropped apodex-1.1-mini
- `2026-10-10` — Free models changed: dropped kolibri-1
- `2026-10-06` — Free models changed: dropped minimax-m3.1-flash-preview
- `2026-10-06` — Free models changed: added apodex-1.1-mini
- `2026-10-05` — Free models changed: added kolibri-1, qwen3.8-27b
- `2026-10-04` — Free models changed: dropped motif-3
- `2026-10-01` — Free models changed: added ling-3.1-flash, minimax-m3.1-flash-preview
- `2026-10-01` — Free models changed: dropped ling-3.0-flash-fin
- `2026-09-30` — Free models changed: added motif-3
- `2026-09-28` — Free models changed: added agnes-2.5-flash, agnes-3.0-flash
- `2026-09-24` — Free models changed: added laguna-xs-2.1, ling-3.0-flash-fin, nemotron-3-super
- `2026-09-21` — Free models changed: dropped qwen3.6
- `2026-09-07` — Free models changed: dropped mercury-2
- `2026-09-07` — Free models changed: dropped minimax-m3
- `2026-09-02` — Added: Turkish OpenAI-compatible gateway with a daily-quota free lane that answers on a zero balance — eleven zero-priced ids on 2026-09-02, MiniMax M3, Nemotron 3 Ultra, Qwen3.6 27B and Mercury 2 among them

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
