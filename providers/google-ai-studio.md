---
layout: default
title: 'Google AI Studio (Gemini API) free tier: limits, free models, verified 2026-12-10'
description: 'Free tier on the Gemini API, priced model by model rather than as one account quota. Free models: gemini-3.5-flash-lite, gemini-2.5-flash-lite, gemini-3-flash, gemini-3.1-flash-lite, gemini-3.6-flash, gemini-3.8-flash and 2 more. Free eligibility is priced per model. The current Flash, Flash-Lite…'
permalink: /providers/google-ai-studio/
last_modified_at: 2026-12-10
crumb: Google AI Studio (Gemini API)
model_sort: true
---

{% raw %}

# Google AI Studio (Gemini API) free tier

🔌 LLM APIs with free tier · no card · not offered in mainland China, Russia, Hong Kong and 12 more places · **live** — last verified by a probe on 2026-12-10 · [aistudio.google.com](https://aistudio.google.com) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Free tier on the Gemini API, priced model by model rather than as one account quota

## Free models

<span data-model-sort-inline><span data-model-family="gemini-3.5-flash-lite">[`gemini-3.5-flash-lite`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemini-3.5-flash-lite/)</span>, <span data-model-family="gemini-2.5-flash-lite">`gemini-2.5-flash-lite`</span>, <span data-model-family="gemini-3-flash">[`gemini-3-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemini-3-flash/)</span>, <span data-model-family="gemini-3.1-flash-lite">[`gemini-3.1-flash-lite`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemini-3.1-flash-lite/)</span>, <span data-model-family="gemini-3.6-flash">[`gemini-3.6-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemini-3.6-flash/)</span>, <span data-model-family="gemini-3.8-flash">[`gemini-3.8-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemini-3.8-flash/)</span>, <span data-model-family="gemini-4-hydrogen">[`gemini-4-hydrogen`](https://mvalentsev.github.io/awesome-free-ai-coding/models/gemini-4-hydrogen/)</span>, <span data-model-family="gemma-4">`gemma-4`</span></span>

## Limits, in the vendor's words

Usage allowance: see your account for values (period not published) per project per model

Free eligibility is priced per model. The current Flash, Flash-Lite and Gemma rows have a free input/output column; Gemini 3.1 Pro Preview and Omni Flash do not. For Gemini 2.5 Flash-Lite, Google is "limiting access to the 2.5 models to users who have actively used them in the past". Actual rate limits are visible after signing in to AI Studio. Unpaid usage may improve Google products. In the EEA, Switzerland and the UK, Paid Services data-use terms exclude training and "apply to all Services, including Google AI Studio and unpaid quota in the Gemini API". Google permits "only Paid Services when making API Clients available to users" in those regions. Context caching is free on the Flash models and unavailable on the Flash-Lite ones.

## Where it is offered

Offered in the 231 countries and territories its list names, not in mainland China, Russia, Hong Kong, Iran, Belarus, Myanmar, Afghanistan, Cuba and 7 more places ([source](https://ai.google.dev/gemini-api/docs/available-regions), read 2026-11-23). That leaves out 10.5% of the developers GitHub counts, beyond the countries under comprehensive US embargo ([Innovation Graph](https://innovationgraph.github.com/), 2026 Q1). In the vendor's words: “The Gemini API and Google AI Studio are available in the following countries and territories”.

## What happens to what you send

What you send may be used to train or improve models. In the vendor's words: “When you use Unpaid Services, including, for example, Google AI Studio and the unpaid quota on Gemini API, Google uses the content you submit to the Services and any generated responses to provide, improve, and develop Google products and services and machine learning technologies” ([source](https://ai.google.dev/gemini-api/terms)).

## Connect

- Base URL: `https://generativelanguage.googleapis.com/v1beta/openai/`
- Key: `GOOGLE_AI_STUDIO_API_KEY` — get one at <https://aistudio.google.com/apikey>
- Callable ids: `gemini-3.5-flash-lite`, `gemini-2.5-flash-lite`, `gemini-3-flash-preview`, `gemini-3.1-flash-lite`, `gemini-3.6-flash`, `gemini-3.8-flash`, `gemini-4-hydrogen`, `gemma-4-26b-a4b-it`, `gemma-4-31b-it`
- Note: Pass the key as Bearer. Google says "API requests to `gemini-2.5-pro` automatically route to the replacement model, `gemini-3.8-flash`" and "API requests to `gemini-2.5-flash` automatically route to the replacement model, `gemini-3.5-flash-lite`". The replacements apply their own rates. Use their IDs directly. Hydrogen supports implicit caching. Explicit caching is unavailable.

Try it from your terminal with your key in `GOOGLE_AI_STUDIO_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://generativelanguage.googleapis.com/v1beta/openai/chat/completions \
  -H "Authorization: Bearer $GOOGLE_AI_STUDIO_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"gemini-3.8-flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://ai.google.dev/gemini-api/docs/pricing>, anchored on `gemini-3.8-flash`, `free of charge`
- Source: <https://ai.google.dev/gemini-api/docs/pricing>
- Source: <https://ai.google.dev/gemini-api/docs/rate-limits>
- Source: <https://ai.google.dev/gemini-api/docs/changelog>
- Source: <https://ai.google.dev/gemma/docs/core/gemma_on_gemini_api>
- Source: <https://ai.google.dev/gemini-api/docs/models/gemini-3.7-flash>
- Source: <https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash>
- Source: <https://ai.google.dev/gemini-api/docs/models/gemini-2.5-flash-lite>
- Source: <https://ai.google.dev/gemini-api/docs/deprecations>
- Source: <https://ai.google.dev/gemini-api/docs/models/gemini-4-hydrogen>
- Source: <https://ai.google.dev/gemini-api/docs/openai>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-03` — Free models changed: dropped gemini-2.5-flash, gemini-2.5-pro
- `2026-11-26` — Free models changed: added gemini-4-hydrogen
- `2026-11-11` — Free models changed: added gemini-2.5-flash, gemini-2.5-flash-lite, gemini-2.5-pro
- `2026-10-28` — Free models changed: dropped gemini-3.5-flash, gemini-3.7-flash
- `2026-09-25` — Free models changed: added gemini-3-flash, gemini-3.1-flash-lite, gemini-3.5-flash, gemini-3.6-flash, gemma-4
- `2026-09-23` — Free models changed: dropped gemini-2.5-pro
- `2026-09-07` — Free models changed: added gemini-3.8-flash
- `2026-08-14` — Free models changed: added gemini-2.5-pro, gemini-3.5-flash-lite, gemini-3.7-flash; dropped gemini-2.5
- `2026-07-19` — Added: Free tier for Gemini 2.5 Flash/Pro API

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
