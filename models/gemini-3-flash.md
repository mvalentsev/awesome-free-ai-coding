---
layout: default
title: 'gemini-3-flash free: 2 providers, limits and ids, provider probes 2026-12-04 or later'
description: gemini-3-flash is served free by Google AI Studio (Gemini API) and Gemini Enterprise Agent Platform express mode (formerly Vertex AI). None asks for a card. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/gemini-3-flash/
last_modified_at: 2026-12-08
crumb: gemini-3-flash
---

{% raw %}

# Where gemini-3-flash is free

**2 rows on the list serve `gemini-3-flash` free:** Google AI Studio (Gemini API) and Gemini Enterprise Agent Platform express mode (formerly Vertex AI). None asks for a card. The providers' last scheduled probes were on 2026-12-04 or later; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [Google AI Studio (Gemini API)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/google-ai-studio/)

🔌 LLM APIs with free tier · no card · not offered in mainland China, Russia, Hong Kong and 12 more places · last probe 2026-12-07 · listed since 2026-09-25

Free tier on the Gemini API, priced model by model rather than as one account quota

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Usage allowance: see your account for values (period not published) per project per model

Free eligibility is priced per model. The current Flash, Flash-Lite and Gemma rows have a free input/output column; Gemini 3.1 Pro Preview and Omni Flash do not. For Gemini 2.5 Flash-Lite, Google is "limiting access to the 2.5 models to users who have actively used them in the past". Actual rate limits are visible after signing in to AI Studio. Unpaid usage may improve Google products. In the EEA, Switzerland and the UK, Paid Services data-use terms exclude training and "apply to all Services, including Google AI Studio and unpaid quota in the Gemini API". Google permits "only Paid Services when making API Clients available to users" in those regions. Context caching is free on the Flash models and unavailable on the Flash-Lite ones.

</details>

- Base URL: `https://generativelanguage.googleapis.com/v1beta/openai/`
- Key: `GOOGLE_AI_STUDIO_API_KEY` — get one at <https://aistudio.google.com/apikey>
- Callable ids: `gemini-3-flash-preview`
- What you send may be used to train or improve models ([the vendor's words](https://ai.google.dev/gemini-api/terms)).

### [Gemini Enterprise Agent Platform express mode (formerly Vertex AI)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/vertex-ai-express/)

🎁 Trials (no card when possible) · no card · last probe 2026-12-04 · listed since 2026-09-23

Google Cloud's express mode: an API key and 90 days of Gemini models within the free tier's quotas, with no billing information, for a new Google Cloud user on a @gmail.com account

- Limits, in the vendor's words: Preview Gemini models: Per-minute requests allowance: amount varies per project per model (Free express trial lasts up to 90 days); for `gemini-3.1-pro-preview`, `gemini-3-flash-preview`

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Preview models: Per-minute requests allowance: amount varies per project per model

The free express trial is for new Google Cloud users and requires no billing information. Stable and Preview model rate policies differ; enabling billing is necessary after the trial. Existing Google Cloud accounts do not get this offer. The separate $300 Cloud Free Trial needs a payment method. Express is Preview and may not process personal data. The Express model list still names gemini-2.5-flash-lite, while its Cloud model card gives a retirement date of "October 20, 2026". The documents give conflicting information about its current availability in Express.

</details>

- Base URL: `https://aiplatform.googleapis.com/v1` (not OpenAI-shaped)
- Key: `VERTEX_AI_EXPRESS_API_KEY` — get one at <https://console.cloud.google.com/expressmode>
- Callable ids: `gemini-3-flash-preview`
- What you send is not used to train models ([the vendor's words](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/zero-data-retention)).

## Related models

- [`gemini-3.5-flash-lite`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemini-3.5-flash-lite/) — free at Google AI Studio (Gemini API)
- [`gemini-2.5-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemini-2.5-flash/) — free at Gemini Enterprise Agent Platform express mode (formerly Vertex AI)
- [`gemini-2.5-pro`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemini-2.5-pro/) — free at Gemini Enterprise Agent Platform express mode (formerly Vertex AI)
- [`gemini-3.1-flash-lite`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemini-3.1-flash-lite/) — free at Google AI Studio (Gemini API)
- [`gemini-3.1-pro`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemini-3.1-pro/) — free at Gemini Enterprise Agent Platform express mode (formerly Vertex AI)
- [`gemini-3.6-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemini-3.6-flash/) — free at Google AI Studio (Gemini API)
- [`gemini-3.8-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemini-3.8-flash/) — free at Google AI Studio (Gemini API)
- [`gemini-4-hydrogen`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemini-4-hydrogen/) — free at Google AI Studio (Gemini API) and Google Antigravity

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
