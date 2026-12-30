---
layout: default
title: 'AI Horde free tier: limits, free models, verified 2026-12-30'
description: Anonymous chat and tool calls on volunteer hardware. Workers receive your prompts and tool results. Use only public examples. Anonymous requests have lower priority and may be refused under load. “By default the output allowance is 512 to 4096 tokens and the input allowance is 4096 to 16384 prompt…
permalink: /providers/ai-horde/
last_modified_at: 2026-12-30
crumb: AI Horde
---

{% raw %}

# AI Horde free tier

🔌 LLM APIs with free tier · no card · provisional — added on 2026-12-30, a regular row from the first probe it passes on or after 2027-01-13 · **live** — last verified by a probe on 2026-12-30 · [aihorde.net](https://aihorde.net/) · [back to the whole list](https://mvalentsev.github.io/awesome-free-ai-coding/)

## What you get

Anonymous chat and tool calls on volunteer hardware

## Free models

No free model family is currently listed here; callable ids, where the row has them, are under Connect.

## Limits, in the vendor's words

Workers receive your prompts and tool results. Use only public examples. Anonymous requests have lower priority and may be refused under load. “By default the output allowance is 512 to 4096 tokens and the input allowance is 4096 to 16384 prompt tokens, depending on the load on eligible workers.”

## Where it is offered

The vendor names no country it keeps the offer from ([source](https://aihorde.net/api/v2/documents/terms), read 2026-12-30). In the vendor's words: “You are not located in a country that is subject to the United States government embargo”.

## Connect

- Base URL: `https://oai.aihorde.net/v1`
- Key: none — the lane is anonymous
- Callable ids: `Qwen/Qwen4-35B-A3B`
- Note: Omit the Authorization header. Check /v1/models for online workers and tool support before starting. Worker variants and available context can change between requests. Keep the prompt short, including tool definitions.

Try it from your terminal — the lane takes no key:

```sh
curl -s https://oai.aihorde.net/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"Qwen/Qwen4-35B-A3B","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'
```

## Evidence

- Probe: the page at <https://haidra-org.github.io/AI-Horde/decisions/0035-keep-anonymous-access-on-the-chat-front/>, anchored on `an anonymous chat request is served free up to the free output allowance`, `A request without an Authorization header uses the anonymous key`; ids checked in <https://oai.aihorde.net/v1/models>
- Source: <https://haidra-org.github.io/AI-Horde/decisions/0035-keep-anonymous-access-on-the-chat-front/>
- Source: <https://haidra-org.github.io/AI-Horde/how-to/send_chat_completions/>
- Source: <https://aihorde.net/api/v2/documents/terms>
- Source: <https://aihorde.net/api/v2/documents/privacy>
- Source: <https://haidra-org.github.io/AI-Horde/reference/chat_front/>
- Source: <https://haidra-org.github.io/AI-Horde/reference/service_limits/>
- Source: <https://oai.aihorde.net/v1/models>

## History

Each line is a change to what this page publishes, dated the day it reached the list, in UTC.

- `2026-12-30` — Added: Anonymous chat and tool calls on volunteer hardware

---

Generated from `registry.yaml` and re-verified twice a week; the full list, the Atom feed and the machinery are at <https://github.com/mvalentsev/awesome-free-ai-coding>.

{% endraw %}
