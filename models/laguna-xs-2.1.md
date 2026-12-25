---
layout: default
title: 'laguna-xs-2.1 free: 2 providers, limits and ids, provider probes 2026-12-24'
description: laguna-xs-2.1 is served free by NVIDIA NIM (build.nvidia.com) and CrowLLM (free models). None asks for a card. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/laguna-xs-2.1/
last_modified_at: 2026-12-25
crumb: laguna-xs-2.1
---

{% raw %}

# Where laguna-xs-2.1 is free

**2 rows on the list serve `laguna-xs-2.1` free:** NVIDIA NIM (build.nvidia.com) and CrowLLM (free models). None asks for a card. The providers' last scheduled probes were on 2026-12-24; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [NVIDIA NIM (build.nvidia.com)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/nvidia-nim/)

🔌 LLM APIs with free tier · no card · not offered in Russia, Pakistan, Bangladesh and 11 more places · last probe 2026-12-24 · listed since 2026-09-22

Free endpoints for the models build.nvidia.com marks "Free Endpoint", open-weight models from several labs among them, called with a free NVIDIA Developer Program key at integrate.api.nvidia.com/v1 (OpenAI-compatible)

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Published ceiling: 40 requests/minute; 10,000 requests/day per account

No card, but an API key requires an NVIDIA Developer Program account and phone verification in a supported country. Published ceilings can vary by model and traffic can cause throttling. Vendor forum reports describe new personal keys that can list models but receive 404 on chat calls; an issued key alone does not establish working inference. NVIDIA labels Inkling 2 Mini and Small as free, but its catalog also flags both as unavailable. Check access before relying on them.

</details>

- Base URL: `https://integrate.api.nvidia.com/v1`
- Key: `NVIDIA_NIM_API_KEY` — get one at <https://build.nvidia.com>
- Callable ids: `poolside/laguna-xs-2.1`
- What you send may be used to train or improve models ([the vendor's words](https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b)).

### [CrowLLM (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/crowllm/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-24 · listed since 2026-12-25

Free OpenAI-compatible Chat Completions with an account API key

- Limits, in the vendor's words: The Free account queues requests with a low request ceiling and no burst headroom. The free model cards specify no credit card and no trial timer. Other models in the same account group may be metered.
- Base URL: `https://crowllm.com/v1`
- Key: `CROWLLM_API_KEY` — get one at <https://crowllm.com/keys>
- Callable ids: `laguna-xs-2.1:free`

## Rows that listed it before

- [Kilo Code](https://mvalentsev.github.io/awesome-free-ai-coding/providers/kilo-code/) — listed 2026-08-11 to 2026-11-01
- [AIHubMix (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/aihubmix/) — listed 2026-09-24 to 2026-11-01
- [OpenRouter (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/openrouter-free/) — listed 2026-09-24 to 2026-11-01
- [Nous Portal (Hermes Agent)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/nous-portal/) — listed 2026-09-30 to 2026-11-01
- [LLMTR](https://mvalentsev.github.io/awesome-free-ai-coding/providers/llmtr/) — listed 2026-09-24 to 2026-10-27

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
