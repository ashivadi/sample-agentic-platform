"""Evaluate arithmetic answers from the running chat agent with make test-evals."""

import json
import logging
import os
import re
from pathlib import Path

import httpx
import pytest

from agentic_platform.core.models.api_models import AgenticResponse

EVAL_FILE = Path(__file__).with_name("arithmetic.jsonl")
logger = logging.getLogger(__name__)


@pytest.fixture(scope="module")
def eval_set():
    examples = [json.loads(line) for line in EVAL_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert examples, f"The eval dataset is empty: {EVAL_FILE}"
    return examples


@pytest.mark.e2e
def test_arithmetic_answers(eval_set):
    base_url = os.environ.get("AGENTIC_CHAT_BASE_URL", "http://localhost:8080")
    with httpx.Client(base_url=base_url, timeout=120, trust_env=False) as client:
        for example in eval_set:
            response = client.post(
                "/invoke",
                json={
                    "message": {
                        "role": "user",
                        "content": [{"type": "text", "text": example["question"]}],
                    },
                },
            )
            assert response.status_code == 200, f"Chat invocation returned HTTP {response.status_code}"
            result = AgenticResponse.model_validate(response.json())
            assert result.message.role == "assistant"
            answer = result.text or ""
            expected = str(example["expected_answer"])
            # Match the expected number without accepting values such as 1391 or 391.5.
            pattern = rf"(?<![\d.-]){re.escape(expected)}(?!\d|[.,]\d)"
            matched = re.search(pattern, answer) is not None
            logger.info(
                "Question: %r | Expected: %r | Answer: %r | Result: %s",
                example["question"], expected, answer, "PASS" if matched else "FAIL",
            )
            assert matched, (
                f"Question: {example['question']!r}. Expected {expected!r} in the assistant answer, got {answer!r}"
            )
