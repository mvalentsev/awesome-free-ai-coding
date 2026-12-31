---
layout: default
title: 'deepseek-v4.1-flash free: 3 providers, limits and ids, provider probes 2026-12-28'
description: deepseek-v4.1-flash is served free by Token Harbor, BeatAPI (free models) and Alibaba Cloud Model Studio (DashScope, international). Free usage is subject to the access conditions below. Each one's limits in the vendor's words, the ids to call and the provider's last probe date.
permalink: /models/deepseek-v4.1-flash/
last_modified_at: 2026-12-31
crumb: deepseek-v4.1-flash
---

{% raw %}

# Where deepseek-v4.1-flash is free

**3 rows on the list serve `deepseek-v4.1-flash` free:** Token Harbor, BeatAPI (free models) and Alibaba Cloud Model Studio (DashScope, international). Free usage is subject to the access conditions below. The providers' last scheduled probes were on 2026-12-28; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [Token Harbor](https://mvalentsev.github.io/awesome-free-ai-coding/providers/token-harbor/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-28 · listed since 2026-09-16

OpenAI- and Anthropic-compatible gateway with a standing $0 plan: a rotating lineup of :free ids on a value-based allowance per rolling 7-day period, no card

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Free routes: Rolling 7-day list-price value allowance: amount not published per account

Free accounts: 60 requests/minute; 1,800 requests/hour per account

Free accounts: 100 requests/minute; 3,000 requests/hour per IP

Enable explicit :free routes in the dashboard before calling them; the rotating model set is listed under Free. The dashboard shows usage as a percentage. Exhausted free routes stop instead of charging the wallet. Request-rate caps apply to Free accounts across models and API keys. "There is no limit on concurrent requests, on any plan." "Free accounts: up to 4 MB (4,000,000 bytes)." Oversized requests return `413 request_too_large`. Permanent free routes require data sharing: staff and third-party AI tools may analyze retained prompts and responses for diagnostics and model or product improvement. Token Harbor says it does not train models itself; upstream providers may train under their own terms. Limited-time campaigns may expressly use the paid-route data policy instead. The operator is Token Harbor PTE. LTD., Singapore. The free Flash ID does not specify a dated release.

</details>

- Base URL: `https://tokenharbor.ai/v1`
- Key: `TOKEN_HARBOR_API_KEY` — get one at <https://tokenharbor.ai/dashboard/api-keys>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://tokenharbor.ai`
- Codex CLI: [`configs/codex/token-harbor.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/token-harbor.config.toml) — copy it to `~/.codex/`, then `codex -p token-harbor`; set up on the lane by the vendor's own page, <https://tokenharbor.ai/docs/integrations/codex>: "Point OpenAI Codex at Token Harbor manually"
- Callable ids: `deepseek-v4.1-flash:free`
- What you send may be used to train or improve models ([the vendor's words](https://tokenharbor.ai/terms)).

### [BeatAPI (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/beatapi/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-28 · listed since 2026-11-22

A no-top-up API for free text-model variants

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: 1 request/minute per account (before the first top-up)

10 requests/minute per account (after any top-up)

Possible daily cap: Daily requests allowance: amount not published per account

Only successful calls count. Free requests have a separate counter, but reaching the ordinary account limit can also block them. On HTTP 429, wait for `Retry-After`. The paid versions have different limits and can incur charges.

</details>

- Base URL: `https://direct.beatapi.io/v1`
- Key: `BEATAPI_API_KEY` — get one at <https://beatapi.io/dashboard/apikeys>
- Callable ids: `deepseek-v4.1-flash-free`

### [Alibaba Cloud Model Studio (DashScope, international)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/alibaba-model-studio/)

🔌 LLM APIs with free tier · not offered in mainland China · last probe 2026-12-28 · listed since 2026-09-28

Singapore API token grants for individual models. Check the exact model ID before using a key.

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Typical model token grant: 1,000,000 tokens once per account per model (Where granted; valid for 90 days from activation, model release or approval, whichever is later)

Separate OAuth allowance: 2,000 requests/day; scope not published (separate from API-key token grants)

Complete your account information before activation. Model snapshots have separate quotas. Existing grants last until exhausted or expired. Check the remaining quota in the console. Enable Free Quota Only for each model and wait for it to take effect before calling. Otherwise, usage beyond the grant is billed automatically. The switch is off by default. OAuth has a separate allowance.

</details>

- Base URL: `https://dashscope-intl.aliyuncs.com/compatible-mode/v1`
- Key: `ALIBABA_MODEL_STUDIO_API_KEY` — get one at <https://modelstudio.console.alibabacloud.com>
- Callable ids: `deepseek-v4.1-flash`
- `deepseek-v4.1-flash`: existing quota only ([conditions](https://www.alibabacloud.com/help/en/model-studio/model-pricing))
- What you send is not used to train models ([the vendor's words](https://www.alibabacloud.com/help/en/model-studio/privacy-notice)).

## Rows that listed it before

- [opencode](https://mvalentsev.github.io/awesome-free-ai-coding/providers/opencode/) — listed 2026-10-29 to 2026-12-18
- [Zro (MoonMath)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/zro/) — listed 2026-11-15 to 2026-12-18
- [OrcaRouter (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/orcarouter/) — listed 2026-11-22 to 2026-12-17
- [Logfare (Standard models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/logfare/) — listed 2026-12-11 to 2026-12-17; the row itself is archived
- [LLMTR](https://mvalentsev.github.io/awesome-free-ai-coding/providers/llmtr/) — listed 2026-10-12 to 2026-10-16, 2026-12-14 to 2026-12-14
- [NVIDIA NIM (build.nvidia.com)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/nvidia-nim/) — listed 2026-10-02 to 2026-12-13
- [Freebuff](https://mvalentsev.github.io/awesome-free-ai-coding/providers/freebuff/) — listed 2026-09-16 to 2026-10-06, 2026-10-06 to 2026-11-08
- [Haimaker](https://mvalentsev.github.io/awesome-free-ai-coding/providers/haimaker/) — listed 2026-10-30 to 2026-11-01; the row itself is archived
- [Qoder](https://mvalentsev.github.io/awesome-free-ai-coding/providers/qoder/) — listed 2026-10-28 to 2026-10-31
- [Cline](https://mvalentsev.github.io/awesome-free-ai-coding/providers/cline/) — listed 2026-09-28 to 2026-10-05

## Related models

- [`deepseek-v4.1-flash-1214`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v4.1-flash-1214/) — free at opencode, Freebuff, Inferaft (until 2027-01-08 UTC), TokenRouter, AMD Radeon Cloud Token Factory, WorkBuddy (Tencent) (until 2026-12-31 UTC) and OrcaRouter (free models)
- [`deepseek-v3.2`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v3.2/) — free at Kiro
- [`deepseek-v4-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v4-flash/) — free at AtomCode, FreeInference (Harvard SEAS) and Alibaba Cloud Model Studio (DashScope, international) (existing quota only)
- [`deepseek-v4-pro`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v4-pro/) — free at Alibaba Cloud Model Studio (DashScope, international) (existing quota only)

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
