---
layout: default
title: 'hy4-flash free: 2 providers, limits and ids, provider probes 2026-11-30'
description: hy4-flash is served free by opencode and BeatAPI (free models). None asks for a card. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/hy4-flash/
last_modified_at: 2026-12-03
crumb: hy4-flash
---

{% raw %}

# Where hy4-flash is free

**2 rows on the list serve `hy4-flash` free:** opencode and BeatAPI (free models). None asks for a card. The providers' last scheduled probes were on 2026-11-30; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [opencode](https://mvalentsev.github.io/awesome-free-ai-coding/providers/opencode/)

🤖 Coding agents & CLIs · no card · last probe 2026-11-30 · listed since 2026-12-01

Open-source coding agent whose opencode Zen gateway prices a rotating set of models at zero — inside OpenCode only, no sign-in; any provider via BYOK

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Free model usage: Usage allowance: amount not published (period not published); scope not published

Free models work only inside OpenCode; other clients receive `403 FreeTierError: OpenCode's free tier can only be used from within OpenCode`. Use `opencode/<model-id>` and select the Free variant. Offers rotate; each named free offer is "available on OpenCode for a limited time". Collected free-model data may improve models; NVIDIA offers are trial-only and exclude personal or confidential data. Flint 40B Free allows training and retains data for 30 days. Beam Free's provider does not train on inputs and retains them for 30 days; its listed territorial exclusions include Russia. Hy4 flash Free's provider states zero retention and no training on your data.

</details>

- No API endpoint to paste: this row is a tool you install or sign in to.
- In opencode's own model list: `Hy4 flash Free`
- What you send may be used to train or improve models ([the vendor's words](https://opencode.ai/v2/docs/console/models/)).

### [BeatAPI (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/beatapi/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-11-30 · listed since 2026-12-03

A no-top-up API for free text-model variants

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: 1 request/minute per account (before the first top-up)

10 requests/minute per account (after any top-up)

Free calls are counted separately from paid rate limits, but can also be refused when the ordinary account limit is exhausted. Availability can change without notice and no daily allowance is promised. Free model contexts, output limits and reasoning settings are not those of the paid siblings.

</details>

- Base URL: `https://api.beatapi.io/v1`
- Key: `BEATAPI_API_KEY` — get one at <https://beatapi.io/dashboard/apikeys>
- Callable ids: `hy4-flash-free`

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
