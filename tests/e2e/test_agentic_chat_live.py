"""Smoke-test the running agent, LiteLLM, and Bedrock with make test LIVE=1."""

import os

import httpx
import pytest

from agentic_platform.core.models.api_models import AgenticResponse


@pytest.mark.e2e
@pytest.mark.skipif(os.environ.get("LIVE") != "1", reason="Enable live smoke testing with make test LIVE=1")
def test_agentic_chat_live():
    base_url = os.environ.get("AGENTIC_CHAT_BASE_URL", "http://localhost:8080")
    with httpx.Client(base_url=base_url, timeout=120, trust_env=False) as client:
        try:
            health = client.get("/health", timeout=5)
        except httpx.RequestError as error:
            pytest.fail(f"Cannot reach the chat agent at {base_url}. Start make dev agentic_chat. {error}")

        assert health.status_code == 200, f"Agent health check returned HTTP {health.status_code}"
        assert health.json() == {"status": "healthy"}

        try:
            response = client.post(
                "/invoke",
                json={
                    "message": {
                        "role": "user",
                        "content": [{"type": "text", "text": "What is 17 times 23?"}],
                    },
                    "max_tokens": 128,
                },
            )
        except httpx.RequestError as error:
            pytest.fail(f"Chat invocation failed. Check the agent and LiteLLM logs. {error}")

    assert response.status_code == 200, (
        f"Chat invocation returned HTTP {response.status_code}. "
        "Check the agent and LiteLLM logs, Bedrock credentials, and model access."
    )
    result = AgenticResponse.model_validate(response.json())
    assert result.message.role == "assistant"
    assert result.text and result.text.strip(), "Chat invocation returned no assistant text"
