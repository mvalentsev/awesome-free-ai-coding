# Claude Code on a free lane — generated from registry.yaml, do not edit by hand.
# Each function points Claude Code at a gateway this list verifies twice a week:
# the vendor documents the Anthropic-format route, and the probe confirms it still
# answers. Usage:  source configs/free-llm.env.example  (fill the key you use),
# then  source configs/claude-code.sh  and run the function named after the row,
# e.g. claude-openrouter-free. Works in bash and zsh.
# A function stops while its key is not set: without one, Claude Code sends the
# gateway the next credential it holds, your own sign-in included.

# ── OpenRouter (free models) · get a key: https://openrouter.ai/settings/keys
#    callable ids: nvidia/nemotron-3-ultra-550b-a55b:free, nvidia/nemotron-3.5-lightning:free, nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free, google/gemma-4-31b-it:free, google/gemma-4-26b-a4b-it:free, openrouter/free, nvidia/nemotron-3.5-super-vl:free, recursive/flint-v1.1:free, liquid/lfm-3-1.7b:free, z-ai/glm-5.3:free, prime-intellect/intellect-4:free, particle-ai/particle-1:free
claude-openrouter-free() {
  if [ -z "${OPENROUTER_API_KEY:-}" ]; then
    echo "claude-openrouter-free: set OPENROUTER_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://openrouter.ai/api" \
  ANTHROPIC_AUTH_TOKEN="$OPENROUTER_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="nvidia/nemotron-3-ultra-550b-a55b:free" \
  claude "$@"
}

# ── Requesty · get a key: https://app.requesty.ai/api-keys
#    callable ids: nvidia/nemotron-3-ultra-550b-a55b, nvidia/nemotron-3-nano-omni-30b-a3b-reasoning, google/gemma-4-31b-it, nvidia/nemotron-3.5-lightning-30b-a3b
claude-requesty() {
  if [ -z "${REQUESTY_API_KEY:-}" ]; then
    echo "claude-requesty: set REQUESTY_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://router.requesty.ai" \
  ANTHROPIC_AUTH_TOKEN="$REQUESTY_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="nvidia/nemotron-3-ultra-550b-a55b" \
  claude "$@"
}

# ── AIHubMix (free models) · get a key: https://console.aihubmix.com/workspaces/default/keys
#    callable ids: coding-glm-5.2-free, coding-glm-5.1-free, north-mini-code-free, nemotron-3-ultra-550b-a55b-free, agents-a1-free, coding-glm-4.6-free, coding-glm-4.7-free, coding-glm-5-free, coding-glm-5-turbo-free, coding-glm-5.3-flash-free, coding-glm-5.3-free, coding-minimax-m2-free, coding-minimax-m2.1-free, coding-minimax-m2.5-free, coding-minimax-m2.7-free, coding-minimax-m3-free, glm-4.7-flash-free, intern-s2-free, lfm-2.5-2.6b-free, mimo-v2-flash-free, nemotron-3-nano-omni-30b-a3b-reasoning-free, nemotron-3.5-lightning-free, xiaomi-mimo-v2.6-flash-free, xiaomi-mimo-v2.6-pro-free, gemma-4-26b-a4b-it-free, gemma-4-31b-it-free, flint-v1.0-free, nemotron-3.5-super-vl-free, ernie-5.5-flash-preview-free, particle-1-free, lfm-3-1.7b-free, flint-v1.1-free, glm-5.3-free, intellect-4-free
claude-aihubmix() {
  if [ -z "${AIHUBMIX_API_KEY:-}" ]; then
    echo "claude-aihubmix: set AIHUBMIX_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://aihubmix.com" \
  ANTHROPIC_AUTH_TOKEN="$AIHUBMIX_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="coding-glm-5.2-free" \
  claude "$@"
}

# ── Z.ai (Zhipu GLM) · get a key: https://z.ai/manage-apikey/apikey-list
#    callable ids: glm-4.7-flash, glm-4.5-flash, glm-4.6v-flash
claude-zai-glm() {
  if [ -z "${ZAI_GLM_API_KEY:-}" ]; then
    echo "claude-zai-glm: set ZAI_GLM_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://api.z.ai/api/anthropic" \
  ANTHROPIC_AUTH_TOKEN="$ZAI_GLM_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="glm-4.7-flash" \
  claude "$@"
}

