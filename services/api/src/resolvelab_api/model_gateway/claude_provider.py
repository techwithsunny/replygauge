"""Claude through LangChain. The only file that imports LangChain model or Anthropic types."""

from __future__ import annotations

import logging
import warnings
from decimal import Decimal
from typing import Any

from anthropic import APIStatusError, APITimeoutError, DefaultHttpxClient
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage
from langsmith import tracing_context
from pydantic import SecretStr

from .gateway import (
    ModelCallTimedOut,
    ModelGatewayError,
    ModelProviderRejected,
    ProviderConfiguration,
    ProviderRequest,
    ProviderResponse,
)

# At DEBUG the SDK logs whole requests, ticket text included.
logging.getLogger("anthropic").setLevel(logging.INFO)
# This warning quotes the part of an answer that did not fit the SDK's types.
warnings.filterwarnings("ignore", message="Pydantic serializer warnings", category=UserWarning)


class ClaudeProvider:
    # Prices per million tokens, read on 2026-12-25 from
    # https://platform.claude.com/docs/en/about-claude/pricing
    configuration = ProviderConfiguration(
        provider="anthropic",
        model="claude-opus-5-6",
        configuration_id="langchain-claude-opus-5-6-low-v1",
        input_usd_per_million_tokens=Decimal("4"),
        output_usd_per_million_tokens=Decimal("20"),
    )

    def __init__(self, api_key: SecretStr, *, http_client: Any | None = None) -> None:
        self._api_key = api_key
        # A redirect would carry the prompt to another host.
        self._http_client = http_client or DefaultHttpxClient(follow_redirects=False)

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        failure: ModelGatewayError
        try:
            return self._generate(request)
        except APITimeoutError:
            failure = ModelCallTimedOut("Model provider did not answer in time")
        except APIStatusError as error:
            failure = (
                ModelProviderRejected(f"Model provider rejected the request ({error.status_code})")
                if 400 <= error.status_code < 500
                else ModelGatewayError("Model provider failed")
            )
        except Exception:
            failure = ModelGatewayError("Model provider failed")
        # Raised out here so the original error, which can hold the prompt and key, isn't attached.
        raise failure

    def _generate(self, request: ProviderRequest) -> ProviderResponse:
        chat = ChatAnthropic(
            model_name=self.configuration.model,
            api_key=self._api_key,
            # Set here so an environment variable can't send ticket text to another host.
            base_url="https://api.anthropic.com",
            max_tokens_to_sample=request.max_output_tokens,
            timeout=request.timeout_seconds,
            # The gateway budgets for its own second attempt. A hidden retry would not be counted.
            max_retries=0,
            effort="low",
            stop=None,
            cache=False,
            http_client=self._http_client,
        )
        prompt = request.prompt
        if request.validation_feedback is not None:
            prompt = f"{prompt}\n{request.validation_feedback}\nReturn a corrected JSON object."
        # The gateway calls this on its own thread, where the draft workflow's tracing switch
        # does not apply. LangSmith would upload ticket text if its variables were ever set.
        with tracing_context(enabled=False):
            message = chat.invoke([HumanMessage(prompt)])
        finish_reason = str(message.response_metadata.get("stop_reason", "unknown"))
        usage = message.usage_metadata
        # LangChain fills missing counts with zero, which would book a paid call as free.
        if usage is None or not all(
            type(count) is int and count > 0
            for count in (usage["input_tokens"], usage["output_tokens"])
        ):
            raise ModelGatewayError("Model provider returned no token usage")
        return ProviderResponse(
            raw_output=message.text,
            input_tokens=usage["input_tokens"],
            output_tokens=usage["output_tokens"],
            provider_latency_ms=0,
            finish_reason=finish_reason,
        )
