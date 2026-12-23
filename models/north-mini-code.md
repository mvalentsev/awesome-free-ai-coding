---
layout: default
title: 'north-mini-code free: 2 providers, limits and ids, provider probes 2026-12-23'
description: north-mini-code is served free by AIHubMix (free models) and Cohere (trial keys). None asks for a card. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/north-mini-code/
last_modified_at: 2026-12-23
crumb: north-mini-code
---

{% raw %}

# Where north-mini-code is free

**2 rows on the list serve `north-mini-code` free:** AIHubMix (free models) and Cohere (trial keys). None asks for a card. The providers' last scheduled probes were on 2026-12-23; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [AIHubMix (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/aihubmix/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-23 · listed since 2026-08-14

OpenAI-compatible model gateway with zero-priced routes and an Anthropic-format endpoint for coding clients

- Limits, in the vendor's words: Other free routes: Usage allowance: amount not published (period not published); scope not published; for `north-mini-code-free`

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Free IDs end in -free; paid twins are metered at list prices. The daily request and token caps are independent per account and model, rather than a pool to split across models. Published caps apply to their named model IDs; the remaining routes have no numerical budget published. Request limits and campaign durations apply to their named IDs. nemotron-3.5-content-safety-free is a classifier; LiquidAI advises against agentic coding with the listed LFM models.

</details>

- Base URL: `https://aihubmix.com/v1`
- Key: `AIHUBMIX_API_KEY` — get one at <https://console.aihubmix.com/workspaces/default/keys>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://aihubmix.com`
- Codex CLI: [`configs/codex/aihubmix.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/aihubmix.config.toml) — copy it to `~/.codex/`, then `codex -p aihubmix -m north-mini-code-free`; set up on the lane by the vendor's own page, <https://docs.aihubmix.com/en/api/Codex-CLI>: "Connect AIHubMix in Codex (CLI and desktop app)"
- Callable ids: `north-mini-code-free`

### [Cohere (trial keys)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/cohere/)

🔌 LLM APIs with free tier · no card · not offered in mainland China, Russia, Hong Kong and 6 more places · last probe 2026-12-23 · listed since 2026-08-14

Cohere's Command models via free trial API keys that never expire, plus a 30B/3B Apache-2.0 coding model Cohere prices at zero on every key type

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Trial keys: 1,000 requests/month per key

Trial Chat models: 20 requests/minute per key per model

North Mini Code on production and evaluation keys: 500 requests/minute per key per model

Trial keys are for evaluation, not production or commercial use; new accounts start with Trial keys. Chat limits differ from those for reranking, embeddings, tokenization and audio. North Mini Code is free on both Trial and production keys until the corresponding rate limit is reached. The trial monthly request allowance applies alongside its per-model rate caps.

</details>

- Base URL: `https://api.cohere.com/compatibility/v1`
- Key: `COHERE_API_KEY` — get one at <https://dashboard.cohere.com/api-keys>
- Callable ids: `north-mini-code-1-0`
- What you send may be used to train or improve models ([the vendor's words](https://cohere.com/privacy)).

## Rows that listed it before

- [Kilo Code](https://mvalentsev.github.io/awesome-free-ai-coding/providers/kilo-code/) — listed 2026-08-05 to 2026-12-08
- [OpenRouter (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/openrouter-free/) — listed 2026-09-24 to 2026-12-08

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
