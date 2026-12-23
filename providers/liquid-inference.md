---
layout: default
title: 'Liquid Inference (Architect) free tier: limits, free models, verified 2026-12-21'
description: Inference exchange with a daily allowance for models offered at zero price. Create a workspace API key to use it without a balance or card. The daily allowance covers requests to Free models. Provider offers and prices change. Paid requests reserve a price cap and settle the actual usage and fee…
permalink: /providers/liquid-inference/
last_modified_at: 2026-12-23
crumb: Liquid Inference (Architect)
---

{% raw %}

# Liquid Inference (Architect) free tier

🧭 Aggregators (one key, many providers) · no card · not offered in mainland China, Russia, Iran and 3 more places · **live** — last verified by a probe on 2026-12-21; the probe since has not found that evidence, and 3 misses in a row archive the row · [inference.ai.exchange](https://inference.ai.exchange) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Inference exchange with a daily allowance for models offered at zero price. Create a workspace API key to use it without a balance or card.

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Free plan: 50 requests/day per account. The limit resets at 00:00 UTC.

The daily allowance covers requests to Free models. Provider offers and prices change. Paid requests reserve a price cap and settle the actual usage and fee. The vendor documents a separate bonus, "Your first top-up of $10 or more adds $2 of free credit." The winning provider handles the request under its own terms. The exchange stores usage receipts and saved workloads. Optional caches and the Auto classifier have separate handling. Four named regions of Ukraine are excluded in addition to the listed countries.

## Where it is offered

Not offered in mainland China, Russia, Iran, Syria, Cuba and North Korea ([source](https://inference.ai.exchange/docs/availability.md), read 2026-11-03). That leaves out 8.3% of the developers GitHub counts, beyond the countries under comprehensive US embargo ([Innovation Graph](https://innovationgraph.github.com/), 2026 Q1).

## Connect

- Base URL: `https://router.inference.ai.exchange/v1`
- Key: `LIQUID_INFERENCE_API_KEY` — get one at <https://inference.ai.exchange>
- Callable ids: none listed — Open the exchange's live model list to find a current zero-price offer.
- Note: Use a workspace API key and check the current prices before sending from a funded workspace. The public /models lists supported parameters. An explicit retention_policy of none also prevents the Auto classifier from receiving prompts.

Check your key from your terminal — with it in `LIQUID_INFERENCE_API_KEY`, the vendor's catalog lists the models it can call:

```sh
curl -s https://router.inference.ai.exchange/v1/models \
  -H "Authorization: Bearer $LIQUID_INFERENCE_API_KEY"
```

## Evidence

- Probe: the page at <https://architect.co/inference/pricing/>, anchored on `Every account starts on Free`, `A request to such a model costs nothing, and it needs no balance`; ids checked in <https://router.inference.ai.exchange/v1/models>
- Source: <https://inference.ai.exchange/docs/quickstart.md>
- Source: <https://inference.ai.exchange/docs/fees.md>
- Source: <https://inference.ai.exchange/docs/data-handling.md>
- Source: <https://inference.ai.exchange/docs/availability.md>
- Source: <https://inference.ai.exchange/docs/provider.md>
- Source: <https://inference.ai.exchange/docs/keys.md>
- Source: <https://inference.ai.exchange/docs/market.md>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-11-03` — Added: Inference exchange where providers compete to serve API requests, with a no-card starting credit for new workspaces

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
