---
layout: default
title: 'Nous Portal (Hermes Agent) free tier: limits, free models, verified 2026-12-24'
description: 'Nous Research''s inference portal with a $0 Free plan for :free models, accessible through an OpenAI-compatible API and Hermes Agent. Free models: solar-mini-4.5. In Hermes Agent, choose a model from the Free list. Paid plans include Hermes usage, but API keys draw on credits for priced models. The…'
permalink: /providers/nous-portal/
last_modified_at: 2026-12-26
crumb: Nous Portal (Hermes Agent)
---

{% raw %}

# Nous Portal (Hermes Agent) free tier

🧭 Aggregators (one key, many providers) · no card · **live** — last verified by a probe on 2026-12-24 · [portal.nousresearch.com](https://portal.nousresearch.com) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Nous Research's inference portal with a $0 Free plan for :free models, accessible through an OpenAI-compatible API and Hermes Agent

## Free models

[`solar-mini-4.5`](https://mvalentsev.github.io/awesome-free-ai-coding/models/solar-mini-4.5/)

## Limits, in the vendor's words

Free API: 50 requests/minute; 500,000 tokens/minute; scope not published

In Hermes Agent, choose a model from the Free list. Paid plans include Hermes usage, but API keys draw on credits for priced models. The API guide says to add credits or activate a subscription before creating a key. Check whether your account can issue one on Free.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://portal.nousresearch.com/terms), read 2026-09-26).

## What happens to what you send

What you send may be used to train or improve models unless you turn that off. In the vendor's words: “When Privacy Mode is enabled, we will not store your inference payloads and will not use such inference payloads for training, product improvement, or support purposes, except to the extent necessary to maintain security, integrity, and operation of the Services, comply with applicable law, or detect, prevent, or investigate fraud, abuse, or security incidents.” ([source](https://portal.nousresearch.com/privacy)).

## Connect

- Base URL: `https://inference-api.nousresearch.com/v1`
- Key: `NOUS_PORTAL_API_KEY` — get one at <https://portal.nousresearch.com>
- Callable ids: `upstage/solar-mini-4-5:free`
- Note: Replace `upstage/solar-mini4:free` in saved configurations with the listed ID. If the API returns `missing tags` or `missing user tag`, try adding `"tags":["user=my-app"]` to the request body. Use a non-personal label.

Try it from your terminal with your key in `NOUS_PORTAL_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://inference-api.nousresearch.com/v1/chat/completions \
  -H "Authorization: Bearer $NOUS_PORTAL_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"upstage/solar-mini-4-5:free","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the models catalog at <https://inference-api.nousresearch.com/v1/models>, free rows carrying `:free`, each listed family checked for a zero price
- Source: <https://portal.nousresearch.com/>
- Source: <https://portal.nousresearch.com/models>
- Source: <https://hermes-agent.nousresearch.com/docs/guides/run-nemotron-3-ultra-free>
- Source: <https://inference-api.nousresearch.com/v1/models>
- Source: <https://portal.nousresearch.com/terms>
- Source: <https://portal.nousresearch.com/privacy>
- Source: <https://portal.nousresearch.com/api/openapi>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-18` — Free models changed: added solar-mini-4.5
- `2026-12-11` — Free models changed: dropped solar-mini-4, step-3.7-flash
- `2026-11-17` — Free models changed: dropped beam-1.0
- `2026-11-02` — Free models changed: added beam-1.0
- `2026-11-01` — Free models changed: dropped laguna-s-2.1, laguna-xs-2.1
- `2026-10-29` — Free models changed: dropped longcat-2.0
- `2026-10-27` — Free models changed: dropped longcat-2.5-preview
- `2026-10-21` — Free models changed: added solar-mini-4
- `2026-10-15` — Free models changed: dropped ling-3.0-flash-fin, ling-3.0-flash-sante
- `2026-10-13` — Free models changed: added longcat-2.5-preview
- `2026-10-01` — Free models changed: dropped solar-pro-4
- `2026-09-30` — Free models changed: added laguna-xs-2.1, ling-3.0-flash-fin, ling-3.0-flash-sante, longcat-2.0, solar-pro-4
- `2026-09-16` — Added: Nous Research's inference portal behind its Hermes Agent: a $0 Free plan limited to the models it prices at zero — eight on 2026-09-16, Step 3.7 Flash and Laguna S 2.1 among them — on an OpenAI-compatible API

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
