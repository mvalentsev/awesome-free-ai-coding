---
layout: default
title: 'beam-1.0 free: 2 providers, limits and ids, provider probes 2026-12-28'
description: beam-1.0 is served free by Freebuff and Vercel AI Gateway. Vercel AI Gateway asks for a card on file, the rest for none. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/beam-1.0/
last_modified_at: 2026-12-28
crumb: beam-1.0
---

{% raw %}

# Where beam-1.0 is free

**2 rows on the list serve `beam-1.0` free:** Freebuff and Vercel AI Gateway. Vercel AI Gateway asks for a card on file, the rest for none. The providers' last scheduled probes were on 2026-12-28; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [Freebuff](https://mvalentsev.github.io/awesome-free-ai-coding/providers/freebuff/)

🤖 Coding agents & CLIs · no card · Unmetered offer · last probe 2026-12-28 · listed since 2026-11-28

Ad-funded coding agent for CLI, desktop, web, cloud and chat, with a daily hour allowance and a choice of free models.

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: “Displayed allowances are for full access. Sign in to confirm your account’s allowance.” “Accounts created before November 3 keep their other models until those are retired.” “Your daily hours reset at midnight in your local timezone.” The terms allow identity checks “at any time”. Once you accept the identity lock, your ID stays tied to that account even after deletion. The privacy policy describes optional ID checks to confirm your country over a VPN or proxy. Freebuff says it “disabled that self-serve ID verification flow”. Free access can require SMS verification. Freebuff shares a hashed phone number with advertising and measurement providers unless you opt out of personalized ads or send a Global Privacy Control signal. For ad targeting, apps may “automatically review project files” and collect “text you type before sending it”. Freebuff says it does not send project files to advertisers. For some models, Freebuff and the model provider may train on your project data, including prompts and agent traces. Freebuff may also “share, license, or sell it to third parties”.

Daily allowance — the United States, Canada, the United Kingdom, Australia, New Zealand, Ireland, Norway, Sweden, Denmark, Finland, the Netherlands, Austria, Luxembourg, Iceland, Germany, Switzerland, France, Spain, Italy, Portugal, Belgium, Liechtenstein, Malta, South Korea: 30 hours per day; Other countries: amount not published (hours per day); VPN or proxy: amount not published (hours per day).

Hour estimates use the full-access allowance on one model. Solar Pro 4: unmetered offer; available in limited mode; Solar Mini 4.5: unmetered offer; available in limited mode; MiMo v2.6 Flash Fast: shared daily hours; available in limited mode; DeepSeek V4.1 Flash: shared daily hours; 15 hours with the whole allowance; available in limited mode; DeepSeek V4.1 Flash Fast: shared daily hours; 10 hours with the whole allowance; available in limited mode; DeepSeek V4.1 Flash Efficient: shared daily hours; 30 hours with the whole allowance; available in limited mode; Beam 1.0: unmetered offer; available in limited mode; Nemotron 3.5 Lightning: unmetered offer; available in limited mode; Glyph Cluster: unmetered offer; available in limited mode; GPT-6 Luna: paid plan; Muse Spark 1.3: paid plan; Muse Ember: paid plan; Claude Haiku 5.5 · 100k context: paid plan; GPT-6.1 Terra: paid plan; GLM 5.3 Flash: offer ended 2026-11-06 05:00+00:00; Gemini 4 Argon: offer ended 2026-10-27 UTC; Gemini 3.8 Flash: offer ended 2026-10-27 UTC; MiMo 2.6 Pro: offer ended 2026-10-29 UTC; GPT-6.1 Sol: offer ended 2026-11-04 UTC; DeepSeek V4.1 Flash Fast 10/17: offer ended 2026-11-08 UTC; Gemini 3.1 Flash Lite: specialist tasks only.

GPT-6 Luna, Muse Spark 1.3, Muse Ember, Claude Haiku 5.5 · 100k context: These models require a paid plan for newer accounts; earlier accounts retain eligible selections until retirement. (source: https://freebuff.com/plans). GPT-6.1 Terra: OpenAI's model, on paid plans, two sessions a day. MiMo v2.6 Flash Fast: MiMo v2.6 Flash Fast remains admitted for saved selections, but no picker lists it. (source: https://raw.githubusercontent.com/CodebuffAI/codebuff/main/common/src/constants/freebuff-model-retirement-schedule.ts). Gemini 3.1 Flash Lite handles specialist tasks such as file finding and research.

DeepSeek V4.1 Flash Fast is the default at full access. At limited access the default is DeepSeek V4.1 Flash Efficient, or DeepSeek V4.1 Flash with a paid plan. (source: https://freebuff.com/llms.txt).

</details>

- No API endpoint to paste: this row is a tool you install or sign in to.
- What you send may be used to train or improve models ([the vendor's words](https://freebuff.com/privacy-policy)).

### [Vercel AI Gateway](https://mvalentsev.github.io/awesome-free-ai-coding/providers/vercel-ai-gateway/)

🧭 Aggregators (one key, many providers) · card required · last probe 2026-12-28 · listed since 2026-10-30

OpenAI-compatible model gateway with recurring free credit after adding a payment method, plus separate zero-priced model routes

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Gateway credit: $5/month per team

Free credit rate limits: Requests allowance: amount not published (period not published); scope not published (Lower limit per model)

A team must add a valid payment method before using free credit; otherwise requests return `403 customer_verification_required`. Free credit covers eligible models at provider list rates. BYOK requires purchased credits. Buying credit ends the monthly free credit. Zero-priced model routes do not spend that balance. The FAQ says of a positive credit balance, "Every request needs one, including BYOK requests." Vercel lists a separate zero-priced Beam Contributor route under terms that say “Reflection may use prompts and outputs to improve its models.”

</details>

- Base URL: `https://ai-gateway.vercel.sh/v1`
- Key: `VERCEL_AI_GATEWAY_API_KEY` — get one at <https://vercel.com/dashboard/ai-gateway/api-keys>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://ai-gateway.vercel.sh`
- Codex CLI: [`configs/codex/vercel-ai-gateway.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/vercel-ai-gateway.config.toml) — copy it to `~/.codex/`, then `codex -p vercel-ai-gateway`; Codex's base is `https://ai-gateway.vercel.sh/codex/v1`; set up on the lane by the vendor's own page, <https://vercel.com/docs/ai-gateway/coding-agents/openai-codex>: "Uses the Responses API, which is the only wire protocol current Codex versions support"
- Callable ids: the row lists none for this model
- What you send may be used to train or improve models unless you turn that off ([the vendor's words](https://vercel.com/docs/ai-gateway/security-and-compliance/disallow-prompt-training)).

## Rows that listed it before

- [Kilo Code](https://mvalentsev.github.io/awesome-free-ai-coding/providers/kilo-code/) — listed 2026-10-31 to 2026-11-10, 2026-11-26 to 2026-12-17
- [opencode](https://mvalentsev.github.io/awesome-free-ai-coding/providers/opencode/) — listed 2026-11-10 to 2026-12-03
- [Cline](https://mvalentsev.github.io/awesome-free-ai-coding/providers/cline/) — listed 2026-11-05 to 2026-11-21
- [Nous Portal (Hermes Agent)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/nous-portal/) — listed 2026-11-02 to 2026-11-17
- [LLMTR](https://mvalentsev.github.io/awesome-free-ai-coding/providers/llmtr/) — listed 2026-10-17 to 2026-10-22

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
