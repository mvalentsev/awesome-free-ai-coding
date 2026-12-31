---
layout: default
title: 'YingSuan AI free tier: limits, free models, verified 2026-12-31'
description: OpenAI-compatible gateway with a shared trial for GLM and Qwen. Request a key by email without a card. Check the remaining requests on your key before starting a coding session. The API guide gives two different trial sizes. The signup page recommends starting with GLM-4-Flash because the upstream…
permalink: /providers/yingsuan/
last_modified_at: 2026-12-31
crumb: YingSuan AI
---

{% raw %}

# YingSuan AI free tier

🎁 Trials (no card when possible) · no card · provisional — added on 2026-12-27, a regular row from the first probe it passes on or after 2027-01-10 · **live** — last verified by a probe on 2026-12-31 · [yingsuan.top](https://yingsuan.top) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

OpenAI-compatible gateway with a shared trial for GLM and Qwen. Request a key by email without a card

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Signup page: 100 requests once per account (published sources disagree)

Promo in the API guide: 50 requests once per account (published sources disagree)

5 requests/minute; scope not published

Check the remaining requests on your key before starting a coding session. The API guide gives two different trial sizes. The signup page recommends starting with GLM-4-Flash because the upstream provider often rate-limits GLM-4.7-Flash. Further usage requires a top-up. The gateway runs in China and forwards requests to model providers. Check their data policies before sending code.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://yingsuan.top/terms-of-service.html), read 2026-12-27).

## What happens to what you send

Training policy not established. In the vendor's words: “We do not store, cache, or analyze your prompt/message content” ([source](https://yingsuan.top/privacy-policy.html)).

## Connect

- Base URL: `https://yingsuan.top/v1`
- Key: `YINGSUAN_API_KEY` — get one at <https://yingsuan.top/payment.html>
- Callable ids: `glm-4-flash`, `glm-4.7-flash`, `Qwen/Qwen2.5-7B-Instruct`

Try it from your terminal with your key in `YINGSUAN_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://yingsuan.top/v1/chat/completions \
  -H "Authorization: Bearer $YINGSUAN_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"glm-4-flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://yingsuan.top/payment.html>, anchored on `no credit card, no payment required`, `GLM-4-Flash / GLM-4.7-Flash / Qwen2.5-7B`; ids checked in <https://yingsuan.top/v1/pricing>
- Source: <https://yingsuan.top/payment.html>
- Source: <https://yingsuan.top/api.html>
- Source: <https://yingsuan.top/v1/pricing>
- Source: <https://yingsuan.top/privacy-policy.html>
- Source: <https://yingsuan.top/terms-of-service.html>
- Source: <https://yingsuan.top/about.html>
- Source: <https://yingsuan.top/acceptable-use-policy.html>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-27` — Added: OpenAI-compatible gateway with a shared trial for GLM and Qwen. Request a key by email without a card

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
