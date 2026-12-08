---
layout: default
title: 'Hetzner Inference API free tier (archived): what it offered, and why it left the list'
description: 'OpenAI-compatible API on Hetzner''s own EU hardware, free for as long as the experiment runs. Free models: qwen3.6, qwen3.8-27b. Free while the Inference API remains experimental. Hetzner says “This Experiment will end on 8 December 2026.” Per-key request and token windows both apply, with HTTP 429…'
permalink: /providers/hetzner-inference/
last_modified_at: 2026-12-08
crumb: Hetzner Inference API
---

{% raw %}

# Hetzner Inference API free tier (archived)

🔌 LLM APIs with free tier · no card · **archived** — vendor-announced shutdown on 2026-12-08 · [docs.hetzner.com](https://docs.hetzner.com/general/company-and-policy/experiments/inference/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What it offered

OpenAI-compatible API on Hetzner's own EU hardware, free for as long as the experiment runs

## Free models it listed

[`qwen3.6`](https://mvalentsev.github.io/awesome-free-ai-coding/models/qwen3.6/), [`qwen3.8-27b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/qwen3.8-27b/)

## Limits, in the vendor's words

4,000,000 input tokens/60 seconds; 100,000 output tokens/60 seconds; 10 requests/60 seconds per key

Free while the Inference API remains experimental. Hetzner says “This Experiment will end on 8 December 2026.” Per-key request and token windows both apply, with HTTP 429 at a cap. No daily, monthly or lifetime cap is published. The service is offered as is for experimental use, without guaranteed availability or backups. Minting a token needs a Hetzner account; payment verification can include a card charge or other routes.

## Evidence

- Probe: the page at <https://docs.hetzner.com/general/company-and-policy/experiments/inference/>, anchored on `remains in experimental status, it is free of charge`, `https://inference.hetzner.com/v1`
- Source: <https://docs.hetzner.com/general/company-and-policy/experiments/inference/>
- Source: <https://experiments.hetzner.com/inference>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-08` — Archived: vendor-announced shutdown on 2026-12-08
- `2026-09-17` — Free models changed: added qwen3.8-27b; dropped qwen3.8
- `2026-08-30` — Added: OpenAI-compatible API on Hetzner's own EU hardware, free for as long as the experiment runs

---

Generated from `registry.yaml`. No probe reads this row any more — it left the list for good unless a reviewer brings it back; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
