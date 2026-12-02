---
layout: default
title: 'mimo-v2.6-flash free: 5 providers, limits and ids, provider probes 2026-11-30'
description: mimo-v2.6-flash is served free by opencode, Freebuff, AIHubMix (free models), Token Harbor and AMD Radeon Cloud Token Factory. None asks for a card. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/mimo-v2.6-flash/
last_modified_at: 2026-12-02
crumb: mimo-v2.6-flash
---

{% raw %}

# Where mimo-v2.6-flash is free

**5 rows on the list serve `mimo-v2.6-flash` free:** opencode, Freebuff, AIHubMix (free models), Token Harbor and AMD Radeon Cloud Token Factory. None asks for a card. The providers' last scheduled probes were on 2026-11-30; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [opencode](https://mvalentsev.github.io/awesome-free-ai-coding/providers/opencode/)

🤖 Coding agents & CLIs · no card · last probe 2026-11-30 · listed since 2026-10-06

Open-source coding agent whose opencode Zen gateway prices a rotating set of models at zero — inside OpenCode only, no sign-in; any provider via BYOK

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Free model usage: Usage allowance: amount not published (period not published); scope not published

Free models work only inside OpenCode; other clients receive `403 FreeTierError: OpenCode's free tier can only be used from within OpenCode`. Use `opencode/<model-id>` and select the Free variant. Offers rotate; each named free offer is "available on OpenCode for a limited time". Collected free-model data may improve models; NVIDIA offers are trial-only and exclude personal or confidential data. Flint 40B Free allows training and retains data for 30 days. Beam Free's provider does not train on inputs and retains them for 30 days; its listed territorial exclusions include Russia. Hy4 flash Free's provider states zero retention and no training on your data.

</details>

