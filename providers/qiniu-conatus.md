---
layout: default
title: 'Qiniu Cloud Conatus free tier: limits, free models, verified 2026-12-10'
description: Free chat API for verified mainland China accounts. Complete real-name verification before calling Conatus. Input and output, including cached input, share the daily account quota across all API keys. Calls stop when the quota is spent. The promotion has no paid overage.
permalink: /providers/qiniu-conatus/
last_modified_at: 2026-12-10
crumb: Qiniu Cloud Conatus
---

{% raw %}

# Qiniu Cloud Conatus free tier

🔌 LLM APIs with free tier · no card · offered only in mainland China · provisional — added on 2026-11-30, a regular row from the first probe it passes on or after 2026-12-14 · **live** — last verified by a probe on 2026-12-10 · [qiniu.com](https://www.qiniu.com/ai/free-models/conatus-2026) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Free chat API for verified mainland China accounts

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

100,000,000 tokens/day per account; for `qiniu/conatus-free`. 免费额度于每日 00:00（北京时间）重置

1,000,000,000 tokens/day per account (After a single settled top-up above CNY 100); for `qiniu/conatus-free`. 免费额度于每日 00:00（北京时间）重置

Complete real-name verification before calling Conatus. Input and output, including cached input, share the daily account quota across all API keys. Calls stop when the quota is spent. The promotion has no paid overage.

## Where it is offered

Offered only in mainland China ([source](https://developer.qiniu.com/aitokenapi/13462/aitoken-use-faq), read 2026-11-30). That leaves out 93.6% of the developers GitHub counts, beyond the countries under comprehensive US embargo ([Innovation Graph](https://innovationgraph.github.com/), 2026 Q1). In the vendor's words: “目前AI产品仅支持中国大陆账号使用，暂不支持海外账号。”.

## Connect

- Base URL: `https://api.qnaigc.com/v1`
- Key: `QINIU_CONATUS_API_KEY` — get one at <https://portal.qiniu.com/>
- Callable ids: `qiniu/conatus-free`
- `qiniu/conatus-free`: free until 2026-12-31 23:59+08:00 ([conditions](https://www.qiniu.com/ai/free-models/conatus-2026))
- Note: Conatus is an anonymous blend of models. Use its exact public API ID.

Try it from your terminal with your key in `QINIU_CONATUS_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.qnaigc.com/v1/chat/completions \
  -H "Authorization: Bearer $QINIU_CONATUS_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"qiniu/conatus-free","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://www.qiniu.com/ai/free-models/conatus-2026>, anchored on `qiniu/conatus-free`, `届时停止调用服务`; ids checked in <https://api.qnaigc.com/v1/models>
- Source: <https://www.qiniu.com/ai/free-models/conatus-2026>
- Source: <https://developer.qiniu.com/aitokenapi/13462/aitoken-use-faq>
- Source: <https://developer.qiniu.com/aitokenapi/13255/verify-real-name>
- Source: <https://developer.qiniu.com/aitokenapi/13390/chat-completions>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-11-30` — Added: Free chat API for verified mainland China accounts

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
