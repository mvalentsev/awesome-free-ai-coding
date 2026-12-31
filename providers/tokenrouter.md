---
layout: default
title: 'TokenRouter free tier: limits, free models, verified 2026-12-31'
description: 'OpenAI-compatible gateway with zero-priced models in the default group alongside metered models. Free models: deepseek-v4.1-flash-1214, nemotron-3-nano-omni. Use the exact free IDs. Concurrency depends on account balance. The published limits start above zero. Check access before relying on a key…'
permalink: /providers/tokenrouter/
last_modified_at: 2026-12-31
crumb: TokenRouter
model_sort: true
---

{% raw %}

# TokenRouter free tier

🧭 Aggregators (one key, many providers) · no card · not offered in Russia, Iran, Belarus and 3 more places · **live** — last verified by a probe on 2026-12-31 · [tokenrouter.com](https://www.tokenrouter.com) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI-compatible gateway with zero-priced models in the default group alongside metered models

## Free models

<span data-model-sort-inline><span data-model-family="deepseek-v4.1-flash-1214">[`deepseek-v4.1-flash-1214`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v4.1-flash-1214/)</span>, <span data-model-family="nemotron-3-nano-omni">[`nemotron-3-nano-omni`](https://mvalentsev.github.io/awesome-free-ai-coding/models/nemotron-3-nano-omni/)</span></span>

## Limits, in the vendor's words

Free routes: Usage allowance: amount not published (period not published) per account

Use the exact free IDs. Concurrency depends on account balance. The published limits start above zero. Check access before relying on a key with a zero balance. Upstream providers may apply their own data policies. “TokenRouter API Keys are not permanent and have a maximum validity period of 30 days.”

## Where it is offered

Not offered in Russia, Iran, Belarus, Syria, Cuba and North Korea ([source](https://www.tokenrouter.com/docs/conditions-of-use/), read 2026-12-18). That leaves out 2.7% of the developers GitHub counts, beyond the countries under comprehensive US embargo ([Innovation Graph](https://innovationgraph.github.com/), 2026 Q1). In the vendor's words: “for or on behalf of parties located in, headquartered in, or having a parent company headquartered in Russia, Belarus, Iran, North Korea, Cuba, or the occupied regions of Ukraine”.

## Connect

- Base URL: `https://api.tokenrouter.com/v1`
- Key: `TOKENROUTER_API_KEY` — get one at <https://www.tokenrouter.com/console/token>
- Callable ids: `deepseek/deepseek-v4.1-flash-1214-free`, `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`
- Note: Create a key at tokenrouter.com and select a listed free ID. Similar names on other domains refer to separate services.

Try it from your terminal with your key in `TOKENROUTER_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.tokenrouter.com/v1/chat/completions \
  -H "Authorization: Bearer $TOKENROUTER_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the models catalog at <https://api.tokenrouter.com/api/pricing>, free rows carrying `free`, each listed family checked for a zero price
- Source: <https://api.tokenrouter.com/api/pricing>
- Source: <https://www.tokenrouter.com/docs/terms-of-use/>
- Source: <https://www.tokenrouter.com/docs/rate-limits-concurrency/>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-31` — Free models changed: added deepseek-v4.1-flash-1214
- `2026-12-21` — Free models changed: dropped deepseek-v4.1-flash-1017
- `2026-12-18` — Free models changed: added deepseek-v4.1-flash-1017
- `2026-08-14` — Free models changed: dropped kimi-k3
- `2026-08-05` — Added: Zero-priced Kimi K3 on the gateway's own deployment, plus a free Nemotron lane, inside a 121-model paid catalog

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
