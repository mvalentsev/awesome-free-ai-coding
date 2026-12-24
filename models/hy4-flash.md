---
layout: default
title: 'hy4-flash free: 3 providers, limits and ids, provider probes 2026-12-24'
description: hy4-flash is served free by opencode, AMD Radeon Cloud Token Factory and BeatAPI (free models). None asks for a card. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/hy4-flash/
last_modified_at: 2026-12-24
crumb: hy4-flash
---

{% raw %}

# Where hy4-flash is free

**3 rows on the list serve `hy4-flash` free:** opencode, AMD Radeon Cloud Token Factory and BeatAPI (free models). None asks for a card. The providers' last scheduled probes were on 2026-12-24; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [opencode](https://mvalentsev.github.io/awesome-free-ai-coding/providers/opencode/)

🤖 Coding agents & CLIs · no card · last probe 2026-12-24 · listed since 2026-12-01

Open-source coding agent whose opencode Zen gateway prices a rotating set of models at zero — inside OpenCode only, no sign-in; any provider via BYOK

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Free model usage: Usage allowance: amount not published (period not published); scope not published

Use `opencode/<model-id>` and select the Free variant. Offers rotate. NVIDIA offers are trial-only and exclude personal or confidential data. Flint 1.1 Free allows data use for model improvement. Muse Ember 1.1 Free excludes training and is limited to certain regions. Both retain data for 30 days. SubQ Savant 1.4 Free has its own daily request limit, excludes training and allows abuse review. Hy4 flash Free and DeepSeek Flash Free state zero retention and no training.

</details>

- No API endpoint to paste: this row is a tool you install or sign in to.
- In opencode's own model list: `Hy4 flash Free`
- What you send may be used to train or improve models ([the vendor's words](https://opencode.ai/v2/docs/console/models/)).

### [AMD Radeon Cloud Token Factory](https://mvalentsev.github.io/awesome-free-ai-coding/providers/amd-token-factory/)

🔌 LLM APIs with free tier · no card · last probe 2026-12-24 · listed since 2026-12-16

Free shared model API on AMD Radeon GPUs, with a recurring account-specific daily usage allowance

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Shared API usage: Daily points allowance: see your account for values per account. 00:00 Beijing time

Typical gateway limit: 20 requests/minute per account (typical; current limits are returned in response headers)

Typical platform limit: 30 requests/minute; 8 requests at once per key (typical; current limits are returned in response headers)

China-site AMD AI Developer Program account and API key required. Registration asks for name, email and phone, with email or phone verification; some accounts need approval before receiving a key. Points meter shared API usage, carry no monetary value and are separate from GPU-instance credits. All models share the daily cap and rate limits; response headers and the usage endpoint report current allowances. For evaluation, prototyping and development; production workloads and reselling access are prohibited. Prompts and outputs are logged for two days, with longer retention for abuse or legal investigations; metadata is retained longer.

</details>

- Base URL: `https://developer.amd.com.cn/radeon/api/v1`
- Key: `AMD_TOKEN_FACTORY_API_KEY` — get one at <https://developer.amd.com.cn/login?source=bjOVsdlfc>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://developer.amd.com.cn/radeon/api`
- Callable ids: `Hy4-flash`
- What you send is not used to train models ([the vendor's words](https://amd-aim.github.io/radeon-cloud-docs/api/terms/)).

### [BeatAPI (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/beatapi/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-24 · listed since 2026-12-03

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
