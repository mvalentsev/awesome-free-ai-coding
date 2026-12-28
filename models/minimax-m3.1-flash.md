---
layout: default
title: 'minimax-m3.1-flash free: 2 providers, limits and ids, provider probes 2026-12-24 or later'
description: minimax-m3.1-flash is served free by NVIDIA NIM (build.nvidia.com) and TheGitAI. None asks for a card. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/minimax-m3.1-flash/
last_modified_at: 2026-12-28
crumb: minimax-m3.1-flash
---

{% raw %}

# Where minimax-m3.1-flash is free

**2 rows on the list serve `minimax-m3.1-flash` free:** NVIDIA NIM (build.nvidia.com) and TheGitAI. None asks for a card. The providers' last scheduled probes were on 2026-12-24 or later; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [NVIDIA NIM (build.nvidia.com)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/nvidia-nim/)

🔌 LLM APIs with free tier · no card · not offered in Russia, Pakistan, Bangladesh and 11 more places · last probe 2026-12-28 · listed since 2026-11-03

Free endpoints for the models build.nvidia.com marks "Free Endpoint", open-weight models from several labs among them, called with a free NVIDIA Developer Program key at integrate.api.nvidia.com/v1 (OpenAI-compatible)

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Published ceiling: 40 requests/minute; 10,000 requests/day per account

No card, but an API key requires an NVIDIA Developer Program account and phone verification in a supported country. Published ceilings can vary by model and traffic can cause throttling. Vendor forum reports describe new personal keys that can list models but receive 404 on chat calls; an issued key alone does not establish working inference. NVIDIA labels Inkling 2 Mini and Small as free, but its catalog also flags both as unavailable. Check access before relying on them.

</details>

- Base URL: `https://integrate.api.nvidia.com/v1`
- Key: `NVIDIA_NIM_API_KEY` — get one at <https://build.nvidia.com>
- Callable ids: `minimaxai/minimax-m3.1-flash`
- What you send may be used to train or improve models ([the vendor's words](https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b)).

### [TheGitAI](https://mvalentsev.github.io/awesome-free-ai-coding/providers/thegitai/)

🤖 Coding agents & CLIs · no card · last probe 2026-12-24 · listed since 2026-12-21

Coding agent for existing repositories in a terminal and desktop app, with ongoing bundled usage for models marked available on every plan.

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Sign in through a browser and approve the device. Free covers one account per person and may require phone verification. “Usage resets on its 5-hour, weekly and monthly windows, and the CLI, desktop app, and dashboard show when.” Use /usage in the CLI or Settings → Usage in the desktop app. Models marked Plus and Pro require a paid subscription.

</details>

- No API endpoint to paste: this row is a tool you install or sign in to.
- In TheGitAI's own model list: `MiniMax M3.1 Flash`
- What you send is not used to train models ([the vendor's words](https://thegit.ai/privacy)).

## Rows that listed it before

- [LLMTR](https://mvalentsev.github.io/awesome-free-ai-coding/providers/llmtr/) — listed 2026-10-22 to 2026-11-02

## Related models

- [`minimax-m2`](https://mvalentsev.github.io/awesome-free-ai-coding/models/minimax-m2/) — free at AIHubMix (free models)
- [`minimax-m2.1`](https://mvalentsev.github.io/awesome-free-ai-coding/models/minimax-m2.1/) — free at Kiro and AIHubMix (free models)
- [`minimax-m2.5`](https://mvalentsev.github.io/awesome-free-ai-coding/models/minimax-m2.5/) — free at Kiro and AIHubMix (free models)
- [`minimax-m2.7`](https://mvalentsev.github.io/awesome-free-ai-coding/models/minimax-m2.7/) — free at AIHubMix (free models)
- [`minimax-m3`](https://mvalentsev.github.io/awesome-free-ai-coding/models/minimax-m3/) — free at AIHubMix (free models)

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
