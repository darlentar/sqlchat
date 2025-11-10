from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from kaelio.chat import (
    AssistantContent,
    LLMMessage,
    LLMResponse,
    LLMTextResponse,
    ToolContent,
    UserContent,
)
from kaelio.openai_adapter import AICompletionProtocol
from kaelio.server import CompleteRequest, CompleteResponse, build_app
from kaelio.tool_function import tool_function


class StubLLMResponse(BaseModel):
    content: AssistantContent


CHECK_QUERY_TEXT = "Can you validate my SQL query?"
CHECK_QUERY_CALL_ID = "call-check-query"
CHECK_QUERY_ARGS = {"sql": "SELECT 1"}


@tool_function
def describe_database() -> dict:
    """
    Describe the database schema.
    """
    return {"message": "Database schema described"}


@pytest.fixture
def stub_ai_completion():
    class StubAICompletion(AICompletionProtocol):
        async def send_message(
            self,
            message: LLMMessage,
            previous_messages: list[LLMMessage],
            tools: list[Any],
        ) -> list[LLMResponse]:
            match message.content:
                case UserContent(message_type="text", text="Hello, world!"):
                    return [
                        LLMResponse(
                            content=LLMTextResponse(
                                message_type="text", text="Hello, world!"
                            )
                        )
                    ]
                case UserContent(message_type="text", text="My name is John Doe."):
                    return [
                        LLMResponse(
                            content=LLMTextResponse(
                                message_type="text", text="Hello John Doe!"
                            )
                        )
                    ]
                case UserContent(
                    message_type="text", text="Can I get back the conversation history?"
                ):
                    return [
                        LLMResponse(
                            content=LLMTextResponse(
                                message_type="text", text="Yes of course!"
                            )
                        )
                    ]
                case UserContent(message_type="text", text=text) if (
                    text == CHECK_QUERY_TEXT
                ):
                    return [
                        LLMResponse(
                            content=ToolContent(
                                message_type="tool",
                                name="check_query",
                                call_id=CHECK_QUERY_CALL_ID,
                                arguments=CHECK_QUERY_ARGS,
                                output=None,
                            )
                        )
                    ]
                case UserContent(message_type="text", text="SELECT 1"):
                    # This is sent by handle_check_query_messages to check_sql_query_agent
                    return [
                        LLMResponse(
                            content=ToolContent(
                                message_type="tool",
                                name="check_query",
                                call_id="call-check-query-validation",
                                arguments={"sql": "SELECT 1"},
                                output=None,
                            )
                        )
                    ]
                case ToolContent() as tool_content if (
                    tool_content.name == "check_query"
                    and tool_content.call_id == CHECK_QUERY_CALL_ID
                    and tool_content.output is not None
                ):
                    result_message = tool_content.output.get(
                        "message", "No validation message"
                    )
                    return [
                        LLMResponse(
                            content=LLMTextResponse(
                                message_type="text",
                                text=f"Query validation result: {result_message}",
                            )
                        )
                    ]
                case ToolContent() as tool_content if (
                    tool_content.name == "check_query"
                    and tool_content.call_id == "call-check-query-validation"
                    and tool_content.output is not None
                ):
                    # This is the tool content returned from handle_check_query_messages
                    # after validation. The main LLM should respond with a text message.
                    result_message = tool_content.output.get(
                        "message", "No validation message"
                    )
                    return [
                        LLMResponse(
                            content=LLMTextResponse(
                                message_type="text",
                                text=f"Query validation result: {result_message}",
                            )
                        )
                    ]
                case _:
                    raise ValueError(f"Unknown message: {message}")

    return StubAICompletion()


