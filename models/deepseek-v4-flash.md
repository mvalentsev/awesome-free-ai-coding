---
layout: default
title: 'deepseek-v4-flash free: 3 providers, limits and ids, provider probes 2026-12-23'
description: deepseek-v4-flash is served free by AtomCode, FreeInference (Harvard SEAS) and Alibaba Cloud Model Studio (DashScope, international). Free usage is subject to the access conditions below. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/deepseek-v4-flash/
last_modified_at: 2026-12-23
crumb: deepseek-v4-flash
---

{% raw %}

# Where deepseek-v4-flash is free

**3 rows on the list serve `deepseek-v4-flash` free:** AtomCode, FreeInference (Harvard SEAS) and Alibaba Cloud Model Studio (DashScope, international). Free usage is subject to the access conditions below. The providers' last scheduled probes were on 2026-12-23; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [AtomCode](https://mvalentsev.github.io/awesome-free-ai-coding/providers/atomcode/)

🎁 Trials (no card when possible) · no card · last probe 2026-12-23 · listed since 2026-09-27

Open-source terminal coding agent from AtomGit, the code host run by CSDN and the Open Atom Foundation, whose sign-in claims a free 30-day coding plan, its quota counted in five-hour windows and its claims capped at a thousand a day

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Claimed Lite plan: Rolling 5-hour usage allowance: amount not published per account (Valid for 30 days)

Claimed Lite lasts 30 days; claims have a platform-wide pool of 1,000 slots per day, not a per-user inference cap. GLM-5.2 needs a separate Pro claim: "Pro Trial 7 days Free claim, 100 slots/day at 10:00" or "Pro 30 days Free claim, requires a merged PR in the activity repository". All plan usage is measured in rolling five-hour windows without published numerical budgets. CodingPlan works inside AtomCode via AtomGit sign-in; other providers use your own key.

</details>

- No API endpoint to paste: this row is a tool you install or sign in to.

### [FreeInference (Harvard SEAS)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/freeinference/)

🔌 LLM APIs with free tier · no card · last probe 2026-12-23 · listed since 2026-12-07

Harvard SEAS's MadSys Lab serving open models free to every account behind both an OpenAI-shaped and an Anthropic-shaped endpoint, with a documented Claude Code setup

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Daily usage allowance: amount varies per account. Renews at 00:00 UTC.

For adults with a free account. No card required. Capacity and usage determine the daily allowance. Key and project restrictions can narrow the model list. All prompts and responses are logged for research. Anonymized data may be published.

</details>

- Base URL: `https://freeinference.org/v1`
- Key: `FREEINFERENCE_API_KEY` — get one at <https://freeinference.org>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://freeinference.org/anthropic`
- Callable ids: `deepseek-v4-flash`

### [Alibaba Cloud Model Studio (DashScope, international)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/alibaba-model-studio/)

🔌 LLM APIs with free tier · not offered in mainland China · last probe 2026-12-23 · listed since 2026-09-25

Singapore API token grants for individual models. Check the exact model ID before using a key.

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Typical model token grant: 1,000,000 tokens once per account per model (Where granted; valid for 90 days from activation, model release or approval, whichever is later)

Separate OAuth allowance: 2,000 requests/day; scope not published (separate from API-key token grants)

Complete your account information before activation. Model snapshots have separate quotas. Existing grants last until exhausted or expired. Check the remaining quota in the console. Enable Free Quota Only for each model and wait for it to take effect before calling. Otherwise, usage beyond the grant is billed automatically. The switch is off by default. OAuth has a separate allowance.

</details>

- Base URL: `https://dashscope-intl.aliyuncs.com/compatible-mode/v1`
- Key: `ALIBABA_MODEL_STUDIO_API_KEY` — get one at <https://modelstudio.console.alibabacloud.com>
- Callable ids: `deepseek-v4-flash-0731`
- `deepseek-v4-flash-0731`: existing quota only ([conditions](https://www.alibabacloud.com/help/en/model-studio/removed-free-quotas))
- What you send is not used to train models ([the vendor's words](https://www.alibabacloud.com/help/en/model-studio/privacy-notice)).

## Rows that listed it before

- [BazaarLink](https://mvalentsev.github.io/awesome-free-ai-coding/providers/bazaarlink/) — listed 2026-08-03 to 2026-08-19, 2026-09-28 to 2026-12-19
- [OrcaRouter (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/orcarouter/) — listed 2026-11-22 to 2026-12-17
- [Routeway](https://mvalentsev.github.io/awesome-free-ai-coding/providers/routeway/) — listed 2026-09-16 to 2026-11-01
- [Dahl Inference](https://mvalentsev.github.io/awesome-free-ai-coding/providers/dahl-inference/) — listed 2026-09-21 to 2026-09-25
- [Sail Research](https://mvalentsev.github.io/awesome-free-ai-coding/providers/sail-research/) — listed 2026-09-21 to 2026-09-25
- [Token Harbor](https://mvalentsev.github.io/awesome-free-ai-coding/providers/token-harbor/) — listed 2026-09-18 to 2026-09-22
- [Freebuff](https://mvalentsev.github.io/awesome-free-ai-coding/providers/freebuff/) — listed 2026-09-02 to 2026-09-16
- [Sarvam AI](https://mvalentsev.github.io/awesome-free-ai-coding/providers/sarvam/) — listed 2026-09-05 to 2026-09-16
- [opencode](https://mvalentsev.github.io/awesome-free-ai-coding/providers/opencode/) — listed 2026-07-19 to 2026-08-20

## Related models

- [`deepseek-v4.1-flash-1214`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v4.1-flash-1214/) — free at opencode, Freebuff, AMD Radeon Cloud Token Factory and WorkBuddy (Tencent) (until 2026-12-31)
- [`deepseek-v3.2`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v3.2/) — free at Kiro
- [`deepseek-v4-pro`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v4-pro/) — free at Alibaba Cloud Model Studio (DashScope, international) (existing quota only)
- [`deepseek-v4.1-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v4.1-flash/) — free at Token Harbor, BeatAPI (free models) and Alibaba Cloud Model Studio (DashScope, international) (existing quota only)

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
