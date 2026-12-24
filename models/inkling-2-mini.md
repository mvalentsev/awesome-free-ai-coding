---
layout: default
title: 'inkling-2-mini free: 3 providers, limits and ids, provider probes 2026-12-23 or later'
description: inkling-2-mini is served free by NVIDIA NIM (build.nvidia.com), LLMTR and Destiny. None asks for a card. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/inkling-2-mini/
last_modified_at: 2026-12-24
crumb: inkling-2-mini
---

{% raw %}

# Where inkling-2-mini is free

**3 rows on the list serve `inkling-2-mini` free:** NVIDIA NIM (build.nvidia.com), LLMTR and Destiny. None asks for a card. The providers' last scheduled probes were on 2026-12-23 or later; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [NVIDIA NIM (build.nvidia.com)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/nvidia-nim/)

🔌 LLM APIs with free tier · no card · not offered in Russia, Pakistan, Bangladesh and 11 more places · last probe 2026-12-24 · listed since 2026-12-23

Free endpoints for the models build.nvidia.com marks "Free Endpoint", open-weight models from several labs among them, called with a free NVIDIA Developer Program key at integrate.api.nvidia.com/v1 (OpenAI-compatible)

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Published ceiling: 40 requests/minute; 10,000 requests/day per account

No card, but an API key requires an NVIDIA Developer Program account and phone verification in a supported country. Published ceilings can vary by model and traffic can cause throttling. Vendor forum reports describe new personal keys that can list models but receive 404 on chat calls; an issued key alone does not establish working inference. NVIDIA labels Inkling 2 Mini and Small as free, but its catalog also flags both as unavailable. Check access before relying on them.

</details>

- Base URL: `https://integrate.api.nvidia.com/v1`
- Key: `NVIDIA_NIM_API_KEY` — get one at <https://build.nvidia.com>
- Callable ids: `thinkingmachines/inkling-2-mini`
- What you send may be used to train or improve models ([the vendor's words](https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b)).

### [LLMTR](https://mvalentsev.github.io/awesome-free-ai-coding/providers/llmtr/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-24 · listed since 2026-12-17

Turkish OpenAI-compatible gateway with free models on a zero balance and dated previews; some previews require a previous top-up

- Limits, in the vendor's words: Some free chat routes are available with zero balance before a top-up. Paid use is prepaid; an 8% margin applies once at top-up, not to model prices. Prompt and response bodies are not permanently written to the usage and billing database.
- Base URL: `https://llmtr.com/v1`
- Key: `LLMTR_API_KEY` — get one at <https://llmtr.com/dashboard/api-keys>
- Callable ids: `thinkingmachines/inkling-2-mini-free`
- What you send may be used to train or improve models ([the vendor's words](https://llmtr.com/en/blog/veri-egitim-riski-olmadan-coklu-llm-gateway)).

### [Destiny](https://mvalentsev.github.io/awesome-free-ai-coding/providers/destiny/)

🤖 Coding agents & CLIs · no card · last probe 2026-12-23 · listed since 2026-12-14

Native Apple Silicon coding workspace with bundled local models for chat and refactoring existing repositories.

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Free plan: 1 task at once per service plan

Requires Apple Silicon and macOS 15.0 or later. The starter model works without sign-in. Sign in for free to use local specialist models. For local Qwen4 the hardware guide specifies "24 GB–128 GB+ unlocks Qwen4-35B-A3B". Web runs have separate allowances. The Mac app also offers a separate "no-card 14-day trial". The starter model's license permits "royalty-free commercial use strictly below $10,000,000 USD combined annual revenue".

</details>

- No API endpoint to paste: this row is a tool you install or sign in to.

## Related models

- [`inkling-2-small`](https://mvalentsev.github.io/awesome-free-ai-coding/models/inkling-2-small/) — free at NVIDIA NIM (build.nvidia.com) and TheGitAI

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