# ── Vercel AI Gateway · card required · get a key: https://vercel.com/dashboard/ai-gateway/api-keys
#    callable ids: nvidia/nemotron-3.5-lightning-free, stealth/glyph-cluster, recursive/flint-v1.1
claude-vercel-ai-gateway() {
  if [ -z "${VERCEL_AI_GATEWAY_API_KEY:-}" ]; then
    echo "claude-vercel-ai-gateway: set VERCEL_AI_GATEWAY_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://ai-gateway.vercel.sh" \
  ANTHROPIC_AUTH_TOKEN="$VERCEL_AI_GATEWAY_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="nvidia/nemotron-3.5-lightning-free" \
  claude "$@"
}

# ── Inferbase · get a key: https://inferbase.ai/docs/getting-started/quickstart
#    Free offer conditions: https://mvalentsev.github.io/awesome-free-ai-coding/providers/inferbase/
#    callable ids: auto
claude-inferbase() {
  if [ -z "${INFERBASE_API_KEY:-}" ]; then
    echo "claude-inferbase: set INFERBASE_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://api.inferbase.ai" \
  ANTHROPIC_AUTH_TOKEN="$INFERBASE_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="auto" \
  claude "$@"
}

# ── KRAFTON Raon · get a key: https://raon-console.krafton.ai/
#    callable ids: raon-1-mini
claude-krafton-raon() {
  if [ -z "${KRAFTON_RAON_API_KEY:-}" ]; then
    echo "claude-krafton-raon: set KRAFTON_RAON_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://raon-api.krafton.ai" \
  ANTHROPIC_AUTH_TOKEN="$KRAFTON_RAON_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="raon-1-mini" \
  claude "$@"
}

# ── dl.new · get a key: https://dl.new/keys
#    callable ids: deepseek/deepseek-v4.1-flash-1214
claude-dl-new() {
  if [ -z "${DL_NEW_API_KEY:-}" ]; then
    echo "claude-dl-new: set DL_NEW_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://api.dl.new/anthropic" \
  ANTHROPIC_AUTH_TOKEN="$DL_NEW_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="deepseek/deepseek-v4.1-flash-1214" \
  claude "$@"
}

# ── Token Harbor · get a key: https://tokenharbor.ai/dashboard/api-keys
#    callable ids: deepseek-v4.1-flash:free, mimo-v2.6-flash:free
claude-token-harbor() {
  if [ -z "${TOKEN_HARBOR_API_KEY:-}" ]; then
    echo "claude-token-harbor: set TOKEN_HARBOR_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://tokenharbor.ai" \
  ANTHROPIC_AUTH_TOKEN="$TOKEN_HARBOR_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="deepseek-v4.1-flash:free" \
  claude "$@"
}

# ── InferAll · get a key: https://inferall.ai/keys
#    callable ids: nvidia/nemotron-3.5-super-vl-120b-a12b, nvidia/nemotron-3-nano-omni-30b-a3b-reasoning, nvidia/nemotron-3.5-lightning-30b-a3b, poolside/laguna-xs-2.1, thinkingmachines/inkling-2-mini, qwen/qwen4-35b-a3b, nvidia/nemotron-3-ultra-550b-a55b, thinkingmachines/inkling-2-small
claude-inferall() {
  if [ -z "${INFERALL_API_KEY:-}" ]; then
    echo "claude-inferall: set INFERALL_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://api.inferall.ai" \
  ANTHROPIC_AUTH_TOKEN="$INFERALL_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_CUSTOM_HEADERS='X-Inferall-Routing: exact' \
  ANTHROPIC_MODEL="nvidia/nemotron-3.5-super-vl-120b-a12b" \
  claude "$@"
}

# ── SuperToken · get a key: https://supertoken.id/login
#    callable ids: supertoken/step-3.5-flash, supertoken/step-3.5-flash-2603, supertoken/step-3.7-flash, supertoken/step-5
claude-supertoken() {
  if [ -z "${SUPERTOKEN_API_KEY:-}" ]; then
    echo "claude-supertoken: set SUPERTOKEN_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://api.supertoken.id" \
  ANTHROPIC_AUTH_TOKEN="$SUPERTOKEN_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="supertoken/step-3.5-flash" \
  claude "$@"
}

# ── AMD Radeon Cloud Token Factory · get a key: https://developer.amd.com.cn/login?source=bjOVsdlfc
#    callable ids: MiMo-V2.6-Flash, DeepSeek-V4.1-Flash, DeepSeek-V4-Flash, GLM-5.3-Flash, Qwen3.8-27B, Gemma-4-31B-IT, MiniCPM-V-4.7-35B-A3B, MiniCPM-V-4.7-1B, MiniCPM5-2B, Hy4.1-flash, Qwen4-35B-A3B, Qwen3.8-Flash-Next, Muse-Glimmer-1.5-30B, ROCm-Handbook-27B
claude-amd-token-factory() {
  if [ -z "${AMD_TOKEN_FACTORY_API_KEY:-}" ]; then
    echo "claude-amd-token-factory: set AMD_TOKEN_FACTORY_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://developer.amd.com.cn/radeon/api" \
  ANTHROPIC_AUTH_TOKEN="$AMD_TOKEN_FACTORY_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="MiMo-V2.6-Flash" \
  claude "$@"
}

