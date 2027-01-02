---
layout: default
title: 'gemma-4-26b-a4b free: 4 providers, limits and ids, provider probes 2026-12-31'
description: gemma-4-26b-a4b is served free by OpenRouter (free models), AIHubMix (free models), Vaaya and Kiosapi.id. None asks for a card. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/gemma-4-26b-a4b/
last_modified_at: 2027-01-02
crumb: gemma-4-26b-a4b
---

{% raw %}

# Where gemma-4-26b-a4b is free

**4 rows on the list serve `gemma-4-26b-a4b` free:** OpenRouter (free models), AIHubMix (free models), Vaaya and Kiosapi.id. None asks for a card. The providers' last scheduled probes were on 2026-12-31; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [OpenRouter (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/openrouter-free/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-31 · listed since 2026-09-25

One API key for a rotating set of :free model variants, open-weight and stealth models among them

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: 50 requests/day; 20 requests/minute per account

1,000 requests/day per account (with at least 9 credits purchased all-time)

OpenRouter's FAQ says its free models "have low rate limits" and "are usually not suitable for production use", and its limits page warns that a negative credit balance can produce errors "including for free models" and that a 429 can come from the upstream provider rather than the platform (read 2026-09-27). The docs define the daily counter as "Free-model requests recorded so far in the current UTC day".

</details>

- Base URL: `https://openrouter.ai/api/v1`
- Key: `OPENROUTER_API_KEY` — get one at <https://openrouter.ai/settings/keys>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://openrouter.ai/api`
- Codex CLI: [`configs/codex/openrouter-free.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/openrouter-free.config.toml) — copy it to `~/.codex/`, then `codex -p openrouter-free -m google/gemma-4-26b-a4b-it:free`; set up on the lane by the vendor's own page, <https://openrouter.ai/docs/cookbook/coding-agents/codex-cli>: "Configure Codex for OpenRouter"
- Callable ids: `google/gemma-4-26b-a4b-it:free`
- What you send may be used to train or improve models unless you turn that off ([the vendor's words](https://openrouter.ai/docs/guides/privacy/provider-logging)).

### [AIHubMix (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/aihubmix/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-31 · listed since 2026-11-06

OpenAI-compatible model gateway with zero-priced routes and an Anthropic-format endpoint for coding clients

- Limits, in the vendor's words: Gemma 4 free routes: Usage allowance: amount not published (period not published); scope not published; for `gemma-4-26b-a4b-it-free`

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Free IDs end in -free. Paid variants are metered at list prices. Each account has separate request and token limits per model. Check the limits for the exact ID, including the Coding prefix. Some routes have no published cap. nemotron-3.5-content-safety-free is a classifier. LiquidAI advises against agentic coding with the listed LFM models.

</details>

- Base URL: `https://aihubmix.com/v1`
- Key: `AIHUBMIX_API_KEY` — get one at <https://console.aihubmix.com/workspaces/default/keys>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://aihubmix.com`
- Codex CLI: [`configs/codex/aihubmix.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/aihubmix.config.toml) — copy it to `~/.codex/`, then `codex -p aihubmix -m gemma-4-26b-a4b-it-free`; set up on the lane by the vendor's own page, <https://docs.aihubmix.com/en/api/Codex-CLI>: "Connect AIHubMix in Codex (CLI and desktop app)"
- Callable ids: `gemma-4-26b-a4b-it-free`

### [Vaaya](https://mvalentsev.github.io/awesome-free-ai-coding/providers/vaaya/)

🧭 Aggregators (one key, many providers) · no card · not offered in mainland China · provisional since 2026-12-19 · last probe 2026-12-31 · listed since 2027-01-02

OpenAI-compatible chat with a shared daily allowance for open models

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: 200,000 tokens/day per account. Resets at midnight IST

30 requests/minute per account

Connect GitHub to activate Free. “One free key per GitHub account. The account must be at least 90 days old. A newer one works after a one-time payment of ₹99 by UPI or $1 by card, which stays in your balance as credit for paid models.” The daily allowance covers all free chat models. At the daily cap, calls return HTTP 429 by default. Leave “Keep going on credit” off to avoid spending prepaid credit on the same model. Vaaya logs request metadata, a hash of the system prompt and “the first 200 characters of your first message with emails, phone numbers and keys removed”. “Full requests are kept only for accounts flagged for abuse, and deleted after 7 days.”

</details>

- Base URL: `https://vaaya.ai/api/llm/v1`
- Key: `VAAYA_API_KEY` — get one at <https://vaaya.ai/free-llm-api/key>
- Callable ids: `google/gemma-4-26b-a4b-it:free`
- What you send is not used to train models ([the vendor's words](https://vaaya.ai/free-llm-api)).

### [Kiosapi.id](https://mvalentsev.github.io/awesome-free-ai-coding/providers/kiosapi-id/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-31 · listed since 2026-11-16

Indonesian OpenAI-compatible gateway from PT Mura Teras Kreatif with a daily free allowance on selected open models, independent of its prepaid models

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Free models: 50 requests/day per account. 07:00 WIB

Free rate limit: 5 requests/minute; scope not published

A verified email is required. Free requests do not spend prepaid credit and need no top-up. The daily allowance is shared across Free models. Free requests have approximately 24k input characters and 2,048 output tokens. Paid models spend the separate rupiah balance. Free inference uses Cloudflare Workers AI; upstream data policies apply. Encrypted web-chat storage does not encrypt inference processing.

</details>

- Base URL: `https://api.kiosapi.id/v1`
- Key: `KIOSAPI_ID_API_KEY` — get one at <https://kiosapi.id/dashboard/keys>
- Callable ids: `google/gemma-4-26b`

## Related models

- [`gemma-4-31b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemma-4-31b/) — free at OpenRouter (free models), Requesty, AIHubMix (free models), Regolo AI, AMD Radeon Cloud Token Factory and Opper

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
