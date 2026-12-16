# Centralized Bedrock model IDs — single place to bump when models are deprecated.
# Agents can import and override these per-agent if needed.
#
# Two forms exist because LiteLLM proxy routing uses the non-prefixed model name
# (e.g. "anthropic.claude-...") while direct Bedrock API calls use an inference
# profile ID (e.g. "global.anthropic.claude-...").

# Direct Bedrock API calls (BedrockModel, bedrock-runtime converse)
HAIKU_MODEL_ID = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
SONNET_MODEL_ID = "global.anthropic.claude-sonnet-5-5"
NOVA_LITE_MODEL_ID = "us.amazon.nova-lite-v1:0"

# LiteLLM proxy model names (must match model_name entries in litellm_config.yaml)
HAIKU_LITELLM_MODEL_ID = "anthropic.claude-haiku-4-5-20251001-v1:0"
SONNET_LITELLM_MODEL_ID = "anthropic.claude-sonnet-5-5"
ERGO_LITELLM_MODEL_ID = "amazon.ergo-1.0"
OPUS_LITELLM_MODEL_ID = "anthropic.claude-opus-5-5"
SOL_LITELLM_MODEL_ID = "openai.gpt-6.2-sol"
