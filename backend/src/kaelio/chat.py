from typing import Literal

from pydantic import BaseModel, Field


class UserContent(BaseModel):
    message_type: Literal["text"] = "text"
    text: str


class ToolContent(BaseModel):
    message_type: Literal["tool"] = "tool"
    arguments: dict
    call_id: str
    name: str
    output: dict | None = None


class AssistantContent(BaseModel):
    message_type: Literal["assistant"] = "assistant"
    text: str


class LLMMessage(BaseModel):
    content: AssistantContent | ToolContent | UserContent = Field(
        discriminator="message_type"
    )


class LLMTextResponse(BaseModel):
    message_type: Literal["text"] = "text"
    text: str


class LLMResponse(BaseModel):
    content: LLMTextResponse | ToolContent = Field(discriminator="message_type")
