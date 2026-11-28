---
layout: default
title: 'beam-1.0 free: 4 providers, limits and ids, provider probes 2026-11-26'
description: beam-1.0 is served free by opencode, Kilo Code, Freebuff and Vercel AI Gateway. Vercel AI Gateway asks for a card on file, the rest for none; Kilo Code answers with no account at all. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/beam-1.0/
last_modified_at: 2026-11-28
crumb: beam-1.0
---

{% raw %}

# Where beam-1.0 is free

**4 rows on the list serve `beam-1.0` free:** opencode, Kilo Code, Freebuff and Vercel AI Gateway. Vercel AI Gateway asks for a card on file, the rest for none; Kilo Code answers with no account at all. The providers' last scheduled probes were on 2026-11-26; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [opencode](https://mvalentsev.github.io/awesome-free-ai-coding/providers/opencode/)

🤖 Coding agents & CLIs · no card · last probe 2026-11-26 · listed since 2026-11-10

Open-source coding agent whose opencode Zen gateway prices a rotating set of models at zero — inside OpenCode only, no sign-in; any provider via BYOK

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Free model usage: Usage allowance: amount not published (period not published); scope not published

Free models work only inside OpenCode; other clients receive `403 FreeTierError: OpenCode's free tier can only be used from within OpenCode`. Use `opencode/<model-id>` and select the Free variant. Offers rotate; each named free offer is "available on OpenCode for a limited time". Collected free-model data may improve models; NVIDIA offers are trial-only and exclude personal or confidential data. Flint 40B Free allows training and retains data for 30 days. Beam Free's provider does not train on inputs and retains them for 30 days; its listed territorial exclusions include Russia. Hy4 flash Free's provider states zero retention and no training on your data.

</details>

