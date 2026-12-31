---
layout: default
title: 'Infron free tier: limits, free models, verified 2026-12-31'
description: 'OpenAI-compatible model gateway with a shared recurring Free request allowance, unlocked by a retained prepaid balance. Free models: qwen4-35b-a3b-uncensored. All free models and keys on the same team share one daily allowance. Free model tokens do not reduce the balance. Check add-on prices…'
permalink: /providers/infron/
last_modified_at: 2026-12-31
crumb: Infron
---

{% raw %}

# Infron free tier

🔌 LLM APIs with free tier · no card · requires a balance of at least $5 · **live** — last verified by a probe on 2026-12-31 · [infron.ai](https://infron.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI-compatible model gateway with a shared recurring Free request allowance, unlocked by a retained prepaid balance

## Free models

`qwen4-35b-a3b-uncensored` (requires a balance of at least $5)

## Limits, in the vendor's words

Free models: 1,000 requests/day per team. 00:00 UTC

All free models and keys on the same team share one daily allowance. Free model tokens do not reduce the balance. Check add-on prices separately. Under Quota Limit, check requests and tokens per minute for your team and model. For pay-as-you-go top-ups the pricing guide lists “Card: 5% + $0.35 per transaction”, “Crypto (USDT or USDC): 4.1%” and “Bank transfer: 3%”. Bank transfer fees reduce the balance received. Other fees are added at checkout. Infron may “expire unused credits 365 days after purchase”. Infron keeps request metadata. Prompt and response logging is off by default at the gateway. Check the provider on the model page and any fallback before sending code. For zero retention, set `zdr: true` and `allow_fallbacks: false` in the `provider` object. This can leave no eligible endpoint. Check training separately.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://infron.ai/terms-of-use), read 2026-11-15).

## What happens to what you send

Training policy not established. In the vendor's words: “Where training restrictions are required, review the routing configuration and any fallback providers with your team admin.” ([source](https://infronai.gitbook.io/docs/support/privacy-logging)).

## Connect

- Base URL: `https://llm.onerouter.pro/v1`
- Key: `INFRON_API_KEY` — get one at <https://infron.ai/dashboard/apiKeys>
- Callable ids: `qwen/qwen4-35b-a3b-uncensored:free`, `qwen/qwen4-35b-a3b-cyber:free`, `z-ai/glm-5.3-flash-abliterated:free`
- `z-ai/glm-5.3-flash-abliterated:free`: free until 2027-01-01 00:00+00:00 ([conditions](https://infron.ai/api/market/model/id?id=z-ai%2Fglm-5.3-flash-abliterated%3Afree))
- Note: Use a key belonging to the team whose balance and allowance you intend to use. Select the exact `:free` ID.

Try it from your terminal with your key in `INFRON_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://llm.onerouter.pro/v1/chat/completions \
  -H "Authorization: Bearer $INFRON_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen/qwen4-35b-a3b-uncensored:free","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the models catalog at <https://llm.onerouter.pro/v1/models>, each listed family checked for a zero price
- Source: <https://infronai.gitbook.io/docs/models-and-pricing/free-models>
- Source: <https://infronai.gitbook.io/docs/models-and-pricing/pricing-and-fee-structure>
- Source: <https://infronai.gitbook.io/docs/support/privacy-logging>
- Source: <https://infronai.gitbook.io/docs/llm-apis>
- Source: <https://infron.ai/terms-of-use>
- Source: <https://infron.ai/privacy-policy>
- Source: <https://llm.onerouter.pro/v1/models>
- Source: <https://infron.ai/models/qwen/qwen4-35b-a3b-uncensored:free>
- Source: <https://infron.ai/models/z-ai/glm-5.3-flash-abliterated:free>
- Source: <https://infron.ai/collections/free-models>
- Source: <https://infronai.gitbook.io/docs/features/zero-data-retention>
- Source: <https://infron.ai/api/market/model/id?id=qwen%2Fqwen4-35b-a3b-uncensored%3Afree>
- Source: <https://infron.ai/api/market/model/id?id=z-ai%2Fglm-5.3-flash-abliterated%3Afree>
- Source: <https://infron.ai/api/market/model/id?id=qwen%2Fqwen4-35b-a3b-cyber%3Afree>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-19` — Free models changed: added qwen4-35b-a3b-uncensored
- `2026-11-01` — Added: OpenAI-compatible model gateway with a shared recurring Free request allowance, unlocked by a retained prepaid balance

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
