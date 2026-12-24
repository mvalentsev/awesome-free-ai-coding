---
layout: default
title: 'Infron free tier: limits, free models, verified 2026-12-24'
description: 'OpenAI-compatible model gateway with a shared recurring Free request allowance, unlocked by a retained prepaid balance. Free models: qwen4-35b-a3b-uncensored. Free requests do not consume the required balance on your Personal or shared team. The team''s daily allowance covers all of its Free model…'
permalink: /providers/infron/
last_modified_at: 2026-12-24
crumb: Infron
---

{% raw %}

# Infron free tier

🔌 LLM APIs with free tier · no card · requires a balance of at least $5 · **live** — last verified by a probe on 2026-12-24 · [infron.ai](https://infron.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI-compatible model gateway with a shared recurring Free request allowance, unlocked by a retained prepaid balance

## Free models

`qwen4-35b-a3b-uncensored` (requires a balance of at least $5)

## Limits, in the vendor's words

Free models: 1,000 requests/day per team. 00:00 UTC

Free requests do not consume the required balance on your Personal or shared team. The team's daily allowance covers all of its Free model requests. New accounts start with no credit. For pay-as-you-go top-ups, the pricing guide lists "Platform Fees (5%+$0.35)". Cards and Alipay are accepted. Free routes may use different providers from paid variants and have no SLA. The pricing guide describes credits as non-expiring. The terms reserve the right to expire unused credits 365 days after purchase. Infron stores request metadata. Prompt and response logging is off by default. Upstream retention depends on the provider.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://infron.ai/terms-of-use), read 2026-11-15).

## What happens to what you send

What you send may be used to train or improve models unless you turn that off. In the vendor's words: “If you opt out of training in your account settings, Infron AI will not route to providers that train.” ([source](https://infronai.gitbook.io/docs/support/privacy-logging)).

## Connect

- Base URL: `https://llm.onerouter.pro/v1`
- Key: `INFRON_API_KEY` — get one at <https://infron.ai/dashboard/apiKeys>
- Callable ids: `qwen/qwen4-35b-a3b-uncensored:free`, `z-ai/glm-5.3-flash-abliterated:free`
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
- Source: <https://infronai.gitbook.io/docs/overview/free-models>
- Source: <https://infronai.gitbook.io/docs/overview/pricing-and-fee-structure>
- Source: <https://infronai.gitbook.io/docs/support/privacy-logging>
- Source: <https://infronai.gitbook.io/docs/llm-apis>
- Source: <https://infron.ai/terms-of-use>
- Source: <https://infron.ai/privacy-policy>
- Source: <https://llm.onerouter.pro/v1/models>
- Source: <https://infron.ai/models/qwen/qwen3.8-27b:free>
- Source: <https://infron.ai/models/qwen/qwen4-35b-a3b-uncensored:free>
- Source: <https://infron.ai/models/z-ai/glm-5.3-flash-abliterated:free>
- Source: <https://infron.ai/models/deepseek/deepseek-v4.1-flash-1017:free>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-19` — Free models changed: added qwen4-35b-a3b-uncensored
- `2026-11-01` — Added: OpenAI-compatible model gateway with a shared recurring Free request allowance, unlocked by a retained prepaid balance

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