# ── Opper · get a key: https://platform.opper.ai/settings/api-keys
#    callable ids: gemini/gemma-4-31b, gemini/gemma-4-26b-moe
claude-opper() {
  if [ -z "${OPPER_API_KEY:-}" ]; then
    echo "claude-opper: set OPPER_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://api.opper.ai/v3/compat" \
  ANTHROPIC_AUTH_TOKEN="$OPPER_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="gemini/gemma-4-31b" \
  claude "$@"
}

# ── Heli · get a key: https://getheli.ru/register
#    callable ids: z-ai/glm-5.3:free, prime-intellect/intellect-4:free, recursive/flint-v1.1:free, liquid/lfm-3-1.7b:free, particle-ai/particle-1:free, nvidia/nemotron-3.5-super-vl:free, nvidia/nemotron-3.5-lightning:free, nvidia/nemotron-3-ultra-550b-a55b:free, nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free, google/gemma-4-26b-a4b-it:free, google/gemma-4-31b-it:free
claude-heli() {
  if [ -z "${HELI_API_KEY:-}" ]; then
    echo "claude-heli: set HELI_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://getheli.ru" \
  ANTHROPIC_AUTH_TOKEN="$HELI_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="z-ai/glm-5.3:free" \
  claude "$@"
}

# ── The Grid · get a key: https://app.thegrid.ai/profile
#    Free offer conditions: https://mvalentsev.github.io/awesome-free-ai-coding/providers/the-grid/
#    callable ids: agent-prime, code-prime, agent-max
claude-the-grid() {
  if [ -z "${THE_GRID_API_KEY:-}" ]; then
    echo "claude-the-grid: set THE_GRID_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://messages-beta.api.thegrid.ai" \
  ANTHROPIC_AUTH_TOKEN="$THE_GRID_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="agent-prime" \
  claude "$@"
}

# ── Gonka Broker · get a key: https://app.gonkabroker.com/signup
#    Free offer conditions: https://mvalentsev.github.io/awesome-free-ai-coding/providers/gonka-broker/
#    callable ids: MiniMaxAI/MiniMax-M2.7, deepseek-ai/DeepSeek-V4-Flash-0731, zai-org/GLM-5.3-Flash
claude-gonka-broker() {
  if [ -z "${GONKA_BROKER_API_KEY:-}" ]; then
    echo "claude-gonka-broker: set GONKA_BROKER_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://proxy.gonkabroker.com" \
  ANTHROPIC_AUTH_TOKEN="$GONKA_BROKER_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="MiniMaxAI/MiniMax-M2.7" \
  claude "$@"
}

# ── Moark (Gitee AI) · get a key: https://moark.com/dashboard/tokens
#    callable ids: deepseek-v4-flash-0731
claude-moark() {
  if [ -z "${MOARK_API_KEY:-}" ]; then
    echo "claude-moark: set MOARK_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://moark.com/anthropic" \
  ANTHROPIC_AUTH_TOKEN="$MOARK_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="deepseek-v4-flash-0731" \
  claude "$@"
}

# ── Wireseal · get a key: https://wireseal.dev/keys
#    callable ids: nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free, nvidia/nemotron-3.5-lightning:free, nvidia/nemotron-3.5-super-vl:free, reflection/beam-contributor, recursive/flint-v1.1:free, upstage/solar-mini-4-5-free, liquid/lfm-3-1.7b:free, stealth/glyph-cluster, prime-intellect/intellect-4:free
claude-wireseal() {
  if [ -z "${WIRESEAL_API_KEY:-}" ]; then
    echo "claude-wireseal: set WIRESEAL_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://api.wireseal.dev" \
  ANTHROPIC_AUTH_TOKEN="$WIRESEAL_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free" \
  claude "$@"
}

