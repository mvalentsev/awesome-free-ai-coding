---
layout: default
title: 'Vaaya free tier: limits, free models, verified 2026-12-31'
description: 'OpenAI-compatible chat with a shared daily allowance for open models. Free models: gemma-4-26b-a4b, gpt-oss-20b, gpt-oss-120b. Connect GitHub to activate Free. “One free key per GitHub account. The account must be at least 90 days old. A newer one works after a one-time payment of ₹99 by UPI or $1…'
permalink: /providers/vaaya/
last_modified_at: 2027-01-02
crumb: Vaaya
model_sort: true
---

{% raw %}

# Vaaya free tier

🧭 Aggregators (one key, many providers) · no card · not offered in mainland China · provisional — added on 2026-12-19, a regular row from the first probe it passes on or after 2027-01-02 · **live** — last verified by a probe on 2026-12-31 · [vaaya.ai](https://vaaya.ai/free-llm-api) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI-compatible chat with a shared daily allowance for open models

## Free models

<span data-model-sort-inline><span data-model-family="gemma-4-26b-a4b">[`gemma-4-26b-a4b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemma-4-26b-a4b/)</span>, <span data-model-family="gpt-oss-20b">[`gpt-oss-20b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gpt-oss-20b/)</span>, <span data-model-family="gpt-oss-120b">[`gpt-oss-120b`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gpt-oss-120b/)</span></span>

## Limits, in the vendor's words

200,000 tokens/day per account. Resets at midnight IST

30 requests/minute per account

Connect GitHub to activate Free. “One free key per GitHub account. The account must be at least 90 days old. A newer one works after a one-time payment of ₹99 by UPI or $1 by card, which stays in your balance as credit for paid models.” The daily allowance covers all free chat models. At the daily cap, calls return HTTP 429 by default. Leave “Keep going on credit” off to avoid spending prepaid credit on the same model. Vaaya logs request metadata, a hash of the system prompt and “the first 200 characters of your first message with emails, phone numbers and keys removed”. “Full requests are kept only for accounts flagged for abuse, and deleted after 7 days.”

## Where it is offered

Not offered in mainland China ([source](https://vaaya.ai/terms), read 2026-12-19). That leaves out 5.9% of the developers GitHub counts, beyond the countries under comprehensive US embargo ([Innovation Graph](https://innovationgraph.github.com/), 2026 Q1). In the vendor's words: “Free models are not available in mainland China”.

## What happens to what you send

What you send is not used to train models. In the vendor's words: “Prompts are never used to train models, and the company that runs the free models does not keep them.” ([source](https://vaaya.ai/free-llm-api)).

## Connect

- Base URL: `https://vaaya.ai/api/llm/v1`
- Key: `VAAYA_API_KEY` — get one at <https://vaaya.ai/free-llm-api/key>
- Callable ids: `google/gemma-4-26b-a4b-it:free`, `openai/gpt-oss-20b:free`, `openai/gpt-oss-120b:free`, `deepseek/deepseek-v4.1-flash:free`
- Note: Use Chat Completions and keep the `:free` suffix. Unsuffixed IDs can spend prepaid credit on the same key.

Try it from your terminal with your key in `VAAYA_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://vaaya.ai/api/llm/v1/chat/completions \
  -H "Authorization: Bearer $VAAYA_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"openai/gpt-oss-120b:free","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the models catalog at <https://vaaya.ai/api/llm/v1/models>, free rows carrying `:free`, each listed family checked for a zero price
- Source: <https://vaaya.ai/free-llm-api>
- Source: <https://vaaya.ai/terms>
- Source: <https://vaaya.ai/privacy>
- Source: <https://raw.githubusercontent.com/vaaya-ai/free-llm-api-examples/main/README.md>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2027-01-02` — Free models changed: added gemma-4-26b-a4b, gpt-oss-120b, gpt-oss-20b
- `2026-12-19` — Added: OpenAI-compatible chat with a shared daily allowance for open models

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
