---
layout: default
title: 'Z.ai (Zhipu GLM) free tier: limits, free models, verified 2026-12-23'
description: 'Free text and vision models on the OpenAI-compatible GLM Flash API. Free models: glm-4.5-flash, glm-4.6v-flash, glm-4.7-flash. Input and output are free for the listed models. Free cached storage alone does not cover inference on the flagship models. No numerical usage allowance is published. API…'
permalink: /providers/zai-glm/
last_modified_at: 2026-12-23
crumb: Z.ai (Zhipu GLM)
model_sort: true
---

{% raw %}

# Z.ai (Zhipu GLM) free tier

🔌 LLM APIs with free tier · no card · **live** — last verified by a probe on 2026-12-23 · [z.ai](https://z.ai) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Free text and vision models on the OpenAI-compatible GLM Flash API

## Free models

<span data-model-sort-inline><span data-model-family="glm-4.5-flash">`glm-4.5-flash`</span>, <span data-model-family="glm-4.6v-flash">[`glm-4.6v-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-4.6v-flash/)</span>, <span data-model-family="glm-4.7-flash">[`glm-4.7-flash`](https://mvalentsev.github.io/awesome-free-ai-coding/models/glm-4.7-flash/)</span></span>

## Limits, in the vendor's words

Free Flash models: Usage allowance: amount not published (period not published) per account

Input and output are free for the listed models. Free cached storage alone does not cover inference on the flagship models. No numerical usage allowance is published. API terms allow training for safety, abuse prevention, feedback and troubleshooting.

## Where it is offered

Not offered in Cuba, Iran or North Korea, under comprehensive US embargo, and in no other country the vendor names ([source](https://docs.z.ai/legal-agreement/terms-of-use), read 2026-09-26). In the vendor's words: “You confirm that you are not located in the following regions: Iran, North Korea, Cuba, Crimea, Donetsk, or Zaporizhzhia”.

## What happens to what you send

What you send may be used to train or improve models. In the vendor's words: “We will not train models on such User Content, except as necessary to prevent abuse, maintain the safety and security of the Services, improve our safety mechanisms, or address feedback and troubleshooting requests you submit.” ([source](https://docs.z.ai/legal-agreement/terms-of-use)).

## Connect

- Base URL: `https://api.z.ai/api/paas/v4`
- Key: `ZAI_GLM_API_KEY` — get one at <https://z.ai/manage-apikey/apikey-list>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://api.z.ai/api/anthropic`
- Callable ids: `glm-4.5-flash`, `glm-4.6v-flash`, `glm-4.7-flash`
- Note: Use a general API key for the listed Flash models. Coding Plan keys use a separate endpoint. The Claude Code guide covers Coding Plan models and does not confirm free Flash access through the Messages API.

Try it from your terminal with your key in `ZAI_GLM_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.z.ai/api/paas/v4/chat/completions \
  -H "Authorization: Bearer $ZAI_GLM_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"glm-4.7-flash","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://docs.z.ai/guides/overview/pricing.md>, anchored on `GLM-4.7-Flash | Free | Free | Free | Free`, `GLM-4.5-Flash | Free | Free | Free | Free`, `GLM-4.6V-Flash | Free | Free | Free | Free`
- Source: <https://docs.z.ai/guides/overview/pricing>
- Source: <https://docs.z.ai/devpack/tool/claude>
- Source: <https://docs.z.ai/guides/overview/pricing.md>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-08-14` — Free models changed: added glm-4.5-flash, glm-4.6v-flash
- `2026-07-27` — Free models changed: added glm-4.7-flash; dropped glm-4.5
- `2026-07-19` — Added: GLM Flash models free on the API (OpenAI-compatible at api.z.ai/api/paas/v4)

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
