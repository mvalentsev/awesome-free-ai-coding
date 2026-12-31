---
layout: default
title: 'AbliteratedAI free tier: limits, free models, verified 2026-12-28'
description: Shared trial for short OpenAI-compatible chat requests without signup. Personal API keys use paid credit. The public key and website share a daily pool. A network can hit its own limit before the pool runs out. Long inputs or unusual traffic can trigger earlier verification. Trial messages may go…
permalink: /providers/abliteratedai/
last_modified_at: 2026-12-31
crumb: AbliteratedAI
---

{% raw %}

# AbliteratedAI free tier

🔌 LLM APIs with free tier · no card · provisional — added on 2026-12-28, a regular row from the first probe it passes on or after 2027-01-11 · **live** — last verified by a probe on 2026-12-28; the probe since has not found that evidence, and 3 misses in a row archive the row · [abliteratedai.io](https://abliteratedai.io/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Shared trial for short OpenAI-compatible chat requests without signup. Personal API keys use paid credit.

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Short requests shared with the website before verification: 3 requests (period not published) per IP

20 requests/day per IP (after Playground verification, while shared credit lasts). Both reset at midnight UTC

The public key and website share a daily pool. A network can hit its own limit before the pool runs out. Long inputs or unusual traffic can trigger earlier verification. Trial messages may go to Waffo Prompt Sift for screening. The gateway logs IP addresses and request metadata. Keep private code and credentials out of prompts. Users must be at least 18.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://abliteratedai.io/terms-of-service), read 2026-12-28).

## Connect

- Base URL: `https://api.abliteratedai.io/v1`
- Key: `ABLITERATEDAI_API_KEY` — get one at <https://abliteratedai.io/>
- Callable ids: `deepseek-v4.1-flash-abliterated`, `glm-5.3-flash-abliterated`
- Note: Use Copy public trial key on the homepage for Chat Completions. Check the returned model ID. Trial responses can name a different variant. Messages and Responses require paid credit.

Try it from your terminal with your key in `ABLITERATEDAI_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.abliteratedai.io/v1/chat/completions \
  -H "Authorization: Bearer $ABLITERATEDAI_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"glm-5.3-flash-abliterated","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://abliteratedai.io/free-abliterated-model>, anchored on `Try up to 3 short requests without signing up.`, `After verification in the Playground, the limit is 20 requests per IP per UTC day, while shared credit lasts.`, `Personal API keys use your paid balance.`; ids checked in <https://api.abliteratedai.io/v1/models>
- Source: <https://abliteratedai.io/free-abliterated-model>
- Source: <https://abliteratedai.io/docs>
- Source: <https://abliteratedai.io/pricing>
- Source: <https://abliteratedai.io/terms-of-service>
- Source: <https://abliteratedai.io/privacy-policy>
- Source: <https://abliteratedai.io/>
- Source: <https://api.abliteratedai.io/v1/models>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-28` — Added: Shared trial for short OpenAI-compatible chat requests without signup. Personal API keys use paid credit.

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
