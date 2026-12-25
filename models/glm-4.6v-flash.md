---
layout: default
title: 'glm-4.6v-flash free: 3 providers, limits and ids, provider probes 2026-12-24'
description: glm-4.6v-flash is served free by Z.ai (Zhipu GLM), NovAI and CrowLLM (free models). None asks for a card. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/glm-4.6v-flash/
last_modified_at: 2026-12-25
crumb: glm-4.6v-flash
---

{% raw %}

# Where glm-4.6v-flash is free

**3 rows on the list serve `glm-4.6v-flash` free:** Z.ai (Zhipu GLM), NovAI and CrowLLM (free models). None asks for a card. The providers' last scheduled probes were on 2026-12-24; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [Z.ai (Zhipu GLM)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/zai-glm/)

🔌 LLM APIs with free tier · no card · last probe 2026-12-24 · listed since 2026-08-14

Free text and vision models on the OpenAI-compatible GLM Flash API

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Free Flash models: Usage allowance: amount not published (period not published) per account

Input and output are free for the listed models. Free cached storage alone does not cover inference on the flagship models. No numerical usage allowance is published. API terms allow training for safety, abuse prevention, feedback and troubleshooting.

</details>

- Base URL: `https://api.z.ai/api/paas/v4`
- Key: `ZAI_GLM_API_KEY` — get one at <https://z.ai/manage-apikey/apikey-list>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://api.z.ai/api/anthropic`
- Callable ids: `glm-4.6v-flash`
- What you send may be used to train or improve models ([the vendor's words](https://docs.z.ai/legal-agreement/terms-of-use)).

### [NovAI](https://mvalentsev.github.io/awesome-free-ai-coding/providers/novai/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-24 · listed since 2026-11-05

Hong Kong OpenAI-compatible gateway with a recurring free allowance on selected text and vision models, separate from its signup credit

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Shared free-model calls: 10 requests/day per account (before the first completed top-up). 00:00 UTC+8

5 requests/minute per account (before the first completed top-up)

Separate signup credit: $2 once per account (valid for 14 days)

Free chat calls: Unmetered requests per account (after any completed top-up; upstream provider limits still apply)

The daily allowance is shared across free chat, image and video models; media keep separate caps after a top-up. Calls at a cap return 429 until reset. An email account and API key are required. Signup accepts selected email providers and is screened for abuse. Paid models and top-ups are optional. The gateway says it does not store or train on prompts; upstream providers apply their own policies. Users must be at least 18.

</details>

- Base URL: `https://aiapi-pro.com/v1`
- Key: `NOVAI_API_KEY` — get one at <https://aiapi-pro.com/register.html>
- Callable ids: `glm-4.6v-flash`

### [CrowLLM (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/crowllm/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-24 · listed since 2026-12-25

Free OpenAI-compatible Chat Completions with an account API key

- Limits, in the vendor's words: The Free account queues requests with a low request ceiling and no burst headroom. The free model cards specify no credit card and no trial timer. Other models in the same account group may be metered.
- Base URL: `https://crowllm.com/v1`
- Key: `CROWLLM_API_KEY` — get one at <https://crowllm.com/keys>
- Callable ids: `glm-4.6v-flash:free`

## Rows that listed it before

- [Vercel AI Gateway](https://mvalentsev.github.io/awesome-free-ai-coding/providers/vercel-ai-gateway/) — listed 2026-08-14 to 2026-08-20

## Related models

- [`glm-5.4`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-5.4/) — free at AIHubMix (free models) and ZCode (Z.ai)
- [`glm-5.3-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-5.3-flash/) — free at NVIDIA NIM (build.nvidia.com), AIHubMix (free models), TheGitAI, AMD Radeon Cloud Token Factory, ZCode (Z.ai), FreeInference (Harvard SEAS), OrcaRouter (free models) and BeatAPI (free models)
- [`glm-4.6`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-4.6/) — free at AIHubMix (free models)
- [`glm-4.7`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-4.7/) — free at AIHubMix (free models)
- [`glm-4.7-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-4.7-flash/) — free at AIHubMix (free models), Z.ai (Zhipu GLM), Kiosapi.id, NovAI and MegaNova (requires $1 top-up)
- [`glm-5`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-5/) — free at Kiro and AIHubMix (free models)
- [`glm-5-turbo`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-5-turbo/) — free at AIHubMix (free models)
- [`glm-5.1`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-5.1/) — free at AIHubMix (free models) and Alibaba Cloud Model Studio (DashScope, international) (existing quota only)
- [`glm-5.2`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-5.2/) — free at AIHubMix (free models), AtomCode and Alibaba Cloud Model Studio (DashScope, international) (existing quota only)
- [`glm-5.3`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-5.3/) — free at AIHubMix (free models) and Alibaba Cloud Model Studio (DashScope, international) (existing quota only)

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