# ── hackrouter · get a key: https://hackrouter.ai/docs/quickstart
#    Free offer conditions: https://mvalentsev.github.io/awesome-free-ai-coding/providers/hackrouter/
#    callable ids: deepseek-v4.1-flash, deepseek-v4.1-flash-uncensored, glm-5.3-flash, kimi-k3.1-pro, glm-5.3-uncensored, qwen4-35b-uncensored, kimi-k3.1-pro-uncensored
claude-hackrouter() {
  if [ -z "${HACKROUTER_API_KEY:-}" ]; then
    echo "claude-hackrouter: set HACKROUTER_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://api.hackrouter.ai" \
  ANTHROPIC_AUTH_TOKEN="$HACKROUTER_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="deepseek-v4.1-flash" \
  claude "$@"
}

# ── FreeInference (Harvard SEAS) · get a key: https://freeinference.org
#    callable ids: glm-5.3-flash, deepseek-v4-flash, qwen3.6-35b, qwen4-35b-a3b
claude-freeinference() {
  if [ -z "${FREEINFERENCE_API_KEY:-}" ]; then
    echo "claude-freeinference: set FREEINFERENCE_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://freeinference.org/anthropic" \
  ANTHROPIC_AUTH_TOKEN="$FREEINFERENCE_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="glm-5.3-flash" \
  claude "$@"
}

# ── Fireworks AI · get a key: https://app.fireworks.ai/settings/users/api-keys
#    Free offer conditions: https://mvalentsev.github.io/awesome-free-ai-coding/providers/fireworks-ai/
#    callable ids: accounts/fireworks/models/deepseek-v4p1-flash, accounts/fireworks/models/glm-5p3-flash, accounts/fireworks/models/minimax-m3, accounts/fireworks/models/glm-5p3, accounts/fireworks/models/kimi-k3
claude-fireworks-ai() {
  if [ -z "${FIREWORKS_AI_API_KEY:-}" ]; then
    echo "claude-fireworks-ai: set FIREWORKS_AI_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://api.fireworks.ai/inference" \
  ANTHROPIC_AUTH_TOKEN="$FIREWORKS_AI_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="accounts/fireworks/models/deepseek-v4p1-flash" \
  claude "$@"
}

# ── RouterPlex · get a key: https://routerplex.com/sign-up
#    Free offer conditions: https://mvalentsev.github.io/awesome-free-ai-coding/providers/routerplex/
#    callable ids: deepseek-v4-flash, glm-5.3-flash, claude-sonnet-4-6
claude-routerplex() {
  if [ -z "${ROUTERPLEX_API_KEY:-}" ]; then
    echo "claude-routerplex: set ROUTERPLEX_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://api.routerplex.com" \
  ANTHROPIC_AUTH_TOKEN="$ROUTERPLEX_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="deepseek-v4-flash" \
  claude "$@"
}

# ── abliteration.ai · get a key: https://abliteration.ai/console
#    Free offer conditions: https://mvalentsev.github.io/awesome-free-ai-coding/providers/abliteration-ai/
#    callable ids: abliterated-model-large-flash, abliterated-model-large-v2, abliterated-model, abliterated-model-large, arlen-1, abliterated-model-large-flash-v2
claude-abliteration-ai() {
  if [ -z "${ABLITERATION_AI_API_KEY:-}" ]; then
    echo "claude-abliteration-ai: set ABLITERATION_AI_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://api.abliteration.ai" \
  ANTHROPIC_AUTH_TOKEN="$ABLITERATION_AI_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="abliterated-model-large-flash" \
  claude "$@"
}

# ── Impossibl · get a key: https://impossibl.com/dashboard
#    Free offer conditions: https://mvalentsev.github.io/awesome-free-ai-coding/providers/impossibl/
#    callable ids: openai/gpt-4o-mini
claude-impossibl() {
  if [ -z "${IMPOSSIBL_API_KEY:-}" ]; then
    echo "claude-impossibl: set IMPOSSIBL_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://api.impossibl.com" \
  ANTHROPIC_AUTH_TOKEN="$IMPOSSIBL_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="openai/gpt-4o-mini" \
  claude "$@"
}

# ── Standard Compute · get a key: https://standardcompute.com/signup
#    Free offer conditions: https://mvalentsev.github.io/awesome-free-ai-coding/providers/standardcompute/
#    callable ids: anthropic/claude-standardcompute, StandardCompute
claude-standardcompute() {
  if [ -z "${STANDARDCOMPUTE_API_KEY:-}" ]; then
    echo "claude-standardcompute: set STANDARDCOMPUTE_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://api.stdcmpt.com" \
  ANTHROPIC_AUTH_TOKEN="$STANDARDCOMPUTE_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="anthropic/claude-standardcompute" \
  claude "$@"
}

