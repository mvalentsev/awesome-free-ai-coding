---
layout: default
title: 'VLM Run Gateway free tier: limits, free models, verified 2026-12-28'
description: 'OpenAI-compatible gateway with anonymous text and image chat in beta. Free models: qwen3.5-0.8b. Anonymous access is for evaluation. Callers behind the same NAT or proxy share the request and spending limits. The spending window starts with the first charge. The request that crosses the cap…'
permalink: /providers/vlm-run-gateway/
last_modified_at: 2026-12-31
crumb: VLM Run Gateway
---

{% raw %}

# VLM Run Gateway free tier

🔌 LLM APIs with free tier · no card · **live** — last verified by a probe on 2026-12-28; the probe since has not found that evidence, and 3 misses in a row archive the row · [vlm.run](https://vlm.run) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI-compatible gateway with anonymous text and image chat in beta

## Free models

`qwen3.5-0.8b`

## Limits, in the vendor's words

Anonymous lane: 10 requests/minute; 30 requests/hour; 100 requests/day per IP

Anonymous spend cap: $2/day per IP

Anonymous access is for evaluation. Callers behind the same NAT or proxy share the request and spending limits. The spending window starts with the first charge. The request that crosses the cap completes. The next returns 429.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://app.termly.io/api/v1/consumer/policies/ea52e83a-a1da-44ad-8cd4-7bb69329df71/content), read 2026-12-17).

## Connect

- Base URL: `https://gateway.vlm.run/v1/openai`
- Key: none — the lane is anonymous
- Callable ids: `qwen/qwen3.5-0.8b`
- Note: Omit Authorization. Use this model for ordinary chat. It does not advertise tool support. Qwen3.8 and DiffusionGemma currently require an organization with a payment method for Chat Completions.

Try it from your terminal — the lane takes no key:

```sh
curl -s https://gateway.vlm.run/v1/openai/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen/qwen3.5-0.8b","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://docs.vlm.run/gateway/models>, anchored on `qwen/qwen3.5-0.8b`, `Both work without a credit card.`; ids checked in <https://gateway.vlm.run/v1/openai/models>
- Source: <https://docs.vlm.run/gateway/authentication>
- Source: <https://docs.vlm.run/gateway/rate-limits.md>
- Source: <https://docs.vlm.run/gateway/faq.md>
- Source: <https://docs.vlm.run/gateway/models>
- Source: <https://docs.vlm.run/gateway/introduction>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-17` — Free models changed: dropped diffusiongemma, qwen3.8-27b
- `2026-10-09` — Free models changed: added diffusiongemma, qwen3.5-0.8b
- `2026-09-17` — Added: OpenAI-compatible gateway for vision and language models whose models on VLM Run's own GPUs, Qwen3.8 27B among them, answer anonymous callers — no signup, no key — at 100 requests a day per IP, in alpha

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
