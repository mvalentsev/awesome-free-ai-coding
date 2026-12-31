---
layout: default
title: 'OrcaRouter (free models) free tier: limits, free models, verified 2026-12-28'
description: 'Free model APIs for accounts with established GitHub linkage. Free models: deepseek-v4.1-flash-1214, glm-5.3-flash. The workspace owner must link a GitHub account registered for some time, unless lifetime spend exempts the workspace. The lowest tier also has a small unpublished per-request prompt…'
permalink: /providers/orcarouter/
last_modified_at: 2026-12-31
crumb: OrcaRouter (free models)
model_sort: true
---

{% raw %}

# OrcaRouter (free models) free tier

🧭 Aggregators (one key, many providers) · no card · **live** — last verified by a probe on 2026-12-28 · [orcarouter.ai](https://www.orcarouter.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Free model APIs for accounts with established GitHub linkage

## Free models

<span data-model-sort-inline><span data-model-family="deepseek-v4.1-flash-1214">[`deepseek-v4.1-flash-1214`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v4.1-flash-1214/)</span>, <span data-model-family="glm-5.3-flash">[`glm-5.3-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-5.3-flash/)</span></span>

## Limits, in the vendor's words

10 requests/minute; 50 requests/day per workspace (before any top-up)

20 requests/minute; 800 requests/day per workspace ($20 lifetime spend)

DeepSeek tier: 100 requests/minute; 500 requests/day per workspace ($20 lifetime spend); for `deepseek/deepseek-v4.1-flash-1214-free`

The workspace owner must link a GitHub account registered for some time, unless lifetime spend exempts the workspace. The lowest tier also has a small unpublished per-request prompt cap. Day buckets reset at 00:00 UTC. Free models never fall back to a paid model; availability and limits can change. Requests are routed to upstream providers under their own policies. Keys share workspace limits. Individual keys can have tighter per-minute limits. The public package lists a separate DeepSeek tier for funded workspaces. The guide does not explain how it interacts with the general limits.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://www.orcarouter.ai/terms.html), read 2026-11-08).

## Connect

- Base URL: `https://api.orcarouter.ai/v1`
- Key: `ORCAROUTER_API_KEY` — get one at <https://www.orcarouter.ai>
- Callable ids: `deepseek/deepseek-v4.1-flash-1214-free`, `z-ai/glm-5.3-flash-free`
- Note: Create an OrcaRouter key and use the exact -free ID for Chat Completions. A rejected request can indicate a rate limit, a prompt size limit, capacity or GitHub eligibility.

Try it from your terminal with your key in `ORCAROUTER_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.orcarouter.ai/v1/chat/completions \
  -H "Authorization: Bearer $ORCAROUTER_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"z-ai/glm-5.3-flash-free","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the models catalog at <https://api.orcarouter.ai/v1/models>, free rows carrying `-free`, each listed family checked for a zero price
- Source: <https://docs.orcarouter.ai/routing/free-models.md>
- Source: <https://api.orcarouter.ai/api/free-package/public>
- Source: <https://docs.orcarouter.ai/getting-started/quickstart.md>
- Source: <https://www.orcarouter.ai/terms.html>
- Source: <https://www.orcarouter.ai/privacy.html>
- Source: <https://docs.orcarouter.ai/operations/rate-limits.md>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-31` — Free models changed: added deepseek-v4.1-flash-1214
- `2026-12-17` — Free models changed: dropped deepseek-v4-flash, deepseek-v4.1-flash
- `2026-11-22` — Free models changed: added deepseek-v4-flash, deepseek-v4.1-flash, glm-5.3-flash
- `2026-11-08` — Added: Free model APIs for accounts with established GitHub linkage

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
