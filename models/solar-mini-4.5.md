---
layout: default
title: 'solar-mini-4.5 free: 3 providers, limits and ids, provider probes 2026-12-28'
description: solar-mini-4.5 is served free by Kilo Code, Freebuff and Nous Portal (Hermes Agent). None asks for a card; Kilo Code answers with no account at all. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/solar-mini-4.5/
last_modified_at: 2026-12-31
crumb: solar-mini-4.5
---

{% raw %}

# Where solar-mini-4.5 is free

**3 rows on the list serve `solar-mini-4.5` free:** Kilo Code, Freebuff and Nous Portal (Hermes Agent). None asks for a card; Kilo Code answers with no account at all. The providers' last scheduled probes were on 2026-12-28; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [Kilo Code](https://mvalentsev.github.io/awesome-free-ai-coding/providers/kilo-code/)

🤖 Coding agents & CLIs · no card · not offered in Iran, Syria, Cuba and 1 more place · last probe 2026-12-28 · listed since 2026-12-31

Open-source coding agent with an Auto Free mode and a keyless OpenAI-compatible gateway, alongside BYOK and local models

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Anonymous: Requests allowance: amount not published (period not published) per IP

Signed in: Requests allowance: amount not published (period not published) per account

Free models share a request allowance. If the gateway returns HTTP 429 with `x-should-retry: false`, wait before retrying. Auto Free chooses from the rotating autoRouting list. Other models use pay-as-you-go credits or a Kilo Pass subscription.

</details>

- Base URL: `https://api.kilo.ai/api/gateway`
- Key: none — the lane is anonymous
- Codex CLI: [`configs/codex/kilo-code.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/kilo-code.config.toml) — copy it to `~/.codex/`, then `codex -p kilo-code -m upstage/solar-mini-4-5-free`
- Callable ids: `upstage/solar-mini-4-5-free`
- What you send may be used to train or improve models ([the vendor's words](https://api.kilo.ai/api/gateway/models)).

### [Freebuff](https://mvalentsev.github.io/awesome-free-ai-coding/providers/freebuff/)

🤖 Coding agents & CLIs · no card · Unmetered offer · last probe 2026-12-28 · listed since 2026-12-18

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

### [Nous Portal (Hermes Agent)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/nous-portal/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-28 · listed since 2026-12-18

Nous Research's inference portal with a $0 Free plan for :free models, accessible through an OpenAI-compatible API and Hermes Agent

- Limits, in the vendor's words: Free API: 50 requests/minute; 500,000 tokens/minute; scope not published

In Hermes Agent, choose a model from the Free list. Paid plans include Hermes usage, but API keys draw on credits for priced models. The API guide says to add credits or activate a subscription before creating a key. Check whether your account can issue one on Free.
- Base URL: `https://inference-api.nousresearch.com/v1`
- Key: `NOUS_PORTAL_API_KEY` — get one at <https://portal.nousresearch.com>
- Callable ids: `upstage/solar-mini-4-5:free`
- What you send may be used to train or improve models unless you turn that off ([the vendor's words](https://portal.nousresearch.com/privacy)).

## Related models

- [`solar-pro-4`](https://mvalentsev.github.io/awesome-free-ai-coding/models/solar-pro-4/) — free at Freebuff (Unmetered offer) and Upstage (Solar API) (until 2027-03-31 23:00+09:00)

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