# ── Freepi · get a key: https://freepi.ai/dashboard/api
#    Free offer conditions: https://mvalentsev.github.io/awesome-free-ai-coding/providers/freepi/
#    callable ids: deepseek-v4.1-flash
claude-freepi() {
  if [ -z "${FREEPI_API_KEY:-}" ]; then
    echo "claude-freepi: set FREEPI_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://inference.freepi.ai" \
  ANTHROPIC_AUTH_TOKEN="$FREEPI_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="deepseek-v4.1-flash" \
  claude "$@"
}

# ── ModelScope API-Inference (Alibaba) · get a key: https://modelscope.cn/my/myaccesstoken
#    Free offer conditions: https://mvalentsev.github.io/awesome-free-ai-coding/providers/modelscope/
#    callable ids: deepseek-ai/DeepSeek-V4.1-Flash, deepseek-ai/DeepSeek-V4-Pro, ZhipuAI/GLM-5.2, MiniMax/MiniMax-M3, Qwen/Qwen3.8-27B, Qwen/Qwen3.8-Flash-Next, stepfun-ai/Step-3.7-Flash, Qwen/Qwen3.5-397B-A17B, nex-agi/Nex-N2.5-Pro, deepseek-ai/DeepSeek-V4-Flash-0731, ZhipuAI/GLM-4.7-Flash
claude-modelscope() {
  if [ -z "${MODELSCOPE_API_KEY:-}" ]; then
    echo "claude-modelscope: set MODELSCOPE_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://api-inference.modelscope.cn" \
  ANTHROPIC_AUTH_TOKEN="$MODELSCOPE_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="deepseek-ai/DeepSeek-V4.1-Flash" \
  claude "$@"
}

# ── Tencent Cloud TokenHub · get a key: https://console.cloud.tencent.com/tokenhub/apikey
#    callable ids: kimi-k3, glm-5.3, hy3, minimax-m3
claude-tencent-tokenhub() {
  if [ -z "${TENCENT_TOKENHUB_API_KEY:-}" ]; then
    echo "claude-tencent-tokenhub: set TENCENT_TOKENHUB_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://tokenhub.tencentmaas.com" \
  ANTHROPIC_AUTH_TOKEN="$TENCENT_TOKENHUB_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="kimi-k3" \
  claude "$@"
}

# ── SiliconFlow (China) · get a key: https://cloud.siliconflow.cn/account/ak
#    callable ids: XingChenAGI/Xing4.0-29B, Qwen/Qwen3-8B, THUDM/GLM-4-9B-0414, THUDM/GLM-Z1-9B-0414, deepseek-ai/DeepSeek-R1-0528-Qwen3-8B, Qwen/Qwen3.5-4B, Qwen/Qwen2.5-7B-Instruct
claude-siliconflow-cn() {
  if [ -z "${SILICONFLOW_CN_API_KEY:-}" ]; then
    echo "claude-siliconflow-cn: set SILICONFLOW_CN_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://api.siliconflow.cn" \
  ANTHROPIC_AUTH_TOKEN="$SILICONFLOW_CN_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="XingChenAGI/Xing4.0-29B" \
  claude "$@"
}

# ── Modelis · get a key: https://modelishub.com/keys
#    Free offer conditions: https://mvalentsev.github.io/awesome-free-ai-coding/providers/modelis/
#    callable ids: deepseek-v4-flash, deepseek-v4-pro
claude-modelis() {
  if [ -z "${MODELIS_API_KEY:-}" ]; then
    echo "claude-modelis: set MODELIS_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://modelishub.com" \
  ANTHROPIC_AUTH_TOKEN="$MODELIS_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="deepseek-v4-flash" \
  claude "$@"
}

# ── Abliterator.ai · get a key: https://abliterator.ai/keys
#    Free offer conditions: https://mvalentsev.github.io/awesome-free-ai-coding/providers/abliterator-ai/
#    callable ids: deepseek-v4.1-flash-abliterated, kimi-k3.1-pro-abliterated
claude-abliterator-ai() {
  if [ -z "${ABLITERATOR_AI_API_KEY:-}" ]; then
    echo "claude-abliterator-ai: set ABLITERATOR_AI_API_KEY first (configs/free-llm.env.example)" >&2
    return 1
  fi
  ANTHROPIC_BASE_URL="https://abliterator.ai" \
  ANTHROPIC_AUTH_TOKEN="$ABLITERATOR_AI_API_KEY" \
  ANTHROPIC_API_KEY="" \
  ANTHROPIC_MODEL="deepseek-v4.1-flash-abliterated" \
  claude "$@"
}