def test_a_user_can_start_a_conversation(stub_ai_completion):
    client = TestClient(
        build_app(
            ai_completion=stub_ai_completion, check_sql_query_agent=stub_ai_completion
        )
    )
    response = client.post(
        "/complete",
        json=CompleteRequest(
            message=UserContent(message_type="text", text="Hello, world!")
        ).model_dump(),
    )
    assert (
        response.json()
        == CompleteResponse(
            conversation_id=response.json()["conversation_id"],
            response=LLMResponse(
                content=LLMTextResponse(message_type="text", text="Hello, world!")
            ),
        ).model_dump()
    )
    assert response.status_code == 200


def test_a_user_can_list_conversations(stub_ai_completion):
    client = TestClient(
        build_app(
            ai_completion=stub_ai_completion, check_sql_query_agent=stub_ai_completion
        )
    )
    start_response = client.post(
        "/complete",
        json=CompleteRequest(
            message=UserContent(message_type="text", text="Hello, world!")
        ).model_dump(),
    )
    assert start_response.status_code == 200

    list_response = client.get("/conversations")
    assert list_response.status_code == 200
    conversations = list_response.json()
    assert len(conversations) == 1
    listed_conversation = conversations[0]
    assert listed_conversation["id"] == start_response.json()["conversation_id"]
    assert len(listed_conversation["messages"]) >= 1
    assert listed_conversation["messages"][0]["content"]["text"] == "Hello, world!"


def test_a_user_can_continue_a_conversation(stub_ai_completion):
    client = TestClient(
        build_app(
            ai_completion=stub_ai_completion,
            check_sql_query_agent=stub_ai_completion,
        )
    )
    response = client.post(
        "/complete",
        json=CompleteRequest(
            message=UserContent(message_type="text", text="Hello, world!")
        ).model_dump(),
    )
    response = client.post(
        f"/complete/{response.json()['conversation_id']}",
        json=CompleteRequest(
            message=UserContent(message_type="text", text="My name is John Doe.")
        ).model_dump(),
    )
    assert (
        response.json()
        == CompleteResponse(
            conversation_id=response.json()["conversation_id"],
            response=LLMResponse(
                content=LLMTextResponse(message_type="text", text="Hello John Doe!")
            ),
        ).model_dump()
    )
    assert response.status_code == 200


def test_a_user_can_get_back_conversation(stub_ai_completion):
    client = TestClient(
        build_app(
            ai_completion=stub_ai_completion, check_sql_query_agent=stub_ai_completion
        )
    )
    response = client.post(
        "/complete",
        json=CompleteRequest(
            message=UserContent(
                message_type="text", text="Can I get back the conversation history?"
            )
        ).model_dump(),
    )
    assert response.status_code == 200
    assert (
        response.json()
        == CompleteResponse(
            conversation_id=response.json()["conversation_id"],
            response=LLMResponse(
                content=LLMTextResponse(message_type="text", text="Yes of course!")
            ),
        ).model_dump()
    )


@pytest.mark.skip(reason="Have to be fixed")
def test_a_user_can_accept_a_tool_call(stub_ai_completion):
    mock_tools = [describe_database]
    client = TestClient(
        build_app(
            ai_completion=stub_ai_completion,
            check_sql_query_agent=stub_ai_completion,
            tools_override=mock_tools,
        )
    )
    start_response = client.post(
        "/complete",
        json=CompleteRequest(
            message=UserContent(message_type="text", text=CHECK_QUERY_TEXT)
        ).model_dump(),
    )
    assert start_response.status_code == 200
    start_payload = start_response.json()
    assert start_payload["response"]["content"]["message_type"] == "text"

    conversation_id = start_payload["conversation_id"]
    call_id = start_payload["response"]["content"]["call_id"]
    tool_response = client.post(f"/complete/{conversation_id}/tool/{call_id}")

    assert tool_response.status_code == 200
    expected = CompleteResponse(
        conversation_id=conversation_id,
        response=LLMResponse(
            content=LLMTextResponse(
                message_type="text", text="Query validation result: Valid SQL query"
            )
        ),
    )
    assert tool_response.json() == expected.model_dump()
