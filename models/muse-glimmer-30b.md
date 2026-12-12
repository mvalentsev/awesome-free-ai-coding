---
layout: default
title: 'muse-glimmer-30b free: 1 provider, limits and ids, provider probes 2026-12-10'
description: muse-glimmer-30b is served free by NVIDIA NIM (build.nvidia.com). It asks for no card. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/muse-glimmer-30b/
last_modified_at: 2026-12-12
crumb: muse-glimmer-30b
---

{% raw %}

# Where muse-glimmer-30b is free

**One row on the list serves `muse-glimmer-30b` free:** NVIDIA NIM (build.nvidia.com). It asks for no card. The provider's last scheduled probe was on 2026-12-10; its offer is rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [NVIDIA NIM (build.nvidia.com)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/nvidia-nim/)

🔌 LLM APIs with free tier · no card · not offered in Russia, Pakistan, Bangladesh and 11 more places · last probe 2026-12-10 · listed since 2026-09-24

Free endpoints for the models build.nvidia.com marks "Free Endpoint", open-weight models from several labs among them, called with a free NVIDIA Developer Program key at integrate.api.nvidia.com/v1 (OpenAI-compatible)

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Published ceiling: 40 requests/minute; 10,000 requests/day per account

No card, but an API key requires an NVIDIA Developer Program account and phone verification in a supported country. Published ceilings can vary by model and traffic can cause throttling. Vendor forum reports describe new personal keys that can list models but receive 404 on chat calls; an issued key alone does not establish working inference. Model pages identify available and deprecated endpoints; copy current IDs from the catalog.

</details>

- Base URL: `https://integrate.api.nvidia.com/v1`
- Key: `NVIDIA_NIM_API_KEY` — get one at <https://build.nvidia.com>
- Callable ids: `meta/muse-glimmer-30b`
- What you send may be used to train or improve models ([the vendor's words](https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b)).

## Rows that listed it before

- [Routeway](https://mvalentsev.github.io/awesome-free-ai-coding/providers/routeway/) — listed 2026-09-14 to 2026-12-11
- [Requesty](https://mvalentsev.github.io/awesome-free-ai-coding/providers/requesty/) — listed 2026-09-17 to 2026-12-11
- [LLMTR](https://mvalentsev.github.io/awesome-free-ai-coding/providers/llmtr/) — listed 2026-11-17 to 2026-11-23

## Related models

- [`muse-ember-1.1`](https://mvalentsev.github.io/awesome-free-ai-coding/models/muse-ember-1.1/) — free at Vercel AI Gateway (until 2026-12-15)

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
