---
layout: default
title: 'qwen4-35b-a3b free: 2 providers, limits and ids, provider probes 2026-12-28'
description: qwen4-35b-a3b is served free by AMD Radeon Cloud Token Factory and Destiny. None asks for a card. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/qwen4-35b-a3b/
last_modified_at: 2026-12-29
crumb: qwen4-35b-a3b
---

{% raw %}

# Where qwen4-35b-a3b is free

**2 rows on the list serve `qwen4-35b-a3b` free:** AMD Radeon Cloud Token Factory and Destiny. None asks for a card. The providers' last scheduled probes were on 2026-12-28; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [AMD Radeon Cloud Token Factory](https://mvalentsev.github.io/awesome-free-ai-coding/providers/amd-token-factory/)

🔌 LLM APIs with free tier · no card · last probe 2026-12-28 · listed since 2026-12-29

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
- Callable ids: `Qwen4-35B-A3B`
- What you send is not used to train models ([the vendor's words](https://amd-aim.github.io/radeon-cloud-docs/api/terms/)).

### [Destiny](https://mvalentsev.github.io/awesome-free-ai-coding/providers/destiny/)

🤖 Coding agents & CLIs · no card · last probe 2026-12-28 · listed since 2026-12-21

Native Apple Silicon coding workspace with bundled local models for chat and refactoring existing repositories.

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Free plan: 1 task at once per service plan

Local inference: Unmetered usage per service plan

Use the direct Mac download on Apple Silicon with macOS 15 or later. Destiny Swift runs without signing in. Check memory requirements before downloading larger models. Web runs have separate allowances. The Mac app also offers a separate "14-day trial with no credit card required". The Swift license allows "Royalty-free commercial use below $10M USD combined annual revenue".

</details>

- No API endpoint to paste: this row is a tool you install or sign in to.

## Rows that listed it before

- [cheapllm.shop](https://mvalentsev.github.io/awesome-free-ai-coding/providers/cheapllm-shop/) — listed 2026-12-25 to 2026-12-27; the row itself is archived

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