- No API endpoint to paste: this row is a tool you install or sign in to.
- What you send may be used to train or improve models ([the vendor's words](https://opencode.ai/v2/docs/console/models/)).

### [Freebuff](https://mvalentsev.github.io/awesome-free-ai-coding/providers/freebuff/)

🤖 Coding agents & CLIs · no card · MiMo v2.6 Flash Fast remains admitted for saved selections, but no picker lists it. · last probe 2026-11-30 · listed since 2026-10-06

Ad-funded coding agent for CLI, desktop, web, cloud and chat, with daily regional allowances and conditional free-session access

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Session-based limited mode: 6 one-hour sessions per day per account

The Free plan names DeepSeek V4.1 Flash variants. “Accounts created before November 3 keep their other models until those are retired.” Available models depend on the app, account and access level. “Promotional prices are temporary, and any price may change.” “Freebuff collects prompts, messages, code, files, repository data, and agent traces when you use features that need them”. Check the balance and picker in your app. “We also share a hashed form of a verified number with advertising and measurement providers, as described in Personalized Advertising above, unless you have opted out of ad personalization or your browser sends a Global Privacy Control signal.”

Daily allowance — the United States, Canada, the United Kingdom, Australia, New Zealand, Ireland, Norway, Sweden, Denmark, Finland, the Netherlands, Austria, Luxembourg, Iceland, Germany, France, Spain, Italy, Portugal, Belgium, Switzerland, Liechtenstein, Malta, South Korea: 30 hours per day; Other countries: 5 hours per day; VPN or proxy: 4 hours per day.

Check your account's picker for current model hour prices. Solar Pro 4: unmetered offer; available in limited mode; Solar Mini 4: unmetered offer; available in limited mode; MiMo v2.6 Flash Fast: shared daily hours; available in limited mode; DeepSeek V4.1 Flash: shared daily hours; available in limited mode; DeepSeek V4.1 Flash Fast: shared daily hours; available in limited mode; DeepSeek V4.1 Flash Efficient: shared daily hours; available in limited mode; Beam 1.0: unmetered offer; available in limited mode; Nemotron 3.5 Lightning: unmetered offer; available in limited mode; Glyph Cluster: unmetered offer; available in limited mode; GPT-6 Luna: paid plan; Muse Spark 1.3: paid plan; Muse Ember: paid plan; Claude Haiku 5.5 · 100k context: paid plan; GPT-6.1 Terra: paid plan; GLM 5.3 Flash: offer ended 2026-11-06 05:00+00:00; Gemini 4 Argon: offer ended 2026-10-27 UTC; Gemini 3.8 Flash: offer ended 2026-10-27 UTC; MiMo 2.6 Pro: offer ended 2026-10-29 UTC; GPT-6.1 Sol: offer ended 2026-11-04 UTC; DeepSeek V4.1 Flash Fast 10/17: offer ended 2026-11-08 UTC; Gemini 3.1 Flash Lite: specialist tasks only.

Your balance is measured in hours. GPT-6 Luna, Muse Spark 1.3, Muse Ember, Claude Haiku 5.5 · 100k context: These models require a paid plan for newer accounts; earlier accounts retain eligible selections until retirement. (source: https://freebuff.com/plans). GPT-6.1 Terra: OpenAI's model, on paid plans, two sessions a day. MiMo v2.6 Flash Fast: MiMo v2.6 Flash Fast remains admitted for saved selections, but no picker lists it. (source: https://raw.githubusercontent.com/CodebuffAI/codebuff/main/common/src/constants/freebuff-model-retirement-schedule.ts). Gemini 3.1 Flash Lite handles specialist tasks such as file finding and research. Beam 1.0: Free experimental model that uses none of your hours. Nemotron 3.5 Lightning: Free experimental model that uses none of your hours. Glyph Cluster: Free experimental model that uses none of your hours. Right now Solar Pro 4 and Solar Mini 4 don’t either, under a promotion that may end.

DeepSeek V4.1 Flash Fast is the default at full access. At limited access the default is DeepSeek V4.1 Flash Efficient, or DeepSeek V4.1 Flash with a paid plan. Daily hours refill at midnight in your local timezone and unused daily hours do not carry over. Older app versions show the same balance as Freebucks, five to an hour. (source: https://freebuff.com/llms.txt).

</details>

- No API endpoint to paste: this row is a tool you install or sign in to.
- What you send may be used to train or improve models ([the vendor's words](https://freebuff.com/llms.txt)).

### [AIHubMix (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/aihubmix/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-11-30 · listed since 2026-10-06

OpenAI-compatible model gateway with zero-priced routes and an Anthropic-format endpoint for coding clients

- Limits, in the vendor's words: 100/day coding routes: 5 requests/minute; 100 requests/day; 1,000,000 tokens/day per account per model; for `xiaomi-mimo-v2.6-pro-free`, `xiaomi-mimo-v2.6-flash-free`, `coding-kimi-k3-free`, `coding-glm-5.1-free`, `coding-minimax-m2.7-free`

100/day coding routes: 5 requests/minute; 100 requests/day per account per model; for `coding-glm-5.3-flash-free`, `coding-glm-5.3-free`, `coding-glm-5.2-free`, `coding-glm-5-free`, `coding-glm-5-turbo-free`, `coding-glm-5.4-free`

100/day coding routes: 5 requests/minute per account per model; for `coding-minimax-m2.5-free`

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Free IDs end in -free; paid twins are metered at list prices. The daily request and token caps are independent per account and model, rather than a pool to split across models. Published caps apply to their named model IDs; the remaining routes have no numerical budget published. Request limits and campaign durations apply to their named IDs. nemotron-3.5-content-safety-free is a classifier; LiquidAI advises against agentic coding with the listed LFM models.

</details>

- Base URL: `https://aihubmix.com/v1`
- Key: `AIHUBMIX_API_KEY` — get one at <https://console.aihubmix.com/workspaces/default/keys>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://aihubmix.com`
- Codex CLI: [`configs/codex/aihubmix.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/aihubmix.config.toml) — copy it to `~/.codex/`, then `codex -p aihubmix -m xiaomi-mimo-v2.6-flash-free`; set up on the lane by the vendor's own page, <https://docs.aihubmix.com/en/api/Codex-CLI>: "Connect AIHubMix in Codex (CLI and desktop app)"
- Callable ids: `xiaomi-mimo-v2.6-flash-free`

### [Token Harbor](https://mvalentsev.github.io/awesome-free-ai-coding/providers/token-harbor/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-11-30 · listed since 2026-10-06

OpenAI- and Anthropic-compatible gateway with a standing $0 plan: a rotating lineup of :free ids on a value-based allowance per rolling 7-day period, no card

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Free routes: Rolling 7-day list-price value allowance: amount not published per account

Free accounts: 60 requests/minute; 1,800 requests/hour per account

Free accounts: 100 requests/minute; 3,000 requests/hour per IP

Enable explicit :free routes in the dashboard before calling them; the rotating model set is listed under Free. The dashboard shows usage as a percentage. Exhausted free routes stop instead of charging the wallet. Request-rate caps apply to Free accounts across models and API keys. "There is no limit on concurrent requests, on any plan." "Free accounts: up to 4 MB (4,000,000 bytes)." Oversized requests return `413 request_too_large`. Permanent free routes require data sharing: staff and third-party AI tools may analyze retained prompts and responses for diagnostics and model or product improvement. Token Harbor says it does not train models itself; upstream providers may train under their own terms. Limited-time campaigns may expressly use the paid-route data policy instead. The operator is Token Harbor PTE. LTD., Singapore.

</details>

- Base URL: `https://tokenharbor.ai/v1`
- Key: `TOKEN_HARBOR_API_KEY` — get one at <https://tokenharbor.ai/dashboard/api-keys>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://tokenharbor.ai`
- Codex CLI: [`configs/codex/token-harbor.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/token-harbor.config.toml) — copy it to `~/.codex/`, then `codex -p token-harbor -m mimo-v2.6-flash:free`; set up on the lane by the vendor's own page, <https://tokenharbor.ai/docs/integrations/codex>: "Point OpenAI Codex at Token Harbor manually"
- Callable ids: `mimo-v2.6-flash:free`
- What you send may be used to train or improve models ([the vendor's words](https://tokenharbor.ai/terms)).

### [AMD Radeon Cloud Token Factory](https://mvalentsev.github.io/awesome-free-ai-coding/providers/amd-token-factory/)

🔌 LLM APIs with free tier · no card · provisional since 2026-11-18 · last probe 2026-11-30 · listed since 2026-12-02

Free shared model API on AMD Radeon GPUs, with a recurring account-specific daily usage allowance

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Shared API usage: Daily points allowance: see your account for values per account. 00:00 Beijing time

Typical gateway limit: 20 requests/minute per account (typical; current limits are returned in response headers)

Typical platform limit: 30 requests/minute; 8 requests at once per key (typical; current limits are returned in response headers)

China-site AMD AI Developer Program account and API key required. Registration asks for name, email and phone, with email or phone verification; some accounts need approval before receiving a key. Points meter shared API usage, carry no monetary value and are separate from GPU-instance credits. All models share the daily cap and rate limits; response headers and the usage endpoint report current allowances. For evaluation, prototyping and development; production workloads and reselling access are prohibited. Prompts and outputs are logged for two days, with longer retention for abuse or legal investigations; metadata is retained longer.

</details>

- Base URL: `https://developer.amd.com.cn/radeon/api/v1`
- Key: `AMD_TOKEN_FACTORY_API_KEY` — get one at <https://developer.amd.com.cn/login?source=bjOVsdlfc>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://developer.amd.com.cn/radeon/api`
- Callable ids: `MiMo-V2.6-Flash`
- What you send is not used to train models ([the vendor's words](https://amd-aim.github.io/radeon-cloud-docs/api/terms/)).

## Rows that listed it before

- [Cline](https://mvalentsev.github.io/awesome-free-ai-coding/providers/cline/) — listed 2026-10-07 to 2026-10-21

## Related models

- [`mimo-v2.6-pro`](https://mvalentsev.github.io/awesome-free-ai-coding/models/mimo-v2.6-pro/) — free at AIHubMix (free models)
- [`mimo-v2-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/mimo-v2-flash/) — free at AIHubMix (free models)

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
