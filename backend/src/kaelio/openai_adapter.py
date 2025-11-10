import json
from typing import Any, Protocol

import openai
from openai import AsyncOpenAI

from .chat import (
    AssistantContent,
    LLMMessage,
    LLMResponse,
    LLMTextResponse,
    ToolContent,
    UserContent,
)
from .system_instructions import SYSTEM_INSTRUCTIONS


def openai_response_to_llm_response(
    response: openai.types.responses.Response,
) -> list[LLMResponse]:
    llm_responses = []
    for item in response.output:
        if item.type == "function_call":
            llm_responses.append(
                LLMResponse(
                    content=ToolContent(
                        message_type="tool",
                        name=item.name,
                        call_id=item.call_id,
                        arguments=json.loads(item.arguments),
                        output=None,
                    )
                )
            )

        if item.type == "message":
            message_text = ""
            for content in item.content:
                match content.type:
                    case "output_text":
                        message_text += content.text
                    case "refusal":
                        # TODO: Handle refusal
                        message_text += content.refusal
                    case _:
                        raise ValueError(f"Unknown content type: {content.type}")

            llm_responses.append(
                LLMResponse(
                    content=LLMTextResponse(message_type="text", text=message_text)
                )
            )
    return llm_responses


def llm_response_to_llm_message(response: LLMResponse) -> LLMMessage:
    match response.content:
        case LLMTextResponse(text=text):
            return LLMMessage(
                content=AssistantContent(message_type="assistant", text=text)
            )
        case ToolContent() as tool_content:
            # Don't execute the tool here - store it without output
            # It will be executed when the user accepts it
            return LLMMessage(content=tool_content)


def llm_messages_to_openai_messages(
    message: LLMMessage,
) -> list[openai.types.responses.ResponseInputItemParam]:
    match message.content:
        case UserContent(message_type="text", text=text):
            return [{"role": "user", "content": text}]
        case AssistantContent(message_type="assistant", text=text):
            return [{"role": "assistant", "content": text}]
        case ToolContent(
            message_type="tool",
            name=name,
            call_id=call_id,
            output=output,
            arguments=arguments,
        ) if output is not None:
            # Only include tool calls that have been executed (have output)
            return [
                {
                    "type": "function_call",
                    "name": name,
                    "arguments": json.dumps(arguments),
                    "call_id": call_id,
                },
                {
                    "type": "function_call_output",
                    "call_id": call_id,
                    "output": json.dumps(output),
                },
            ]
        case ToolContent():
            # Tool call without output - skip it (not yet accepted)
            return []
        case _:
            raise ValueError(f"Unknown message type: {message}")


class AICompletionProtocol(Protocol):
    async def send_message(
        self, message: LLMMessage, previous_messages: list[LLMMessage], tools: list[Any]
    ) -> list[LLMResponse]:
        pass


class OpenAICompletion:
    def __init__(
        self,
        instructions: str,
        api_key: str | None,
    ):
        if api_key:
            self.client = AsyncOpenAI(api_key=api_key)
        else:
            self.client = AsyncOpenAI()
        self.instructions = instructions

    async def send_message(
        self, message: LLMMessage, previous_messages: list[LLMMessage], tools: list[Any]
    ) -> list[LLMResponse]:
        input: list[openai.types.responses.ResponseInputItemParam] = [
            {
                "role": "system",
                "content": self.instructions,
            }
        ]
        for previous_message in previous_messages:
            input.extend(llm_messages_to_openai_messages(previous_message))
        input.extend(llm_messages_to_openai_messages(message))
        print(
            "--------------------------------SEND_MESSAGE_TO_OPENAI--------------------------------"
        )
        print(
            "--------------------------------OPENAI_INPUT--------------------------------"
        )
        print(json.dumps(input, indent=4))
        print(
            "--------------------------------OPENAI_INPUT--------------------------------"
        )
        print()
        response = await self.client.responses.create(
            model="gpt-5-mini",
            input=input,
            tools=tools,
        )
        print(
            "--------------------------------OPENAI_RESPONSE--------------------------------"
        )
        print(json.dumps(response.model_dump(), indent=4))
        print(
            "--------------------------------OPENAI_RESPONSE--------------------------------"
        )
        print()
        llm_responses = openai_response_to_llm_response(response)
        return llm_responses