- No API endpoint to paste: this row is a tool you install or sign in to.
- In opencode's own model list: `Beam Free`
- What you send may be used to train or improve models ([the vendor's words](https://opencode.ai/v2/docs/console/models/)).

### [Kilo Code](https://mvalentsev.github.io/awesome-free-ai-coding/providers/kilo-code/)

🤖 Coding agents & CLIs · no card · not offered in Iran, Syria, Cuba and 1 more place · last probe 2026-11-26 · listed since 2026-11-26

Open-source coding agent with an Auto Free mode and a keyless OpenAI-compatible gateway, alongside BYOK and local models

- Limits, in the vendor's words: 200 requests/hour per IP

The free-model lineup rotates. Auto Free routes over the free models in the catalog's autoRouting list. Other models use pay-as-you-go credits or a Kilo Pass subscription.
- Base URL: `https://api.kilo.ai/api/gateway`
- Key: none — the lane is anonymous
- Codex CLI: [`configs/codex/kilo-code.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/kilo-code.config.toml) — copy it to `~/.codex/`, then `codex -p kilo-code -m reflection/beam-free`
- Callable ids: `reflection/beam-free`
- What you send may be used to train or improve models ([the vendor's words](https://api.kilo.ai/api/gateway/models)).

### [Freebuff](https://mvalentsev.github.io/awesome-free-ai-coding/providers/freebuff/)

🤖 Coding agents & CLIs · no card · Beam 1.0: Free experimental model that uses none of your hours. · last probe 2026-11-26 · listed since 2026-11-28

Ad-funded coding agent for CLI, desktop, web, cloud and chat, with daily regional allowances and conditional free-session access

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Session-based limited mode: 6 one-hour sessions per day per account

The Free plan names DeepSeek V4.1 Flash variants. “Accounts created before November 3 keep their other models until those are retired.” Available models depend on the app, account and access level. “Promotional prices are temporary, and any price may change.” “Freebuff collects prompts, messages, code, files, repository data, and agent traces when you use features that need them”. Check the balance and picker in your app. “We also share a hashed form of a verified number with advertising and measurement providers, as described in Personalized Advertising above, unless you have opted out of ad personalization or your browser sends a Global Privacy Control signal.”

Daily allowance — the United States, Canada, the United Kingdom, Australia, New Zealand, Ireland, Norway, Sweden, Denmark, Finland, the Netherlands, Austria, Luxembourg, Iceland, Germany, France, Spain, Italy, Portugal, Belgium, Switzerland, Liechtenstein, Malta, South Korea: 30 hours per day; Other countries: 5 hours per day; VPN or proxy: 4 hours per day.

Check your account's picker for current model hour prices. Solar Pro 4: shared daily hours; available in limited mode; Solar Mini 4: shared daily hours; available in limited mode; MiMo v2.6 Flash Fast: shared daily hours; available in limited mode; DeepSeek V4.1 Flash: shared daily hours; available in limited mode; DeepSeek V4.1 Flash Fast: shared daily hours; available in limited mode; DeepSeek V4.1 Flash Efficient: shared daily hours; available in limited mode; Beam 1.0: unmetered offer; available in limited mode; Nemotron 3.5 Lightning: unmetered offer; available in limited mode; Glyph Cluster: unmetered offer; available in limited mode; GPT-6 Luna: paid plan; Muse Spark 1.3: paid plan; Muse Ember: paid plan; Claude Haiku 5.5 · 100k context: paid plan; GPT-6.1 Terra: paid plan; GLM 5.3 Flash: offer ended 2026-11-06 05:00+00:00; Gemini 4 Argon: offer ended 2026-10-27 UTC; Gemini 3.8 Flash: offer ended 2026-10-27 UTC; MiMo 2.6 Pro: offer ended 2026-10-29 UTC; GPT-6.1 Sol: offer ended 2026-11-04 UTC; DeepSeek V4.1 Flash Fast 10/17: offer ended 2026-11-08 UTC; Gemini 3.1 Flash Lite: specialist tasks only.

Your balance is measured in hours. GPT-6 Luna, Muse Spark 1.3, Muse Ember, Claude Haiku 5.5 · 100k context: These models require a paid plan for newer accounts; earlier accounts retain eligible selections until retirement. (source: https://freebuff.com/plans). GPT-6.1 Terra: OpenAI's model, on paid plans, two sessions a day. MiMo v2.6 Flash Fast: MiMo v2.6 Flash Fast remains admitted for saved selections, but no picker lists it. (source: https://raw.githubusercontent.com/CodebuffAI/codebuff/main/common/src/constants/freebuff-model-retirement-schedule.ts). Gemini 3.1 Flash Lite handles specialist tasks such as file finding and research. Beam 1.0: Free experimental model that uses none of your hours. Nemotron 3.5 Lightning: Free experimental model that uses none of your hours. Glyph Cluster: Free experimental model that uses none of your hours.

DeepSeek V4.1 Flash Fast is the default at full access. At limited access the default is DeepSeek V4.1 Flash Efficient, or DeepSeek V4.1 Flash with a paid plan. Daily hours refill at midnight in your local timezone and unused daily hours do not carry over. Older app versions show the same balance as Freebucks, five to an hour. (source: https://freebuff.com/llms.txt).

</details>

- No API endpoint to paste: this row is a tool you install or sign in to.
- What you send may be used to train or improve models ([the vendor's words](https://freebuff.com/llms.txt)).

### [Vercel AI Gateway](https://mvalentsev.github.io/awesome-free-ai-coding/providers/vercel-ai-gateway/)

🧭 Aggregators (one key, many providers) · card required · last probe 2026-11-26 · listed since 2026-10-30

OpenAI-compatible model gateway with recurring free credit after adding a payment method, plus separate zero-priced model routes

- Limits, in the vendor's words: Beam launch offer: Usage allowance: amount not published (period not published); scope not published (The free route stops at the end of the launch offer; the end date and numerical allowance are unpublished.); for `reflection/beam-free`

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Gateway credit: $5/month per team

Free credit rate limits: Requests allowance: amount not published (period not published); scope not published (Limits apply per model.)

A team must add a valid payment method before using free credit; otherwise requests return `403 customer_verification_required`. Credit spends at provider list rates and excludes BYOK. Buying credit ends the monthly free credit. Zero-priced model routes remain a separate free mode and do not spend that balance. Use their exact free IDs: a similarly named route without its free suffix can be metered. Ampersand inputs and outputs may be used for model training under its provider privacy notice.

</details>

- Base URL: `https://ai-gateway.vercel.sh/v1`
- Key: `VERCEL_AI_GATEWAY_API_KEY` — get one at <https://vercel.com/dashboard/ai-gateway/api-keys>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://ai-gateway.vercel.sh`
- Codex CLI: [`configs/codex/vercel-ai-gateway.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/vercel-ai-gateway.config.toml) — copy it to `~/.codex/`, then `codex -p vercel-ai-gateway -m reflection/beam-free`; Codex's base is `https://ai-gateway.vercel.sh/codex/v1`; set up on the lane by the vendor's own page, <https://vercel.com/docs/ai-gateway/coding-agents/openai-codex>: "Point Codex at its own compatibility endpoint"
- Callable ids: `reflection/beam-free`
- What you send may be used to train or improve models unless you turn that off ([the vendor's words](https://vercel.com/docs/ai-gateway/security-and-compliance/disallow-prompt-training)).

## Rows that listed it before

- [Cline](https://mvalentsev.github.io/awesome-free-ai-coding/providers/cline/) — listed 2026-11-05 to 2026-11-21
- [Nous Portal (Hermes Agent)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/nous-portal/) — listed 2026-11-02 to 2026-11-17
- [LLMTR](https://mvalentsev.github.io/awesome-free-ai-coding/providers/llmtr/) — listed 2026-10-17 to 2026-10-22

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
