---
layout: default
title: 'nemotron-3.5-super-vl-120b-a12b free: 8 providers, limits and ids, provider probes 2026-12-24'
description: nemotron-3.5-super-vl-120b-a12b is served free by opencode, OpenRouter (free models), Kilo Code, NVIDIA NIM (build.nvidia.com), Cline, AIHubMix (free models), LLMTR and CrowLLM (free models). None asks for a card; Kilo Code answers with no account at all. Each one's limits in the vendor's words…
permalink: /models/nemotron-3.5-super-vl-120b-a12b/
last_modified_at: 2026-12-26
crumb: nemotron-3.5-super-vl-120b-a12b
---

{% raw %}

# Where nemotron-3.5-super-vl-120b-a12b is free

**8 rows on the list serve `nemotron-3.5-super-vl-120b-a12b` free:** opencode, OpenRouter (free models), Kilo Code, NVIDIA NIM (build.nvidia.com), Cline, AIHubMix (free models), LLMTR and CrowLLM (free models). None asks for a card; Kilo Code answers with no account at all. The providers' last scheduled probes were on 2026-12-24; their offers are rechecked twice a week.

[Every free model](https://mvalentsev.github.io/awesome-free-ai-coding/models/) · [the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## Who serves it free

### [opencode](https://mvalentsev.github.io/awesome-free-ai-coding/providers/opencode/)

🤖 Coding agents & CLIs · no card · last probe 2026-12-24 · listed since 2026-11-02

Open-source coding agent whose opencode Zen gateway prices a rotating set of models at zero — inside OpenCode only, no sign-in; any provider via BYOK

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Free model usage: Usage allowance: amount not published (period not published); scope not published

Select the Free variant in OpenCode. Offers rotate. NVIDIA trials exclude personal or confidential data. Flint 1.1 Free allows data use for model improvement. Muse Ember 1.1 Free excludes training and is limited to certain regions. Both retain data for 30 days. The Hy4.1 flash and DeepSeek Flash free variants state zero retention and no training. Check the consent prompt before sending code.

</details>

- No API endpoint to paste: this row is a tool you install or sign in to.
- In opencode's own model list: `Nemotron 3.5 Super VL Free`
- What you send may be used to train or improve models ([the vendor's words](https://opencode.ai/v2/docs/console/models/)).

### [OpenRouter (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/openrouter-free/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-24 · listed since 2026-10-29

One API key for a rotating set of :free model variants, open-weight and stealth models among them

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: 50 requests/day; 20 requests/minute per account

1,000 requests/day per account (with at least 9 credits purchased all-time)

OpenRouter's FAQ says its free models "have low rate limits" and "are usually not suitable for production use", and its limits page warns that a negative credit balance can produce errors "including for free models" and that a 429 can come from the upstream provider rather than the platform (read 2026-09-27). The docs define the daily counter as "Free-model requests recorded so far in the current UTC day".

</details>

- Base URL: `https://openrouter.ai/api/v1`
- Key: `OPENROUTER_API_KEY` — get one at <https://openrouter.ai/settings/keys>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://openrouter.ai/api`
- Codex CLI: [`configs/codex/openrouter-free.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/openrouter-free.config.toml) — copy it to `~/.codex/`, then `codex -p openrouter-free -m nvidia/nemotron-3.5-super-vl:free`; set up on the lane by the vendor's own page, <https://openrouter.ai/docs/cookbook/coding-agents/codex-cli>: "Configure Codex for OpenRouter"
- Callable ids: `nvidia/nemotron-3.5-super-vl:free`
- What you send may be used to train or improve models unless you turn that off ([the vendor's words](https://openrouter.ai/docs/guides/privacy/provider-logging)).

### [Kilo Code](https://mvalentsev.github.io/awesome-free-ai-coding/providers/kilo-code/)

🤖 Coding agents & CLIs · no card · not offered in Iran, Syria, Cuba and 1 more place · last probe 2026-12-24 · listed since 2026-10-29

Open-source coding agent with an Auto Free mode and a keyless OpenAI-compatible gateway, alongside BYOK and local models

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Anonymous: Requests allowance: amount not published (period not published) per IP

Signed in: Requests allowance: amount not published (period not published) per account

Free models share a request allowance. If the gateway returns HTTP 429 with `x-should-retry: false`, wait before retrying. Auto Free chooses from the rotating autoRouting list. Other models use pay-as-you-go credits or a Kilo Pass subscription.

</details>

- Base URL: `https://api.kilo.ai/api/gateway`
- Key: none — the lane is anonymous
- Codex CLI: [`configs/codex/kilo-code.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/kilo-code.config.toml) — copy it to `~/.codex/`, then `codex -p kilo-code -m nvidia/nemotron-3.5-super-vl:free`
- Callable ids: `nvidia/nemotron-3.5-super-vl:free`
- What you send may be used to train or improve models ([the vendor's words](https://api.kilo.ai/api/gateway/models)).

### [NVIDIA NIM (build.nvidia.com)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/nvidia-nim/)

🔌 LLM APIs with free tier · no card · not offered in Russia, Pakistan, Bangladesh and 11 more places · last probe 2026-12-24 · listed since 2026-10-29

Free endpoints for the models build.nvidia.com marks "Free Endpoint", open-weight models from several labs among them, called with a free NVIDIA Developer Program key at integrate.api.nvidia.com/v1 (OpenAI-compatible)

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Published ceiling: 40 requests/minute; 10,000 requests/day per account

No card, but an API key requires an NVIDIA Developer Program account and phone verification in a supported country. Published ceilings can vary by model and traffic can cause throttling. Vendor forum reports describe new personal keys that can list models but receive 404 on chat calls; an issued key alone does not establish working inference. NVIDIA labels Inkling 2 Mini and Small as free, but its catalog also flags both as unavailable. Check access before relying on them.

</details>

- Base URL: `https://integrate.api.nvidia.com/v1`
- Key: `NVIDIA_NIM_API_KEY` — get one at <https://build.nvidia.com>
- Callable ids: `nvidia/nemotron-3.5-super-vl-120b-a12b`
- What you send may be used to train or improve models ([the vendor's words](https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b)).

### [Cline](https://mvalentsev.github.io/awesome-free-ai-coding/providers/cline/)

🤖 Coding agents & CLIs · no card · last probe 2026-12-24 · listed since 2026-10-29

Existing Cline accounts can use rotating free models in the coding agent for VS Code, JetBrains, the terminal and Cline Desktop. New account registration is closed.

- Limits, in the vendor's words: Free model promotions: Daily usage allowance: amount not published per account per model

Choose a model marked Free in the Cline provider. The promotion guide excludes the API. The API quickstart uses MiniMax M2.5 as a free example, but the catalog lists token prices. Check the credit cost before sending API requests. New Cloud tasks are disabled. After hosted providers shut down, you can still use local models or your own provider key.

The vendor announced a shutdown on 2027-01-15.
- No API endpoint to paste: this row is a tool you install or sign in to.
- In Cline's own model list: `cline-free/nemotron-3.5-super-vl`
- What you send may be used to train or improve models ([the vendor's words](https://docs.cline.bot/getting-started/free-models)).

### [AIHubMix (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/aihubmix/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-24 · listed since 2026-11-09

OpenAI-compatible model gateway with zero-priced routes and an Anthropic-format endpoint for coding clients

<details markdown="block">
<summary>Provider-wide limits</summary>

- Limits, in the vendor's words: Free IDs end in -free; paid twins are metered at list prices. The daily request and token caps are independent per account and model, rather than a pool to split across models. Published caps apply to their named model IDs; the remaining routes have no numerical budget published. Request limits and campaign durations apply to their named IDs. nemotron-3.5-content-safety-free is a classifier; LiquidAI advises against agentic coding with the listed LFM models.

</details>

- Base URL: `https://aihubmix.com/v1`
- Key: `AIHUBMIX_API_KEY` — get one at <https://console.aihubmix.com/workspaces/default/keys>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://aihubmix.com`
- Codex CLI: [`configs/codex/aihubmix.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/aihubmix.config.toml) — copy it to `~/.codex/`, then `codex -p aihubmix -m nemotron-3.5-super-vl-free`; set up on the lane by the vendor's own page, <https://docs.aihubmix.com/en/api/Codex-CLI>: "Connect AIHubMix in Codex (CLI and desktop app)"
- Callable ids: `nemotron-3.5-super-vl-free`

### [LLMTR](https://mvalentsev.github.io/awesome-free-ai-coding/providers/llmtr/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-24 · listed since 2026-10-29

Turkish OpenAI-compatible gateway with free models on a zero balance and dated previews; some previews require a previous top-up

- Limits, in the vendor's words: Nemotron3.5 Super VL: Daily usage allowance: amount not published; scope not published (The provider may retain text, images and videos to improve the model.); for `nvidia/nemotron-3.5-super-vl-free`

Some free chat routes are available with zero balance before a top-up. Paid use is prepaid; an 8% margin applies once at top-up, not to model prices. Prompt and response bodies are not permanently written to the usage and billing database.
- Base URL: `https://llmtr.com/v1`
- Key: `LLMTR_API_KEY` — get one at <https://llmtr.com/dashboard/api-keys>
- Callable ids: `nvidia/nemotron-3.5-super-vl-free`
- What you send may be used to train or improve models ([the vendor's words](https://llmtr.com/en/blog/veri-egitim-riski-olmadan-coklu-llm-gateway)).

### [CrowLLM (free models)](https://mvalentsev.github.io/awesome-free-ai-coding/providers/crowllm/)

🧭 Aggregators (one key, many providers) · no card · last probe 2026-12-24 · listed since 2026-12-25

Free OpenAI-compatible Chat Completions with an account API key

- Limits, in the vendor's words: The Free account queues requests with a low request ceiling and no burst headroom. The free model cards specify no credit card and no trial timer. Other models in the same account group may be metered.
- Base URL: `https://crowllm.com/v1`
- Key: `CROWLLM_API_KEY` — get one at <https://crowllm.com/keys>
- Callable ids: `nemotron-3.5-super-vl-120b-a12b:free`, `nemotron-3.5-super-vl:free`

## Related models

- [`nemotron-3-nano-omni`](https://mvalentsev.github.io/awesome-free-ai-coding/models/nemotron-3-nano-omni/) — free at OpenRouter (free models), Kilo Code, Requesty, NVIDIA NIM (build.nvidia.com), AIHubMix (free models) and TokenRouter
- [`nemotron-3-ultra`](https://mvalentsev.github.io/awesome-free-ai-coding/models/nemotron-3-ultra/) — free at OpenRouter (free models), Kilo Code, Requesty, NVIDIA NIM (build.nvidia.com), AIHubMix (free models), LLMTR and CrowLLM (free models)
- [`nemotron-3.5-bolt-e4b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/nemotron-3.5-bolt-e4b/) — free at NVIDIA NIM (build.nvidia.com) and CrowLLM (free models)
- [`nemotron-3.5-lightning`](https://mvalentsev.github.io/awesome-free-ai-coding/models/nemotron-3.5-lightning/) — free at opencode, OpenRouter (free models), Kilo Code, Requesty, NVIDIA NIM (build.nvidia.com), Freebuff (Unmetered offer), AIHubMix (free models), Vercel AI Gateway, BazaarLink and CrowLLM (free models)

---

Generated from `registry.yaml` and re-verified twice a week; every free model on the list is at <https://mvalentsev.github.io/awesome-free-ai-coding/models/>, and the full list, the Atom feed and the machinery at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
