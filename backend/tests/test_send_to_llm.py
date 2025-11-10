import os
from unittest.mock import AsyncMock, patch

import openai
import pytest

from kaelio.chat import (
    LLMMessage,
    LLMResponse,
    LLMTextResponse,
    ToolContent,
    UserContent,
)
from kaelio.openai_adapter import (
    OpenAICompletion,
    openai_response_to_llm_response,
)
from kaelio.system_instructions import SYSTEM_INSTRUCTIONS


class StubChatCompletion:
    class _ContentItem:
        def __init__(self, text: str):
            self.text = text
            self.type = "output_text"

    class _OutputItem:
        def __init__(self, response: str):
            self.type = "message"
            self.content = [StubChatCompletion._ContentItem(response)]

    def __init__(self, response: str):
        self.output = [StubChatCompletion._OutputItem(response)]
        self.status = "completed"
        self.content = [StubChatCompletion._ContentItem(response)]

    def model_dump(self):
        return {
            "output": [
                {
                    "type": item.type,
                    "content": [{"text": content.text} for content in item.content],
                }
                for item in self.output
            ],
            "status": self.status,
        }


@pytest.fixture
def expected_model() -> str:
    return "gpt-5-mini"


@pytest.fixture
def expected_input() -> str:
    return "hi"


@pytest.fixture
def expected_response() -> str:
    return "hello back"


@pytest.fixture
def openai_completion_instance():
    return OpenAICompletion(
        api_key="sk-proj-1234567890", instructions=SYSTEM_INSTRUCTIONS
    )


@pytest.fixture
def patched_client_chat_completions_create(
    openai_completion_instance, expected_response
):
    mock_create = AsyncMock(return_value=StubChatCompletion(expected_response))
    with patch.object(
        openai_completion_instance.client.responses,
        "create",
        mock_create,
    ):
        yield mock_create


@pytest.mark.asyncio
async def test_openai_completion_is_called_with_client(
    expected_model,
    expected_input,
    expected_response,
    openai_completion_instance,
    patched_client_chat_completions_create,
):
    out = await openai_completion_instance.send_message(
        LLMMessage(content=UserContent(message_type="text", text="hi")),
        previous_messages=[],
        tools=["wathervertool"],
    )
    # Check that at least one call was made
    assert patched_client_chat_completions_create.called
    # Check that the first call was made with the correct parameters
    first_call = patched_client_chat_completions_create.call_args_list[0]
    assert first_call.kwargs["model"] == expected_model
    # System instructions should be prepended before the user message
    assert len(first_call.kwargs["input"]) >= 2
    assert first_call.kwargs["input"][0] == {
        "role": "system",
        "content": SYSTEM_INSTRUCTIONS,
    }
    assert first_call.kwargs["input"][1] == {"role": "user", "content": expected_input}
    # Check that tools are provided (specific tool checks are in test_duckdb.py)
    assert "tools" in first_call.kwargs
    assert len(first_call.kwargs["tools"]) > 0
    assert out == [
        LLMResponse(
            content=LLMTextResponse(message_type="text", text=expected_response)
        )
    ]


@pytest.mark.asyncio
async def test_openai_completion_set_api_key_to_client(
    openai_completion_instance, patched_client_chat_completions_create
):
    await openai_completion_instance.send_message(
        LLMMessage(content=UserContent(message_type="text", text="hi")),
        previous_messages=[],
        tools=[],
    )
    # Verify that the client was created with the correct API key
    assert openai_completion_instance.client.api_key == "sk-proj-1234567890"


@pytest.mark.asyncio
@pytest.mark.paid
async def test_openai_completion():
    env_key = os.getenv("OPENAI_API_KEY")
    if not env_key:
        pytest.skip("OPENAI_API_KEY is not set")
    out = await OpenAICompletion(
        instructions=SYSTEM_INSTRUCTIONS, api_key=env_key
    ).send_message(
        LLMMessage(content=UserContent(message_type="text", text="Please say hello.")),
        previous_messages=[],
        tools=[],
    )
    assert len(out) == 1
    assert isinstance(out[0].content, LLMTextResponse)
    assert "ello" in out[0].content.text


@pytest.fixture
def openai_tool_call_response_factory():
    def _factory(filename):
        with open(f"gpt-5-nano/{filename}", "r") as f:
            return openai.types.responses.Response.model_validate_json(f.read())

    return _factory


@pytest.fixture(
    params=[
        (
            "response_20251109_055450.json",
            ToolContent(
                message_type="tool",
                name="get_database_schema",
                arguments={},
                call_id="call_7SryNiudjiyRMhdXVjA1MUQu",
                output=None,
            ),
            "simple_call",
        ),
        (
            "response_20251109_055536.json",
            ToolContent(
                message_type="tool",
                name="sample_rows",
                arguments={
                    "table": "transaction_data",
                    "n": 10,
                    "columns": "household_key, DAY, TRANS_TIME, STORE_ID, PRODUCT_ID, QUANTITY, SALES_VALUE",
                    "where": "",
                },
                call_id="call_cRXBz2zUWUiCCX9RRs9WWvGv",
                output=None,
            ),
            "call_with_args",
        ),
        (
            "response_20251109_055616.json",
            LLMTextResponse(
                message_type="text",
                text="Dumb response to test text response.",
            ),
            "text_response",
        ),
    ]
)
def llm_response_test_case(request, openai_tool_call_response_factory):
    filename, expected_content, response_type = request.param
    response = openai_tool_call_response_factory(filename)
    return response, expected_content, response_type


@pytest.mark.skip(reason="Forget to save the response to the file system")
def test_openai_response_to_llm_response(llm_response_test_case):
    response, expected_content, response_type = llm_response_test_case
    expected_response = LLMResponse(content=expected_content)
    assert openai_response_to_llm_response(response) == [expected_response], (
        f"{response_type} response does not match expected content"
    )


@pytest.mark.asyncio
async def test_openai_completion_send_message(
    openai_completion_instance, patched_client_chat_completions_create
):
    await openai_completion_instance.send_message(
        LLMMessage(content=UserContent(message_type="text", text="hi")),
        tools=[],
        previous_messages=[
            LLMMessage(
                content=ToolContent(
                    message_type="tool",
                    name="get_database_schema",
                    call_id="call_7SryNiudjiyRMhdXVjA1MUQu",
                    output={},
                    arguments={},
                )
            ),
        ],
    )
    assert patched_client_chat_completions_create.called
    first_call = patched_client_chat_completions_create.call_args_list[0]
    assert first_call.kwargs["input"] == [
        {
            "role": "system",
            "content": SYSTEM_INSTRUCTIONS,
        },
        {
            "type": "function_call",
            "name": "get_database_schema",
            "arguments": "{}",
            "call_id": "call_7SryNiudjiyRMhdXVjA1MUQu",
        },
        {
            "type": "function_call_output",
            "call_id": "call_7SryNiudjiyRMhdXVjA1MUQu",
            "output": "{}",
        },
        {"role": "user", "content": "hi"},
    ]
