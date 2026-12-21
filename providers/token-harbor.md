---
layout: default
title: 'Token Harbor free tier: limits, free models, verified 2026-12-21'
description: 'OpenAI- and Anthropic-compatible gateway with a standing $0 plan: a rotating lineup of :free ids on a value-based allowance per rolling 7-day period, no card. Free models: deepseek-v4.1-flash, mimo-v2.6-flash. Enable explicit :free routes in the dashboard before calling them; the rotating model…'
permalink: /providers/token-harbor/
last_modified_at: 2026-12-21
crumb: Token Harbor
model_sort: true
---

{% raw %}

# Token Harbor free tier

🧭 Aggregators (one key, many providers) · no card · **live** — last verified by a probe on 2026-12-21 · [tokenharbor.ai](https://tokenharbor.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI- and Anthropic-compatible gateway with a standing $0 plan: a rotating lineup of :free ids on a value-based allowance per rolling 7-day period, no card

## Free models

<span data-model-sort-inline><span data-model-family="deepseek-v4.1-flash">[`deepseek-v4.1-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/deepseek-v4.1-flash/)</span>, <span data-model-family="mimo-v2.6-flash">[`mimo-v2.6-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/mimo-v2.6-flash/)</span></span>

## Limits, in the vendor's words

Free routes: Rolling 7-day list-price value allowance: amount not published per account

Free accounts: 60 requests/minute; 1,800 requests/hour per account

Free accounts: 100 requests/minute; 3,000 requests/hour per IP

Enable explicit :free routes in the dashboard before calling them; the rotating model set is listed under Free. The dashboard shows usage as a percentage. Exhausted free routes stop instead of charging the wallet. Request-rate caps apply to Free accounts across models and API keys. "There is no limit on concurrent requests, on any plan." "Free accounts: up to 4 MB (4,000,000 bytes)." Oversized requests return `413 request_too_large`. Permanent free routes require data sharing: staff and third-party AI tools may analyze retained prompts and responses for diagnostics and model or product improvement. Token Harbor says it does not train models itself; upstream providers may train under their own terms. Limited-time campaigns may expressly use the paid-route data policy instead. The operator is Token Harbor PTE. LTD., Singapore. The free Flash ID does not specify a dated release.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://tokenharbor.ai/terms), read 2026-09-26). In the vendor's words: “the Service is restricted and not intended for use in certain jurisdictions”.

## What happens to what you send

What you send may be used to train or improve models. In the vendor's words: “Token Harbor does not train models on it itself. The providers that serve free models may also use these conversations under their own terms, including to train their own models.” ([source](https://tokenharbor.ai/terms)).

## Connect

- Base URL: `https://tokenharbor.ai/v1`
- Key: `TOKEN_HARBOR_API_KEY` — get one at <https://tokenharbor.ai/dashboard/api-keys>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://tokenharbor.ai`
- Codex CLI: [`configs/codex/token-harbor.config.toml`](https://github.com/mvalentsev/awesome-free-ai-coding/blob/main/configs/codex/token-harbor.config.toml) — copy it to `~/.codex/`, then `codex -p token-harbor`; set up on the lane by the vendor's own page, <https://tokenharbor.ai/docs/integrations/codex>: "Point OpenAI Codex at Token Harbor manually"
- Callable ids: `deepseek-v4.1-flash:free`, `mimo-v2.6-flash:free`
- Note: The :free suffix selects the free route, which has to be switched on in the dashboard first. /v1/models needs a key; use the IDs listed under Free on the Models page. For Claude Code the docs say "a free account works" and "every gateway model works on both endpoints".

Try it from your terminal with your key in `TOKEN_HARBOR_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://tokenharbor.ai/v1/chat/completions \
  -H "Authorization: Bearer $TOKEN_HARBOR_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek-v4.1-flash:free","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://tokenharbor.ai/pricing>, anchored on `Try Token Harbor with a free allowance and a rotating model lineup`, `Resets on a rolling 7-day period`
- Source: <https://tokenharbor.ai/pricing>
- Source: <https://tokenharbor.ai/faq>
- Source: <https://tokenharbor.ai/docs/billing/cashback>
- Source: <https://tokenharbor.ai/models?category=free>
- Source: <https://tokenharbor.ai/docs/integrations/claude-code>
- Source: <https://tokenharbor.ai/docs/api/curl>
- Source: <https://tokenharbor.ai/terms>
- Source: <https://tokenharbor.ai/docs/api/rate-limits>
- Source: <https://tokenharbor.ai/models/deepseek-v4.1-flash:free>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-10-06` — Free models changed: added mimo-v2.6-flash
- `2026-09-22` — Free models changed: dropped deepseek-v4-flash, mimo-v2.5
- `2026-09-18` — Free models changed: added deepseek-v4-flash
- `2026-09-16` — Added: OpenAI-compatible gateway with a $0 plan: explicit :free ids for DeepSeek V4.1 Flash, DeepSeek V4 Flash and MiMo V2.5 on a value-based allowance, no card

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
