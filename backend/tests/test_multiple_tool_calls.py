from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from kaelio.chat import (
    LLMMessage,
    LLMResponse,
    LLMTextResponse,
    ToolContent,
    UserContent,
)
from kaelio.openai_adapter import AICompletionProtocol
from kaelio.server import CompleteRequest, build_app
from kaelio.tool_function import tool_function


class StubLLMResponse(BaseModel):
    content: Any


@tool_function
def tool_1() -> dict:
    """Mock tool 1"""
    return {"status": "tool 1 executed"}


@tool_function
def tool_2() -> dict:
    """Mock tool 2"""
    return {"status": "tool 2 executed"}


@pytest.fixture
def stub_ai_completion_for_multiple_tools():
    class StubAICompletion(AICompletionProtocol):
        async def send_message(
            self,
            message: LLMMessage,
            previous_messages: list[LLMMessage],
            tools: list[Any],
        ) -> list[LLMResponse]:
            if (
                isinstance(message.content, UserContent)
                and message.content.text == "Call two tools"
            ):
                return [
                    LLMResponse(
                        content=ToolContent(
                            message_type="tool",
                            name="tool_1",
                            call_id="call_1",
                            arguments={},
                            output=None,
                        )
                    ),
                    LLMResponse(
                        content=ToolContent(
                            message_type="tool",
                            name="tool_2",
                            call_id="call_2",
                            arguments={},
                            output=None,
                        )
                    ),
                ]
            elif isinstance(message.content, ToolContent):
                # Check if all tools have been called
                tool_1_called = any(
                    isinstance(m.content, ToolContent)
                    and m.content.name == "tool_1"
                    and m.content.output is not None
                    for m in previous_messages + [message]
                )
                tool_2_called = any(
                    isinstance(m.content, ToolContent)
                    and m.content.name == "tool_2"
                    and m.content.output is not None
                    for m in previous_messages + [message]
                )

                if tool_1_called and tool_2_called:
                    return [
                        LLMResponse(
                            content=LLMTextResponse(
                                message_type="text", text="Both tools called"
                            )
                        )
                    ]

            return [
                LLMResponse(
                    content=LLMTextResponse(message_type="text", text="Fallback")
                )
            ]

    return StubAICompletion()


def test_a_user_can_accept_multiple_tool_calls(
    stub_ai_completion_for_multiple_tools,
):
    mock_tools = [tool_1, tool_2]
    client = TestClient(
        build_app(
            ai_completion=stub_ai_completion_for_multiple_tools,
            check_sql_query_agent=stub_ai_completion_for_multiple_tools,
            tools_override=mock_tools,
        )
    )

    # 1. Start conversation and get two tool calls
    start_response = client.post(
        "/complete",
        json=CompleteRequest(
            message=UserContent(message_type="text", text="Call two tools")
        ).model_dump(),
    )
    assert start_response.status_code == 200
    start_payload = start_response.json()
    conversation_id = start_payload["conversation_id"]

    # The first response from the server should be the last tool call
    assert start_payload["response"]["content"]["message_type"] == "tool"
    assert start_payload["response"]["content"]["name"] == "tool_2"
    assert start_payload["response"]["content"]["call_id"] == "call_2"

    # 2. Accept the first tool call
    tool_1_response = client.post(f"/complete/{conversation_id}/tool/call_1")
    assert tool_1_response.status_code == 200
    tool_1_payload = tool_1_response.json()

    # The response should be the content of the executed tool, not a final LLM response
    assert tool_1_payload["response"]["content"]["message_type"] == "tool"
    assert tool_1_payload["response"]["content"]["name"] == "tool_1"
    assert tool_1_payload["response"]["content"]["call_id"] == "call_1"
    assert tool_1_payload["response"]["content"]["output"] is not None

    # 3. Accept the second tool call
    tool_2_response = client.post(f"/complete/{conversation_id}/tool/call_2")
    assert tool_2_response.status_code == 200
    tool_2_payload = tool_2_response.json()

    # Now that all tools are called, we should get the final text response
    assert tool_2_payload["response"]["content"]["message_type"] == "text"
    assert tool_2_payload["response"]["content"]["text"] == "Both tools called"
