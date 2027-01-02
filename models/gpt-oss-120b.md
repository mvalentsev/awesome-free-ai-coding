---
layout: default
title: 'gpt-oss-120b free: 4 providers, limits and ids, provider probes 2026-12-31'
description: gpt-oss-120b is served free by Groq, Vaaya, Regolo AI and OVHcloud AI Endpoints. None asks for a card; OVHcloud AI Endpoints answers with no account at all. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/gpt-oss-120b/
last_modified_at: 2027-01-02
crumb: gpt-oss-120b
---

{% raw %}

# Where gpt-oss-120b is free

**4 rows on the list serve `gpt-oss-120b` free:** Groq, Vaaya, Regolo AI and OVHcloud AI Endpoints. None asks for a card; OVHcloud AI Endpoints answers with no account at all. The providers' last scheduled probes were on 2026-12-31; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [Groq](https://mvalentsev.github.io/awesome-free-ai-coding/providers/groq-free/)

🔌 LLM APIs with free tier · no card · last probe 2026-12-31 · listed since 2026-09-25

Fast inference against a free plan Groq publishes as a per-model rate table

- Limits, in the vendor's words: Coding models: 10 requests/minute; 100 requests/day; 8,000 tokens/minute; 200,000 tokens/day per organization per model; for `openai/gpt-oss-120b`

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: These are the Free Plan limits for the coding models, shared by keys in the same organization. Classifiers, guardrails, speech and voice models have separate limits; their API examples do not establish free coding-model eligibility. Groq calls the table "a high level summary and there may be exceptions"; the account limits page gives the exact values.

</details>

- Base URL: `https://api.groq.com/openai/v1`
- Key: `GROQ_API_KEY` — get one at <https://console.groq.com/keys>
- Callable ids: `openai/gpt-oss-120b`
- What you send is not used to train models ([the vendor's words](https://console.groq.com/docs/legal/services-agreement)).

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
- Callable ids: `openai/gpt-oss-120b:free`
- What you send is not used to train models ([the vendor's words](https://vaaya.ai/free-llm-api)).

### [Regolo AI](https://mvalentsev.github.io/awesome-free-ai-coding/providers/regolo/)

🎁 Trials (no card when possible) · no card · last probe 2026-12-31 · listed since 2026-09-25

EU (Italian) zero-retention inference; a month of full model access on a daily token allowance, no card

- Limits, in the vendor's words: 30-day trial: 1,000,000 tokens/day per account

The trial covers "All Core Models" and requires no card. "Full access for 30 days, then choose a plan". "Fair usage throttling applies". The daily token allowance ends with the trial.
- Base URL: `https://api.regolo.ai/v1`
- Key: `REGOLO_API_KEY` — get one at <https://dashboard.regolo.ai>
- Callable ids: `gpt-oss-120b`
- What you send is not used to train models ([the vendor's words](https://regolo.ai/faq/)).

### [OVHcloud AI Endpoints](https://mvalentsev.github.io/awesome-free-ai-coding/providers/ovh-ai-endpoints/)

🔌 LLM APIs with free tier · no card · last probe 2026-12-31 · listed since 2026-09-25

EU-hosted serverless API for open models, with anonymous OpenAI-compatible access and no signup, key or card

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Anonymous lane: 2 requests/minute sharing scope disputed

The documentation attributes the anonymous cap to IP and model. Tests on 2026-09-24 instead observed callers sharing a model's anonymous capacity, so its effective sharing scope remains disputed. Anonymous requests can receive 429 before a caller has spent the documented cap. Authenticated API keys are metered per token and use the paid project/model limits; they do not create a larger free allowance.

</details>

- Base URL: `https://oai.endpoints.kepler.ai.cloud.ovh.net/v1`
- Key: none — the lane is anonymous
- Callable ids: `gpt-oss-120b`
- What you send is not used to train models ([the vendor's words](https://www.ovhcloud.com/en/public-cloud/ai-endpoints/)).

## Rows that listed it before

- [Google Antigravity](https://mvalentsev.github.io/awesome-free-ai-coding/providers/antigravity/) — listed 2026-09-25 to 2026-12-01

## Related models

- [`gpt-6-luna`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gpt-6-luna/) — free at Codex (ChatGPT Free)
- [`gpt-oss-20b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gpt-oss-20b/) — free at Groq, Vaaya and Regolo AI

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
