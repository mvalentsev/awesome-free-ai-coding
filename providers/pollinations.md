---
layout: default
title: 'Pollinations.AI free tier (archived): what it offered, and why it left the list'
description: 'Legacy open text API, no signup, OpenAI-compatible (POST text.pollinations.ai/openai), on one model. Free models: gpt-oss-20b. The legacy keyless host lists openai-fast, GPT-OSS 20B on OVH, in the anonymous tier. The current gen.pollinations.ai API requires a key and bills Pollen credits; without…'
permalink: /providers/pollinations/
last_modified_at: 2026-12-07
crumb: Pollinations.AI
---

{% raw %}

# Pollinations.AI free tier (archived)

🔌 LLM APIs with free tier · no card · **archived** — 3 failed probes in a row, last passed 2026-11-26 · [pollinations.ai](https://pollinations.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What it offered

Legacy open text API, no signup, OpenAI-compatible (POST text.pollinations.ai/openai), on one model

## Free models it listed

[`gpt-oss-20b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gpt-oss-20b/)

## Limits, in the vendor's words

Legacy anonymous lane: Usage allowance: amount not published (period not published); scope not published

The legacy keyless host lists openai-fast, GPT-OSS 20B on OVH, in the anonymous tier. The current gen.pollinations.ai API requires a key and bills Pollen credits; without a key it returns 401. The former anonymous rate came from retired docs and is no longer a current published limit.

## Evidence

- Probe: the page at <https://text.pollinations.ai/models>, anchored on `"tier":"anonymous"`, `gpt-oss-20b`
- Source: <https://text.pollinations.ai/models>
- Source: <https://raw.githubusercontent.com/pollinations/pollinations/HEAD/APIDOCS.md>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-07` — Archived: 3 failed probes in a row, last passed 2026-11-26
- `2026-09-25` — Free models changed: added gpt-oss-20b; dropped gpt-oss
- `2026-07-19` — Added: Open GenAI text API, no signup, OpenAI-compatible (POST text.pollinations.ai/openai)

---

Generated from `registry.yaml`. A probe still reads it twice a week, and the first probe it passes brings it back to the list; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
