---
layout: default
title: 'dl.new free tier: limits, free models, verified 2026-12-23'
description: DeepSeek coding API with a shared weekly allowance for Chat Completions and Messages. Sign in with GitHub. New or flagged accounts may be declined. One Free account per person. Cached input counts at 2% and other tokens count in full. Fewer cache hits reduce the number of tokens you can use…
permalink: /providers/dl-new/
last_modified_at: 2026-12-23
crumb: dl.new
---

{% raw %}

# dl.new free tier

🧭 Aggregators (one key, many providers) · no card · provisional — added on 2026-12-23, a regular row from the first probe it passes on or after 2027-01-06 · **live** — last verified by a probe on 2026-12-23 · [dl.new](https://dl.new/free) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

DeepSeek coding API with a shared weekly allowance for Chat Completions and Messages

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Vendor estimate: 10,000,000 tokens/week per account (95.5% caching applied). Your Free tokens reset every Monday at 00:00 UTC.

Sign in with GitHub. New or flagged accounts may be declined. One Free account per person. Cached input counts at 2% and other tokens count in full. Fewer cache hits reduce the number of tokens you can use. Requests pause at the limit without overage charges. Independent providers process requests. Moderation can inspect parts of prompts and retain a short safety summary for 90 days.

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://dl.new/terms), read 2026-12-23).

## What happens to what you send

Training policy not established. In the vendor's words: “We buy model access from independent inference providers.” ([source](https://dl.new/trust)).

## Connect

- Base URL: `https://api.dl.new/v1`
- Key: `DL_NEW_API_KEY` — get one at <https://dl.new/keys>
- Anthropic-format base (Claude Code's `ANTHROPIC_BASE_URL`): `https://api.dl.new/anthropic`
- Callable ids: `deepseek/deepseek-v4.1-flash-1214`
- Note: Use an inference key. Management keys cannot run models.

Try it from your terminal with your key in `DL_NEW_API_KEY` — it goes from your machine to the vendor and nowhere else:

```sh
curl -s https://api.dl.new/v1/chat/completions \
  -H "Authorization: Bearer $DL_NEW_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"deepseek/deepseek-v4.1-flash-1214","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://dl.new/free>, anchored on `A Free account can make an API key`, `cached tokens count at 2% and fresh input and output count in full`, `Anyone with a GitHub account, no card`, `deepseek/deepseek-v4.1-flash-1214`
- Source: <https://dl.new/trust>
- Source: <https://dl.new/privacy>
- Source: <https://dl.new/terms>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-23` — Added: DeepSeek coding API with a shared weekly allowance for Chat Completions and Messages

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
