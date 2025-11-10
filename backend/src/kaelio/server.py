import os
from typing import Any

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from kaelio.chat import (
    LLMMessage,
    LLMResponse,
    ToolContent,
    UserContent,
)
from kaelio.conversation import ConversationUnitOfWork
from kaelio.conversation_repository import Conversation, ConversationRepository
from kaelio.duckdb import DuckDB
from kaelio.openai_adapter import (
    AICompletionProtocol,
    OpenAICompletion,
)
from kaelio.system_instructions import CHECK_SQL_QUERY_INSTRUCTIONS, SYSTEM_INSTRUCTIONS


class CompleteRequest(BaseModel):
    message: UserContent | None


class CompleteResponse(BaseModel):
    conversation_id: str
    response: LLMResponse


async def handle_check_query_messages(
    message: ToolContent, check_sql_query_agent: AICompletionProtocol, duckdb: DuckDB
) -> LLMResponse:
    match message:
        case ToolContent(name="check_query"):
            try_count = 0
            while True:
                print(
                    "--------------------------------HANDLE_CHECK_QUERY_MESSAGES--------------------------------"
                )
                print(message.arguments["sql"])
                print(
                    "--------------------------------HANDLE_CHECK_QUERY_MESSAGES--------------------------------"
                )
                print()

                validation_response = await check_sql_query_agent.send_message(
                    LLMMessage(
                        content=UserContent(
                            message_type="text",
                            text=message.arguments["sql"],
                        )
                    ),
                    previous_messages=[],
                    tools=[duckdb.check_query._tool_dict],
                )
                try_count += 1
                for response in validation_response:
                    match response.content:
                        case ToolContent():
                            query_validation_result = duckdb.check_query(
                                response.content.arguments["sql"]
                            )
                            # If the query is valid, return the response
                            if query_validation_result.error_class is None:
                                response.content.output = (
                                    query_validation_result.model_dump()
                                )
                                return LLMResponse(content=response.content)
                            else:
                                print(
                                    f"Query validation failed: {query_validation_result.error_class} {query_validation_result.message}"
                                )
                                continue
                        case _:
                            raise ValueError(
                                f"Unknown validation response: {response.content}"
                            )
                if try_count > 6:
                    raise ValueError("Failed to validate SQL query")
        case _:
            return LLMResponse(content=message)


def build_app(
    ai_completion: AICompletionProtocol,
    check_sql_query_agent: AICompletionProtocol,
    tools_override: list[Any] | None = None,
) -> FastAPI:
    conversation_repository = ConversationRepository()
    conversation_uow = ConversationUnitOfWork(
        conversation_repository=conversation_repository
    )

    duckdb = DuckDB()
    tools = (
        tools_override
        if tools_override
        else [
            duckdb.check_query,
            duckdb.sample_rows,
            duckdb.describe_database,
            duckdb.execute_sql_request,
        ]
    )
    tools_dict = [tool._tool_dict for tool in tools]
    app = FastAPI()

    # Configure CORS for localhost development
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/complete/{conversation_id}")
    async def get_conversation(conversation_id: str) -> Conversation:
        return await conversation_uow.get_conversation(conversation_id)

    @app.get("/conversations")
    async def list_conversations() -> list[Conversation]:
        return await conversation_uow.list_conversations()

    @app.post("/complete/{conversation_id}")
    async def continue_conversation(
        conversation_id: str, request: CompleteRequest
    ) -> CompleteResponse:
        conversation = await conversation_uow.get_conversation(conversation_id)
        new_message = (
            LLMMessage(content=request.message)
            if request.message is not None
            else conversation.messages[-1]
        )
        previous_messages = (
            conversation.messages
            if request.message is not None
            else conversation.messages[:-1]
        )
        while True:
            new_messages = await ai_completion.send_message(
                new_message,
                previous_messages=previous_messages,
                tools=tools_dict,
            )
            handled_messages = []
            for message in new_messages:
                match message.content:
                    case ToolContent():
                        handled_messages.append(
                            await handle_check_query_messages(
                                message.content, check_sql_query_agent, duckdb
                            )
                        )
                    case _:
                        handled_messages.append(message)
            conversation = await conversation_uow.add_llm_response_to_conversation(
                conversation_id,
                handled_messages,
            )
            for message in handled_messages:
                print(
                    "--------------------------------HANDLED_MESSAGES--------------------------------"
                )
                print(message)
                print(
                    "--------------------------------HANDLED_MESSAGES--------------------------------"
                )
                print()
            if any(
                message.content.message_type == "tool"
                and message.content.output is None
                for message in handled_messages
            ):
                return CompleteResponse(
                    conversation_id=conversation_id,
                    response=handled_messages[-1],
                )
            elif any(
                message.content.message_type == "text" for message in handled_messages
            ):
                return CompleteResponse(
                    conversation_id=conversation_id,
                    response=handled_messages[-1],
                )
            else:
                print(
                    "--------------------------------CONTINUE_CONVERSATION--------------------------------"
                )
                print(conversation.messages)
                print(
                    "--------------------------------CONTINUE_CONVERSATION--------------------------------"
                )
                print()
                new_message = conversation.messages[-1]
                previous_messages = conversation.messages[:-1]
                continue

    @app.post("/complete")
    async def complete(request: CompleteRequest) -> CompleteResponse:
        conversation = await conversation_uow.new_conversation(
            initial_message=request.message.text if request.message is not None else ""
        )
        return await continue_conversation(
            conversation.id, CompleteRequest(message=None)
        )

    @app.post("/complete/{conversation_id}/tool/{call_id}")
    async def accept_tool_call(conversation_id: str, call_id: str) -> CompleteResponse:
        # This is the conversation after accepting the current tool call.
        conversation, updated_tool_message = await conversation_uow.accept_tool_call(
            conversation_id, call_id, tools
        )

        # Check if there are any pending tool calls (ToolContent with output=None)
        pending_tool_calls = False
        for message in conversation.messages:
            if (
                message.content.message_type == "tool"
                and message.content.output is None
            ):
                pending_tool_calls = True
                break

        if not pending_tool_calls:
            # All tool calls have been executed.
            # We can now send all the messages to the LLM.
            return await continue_conversation(
                conversation_id,
                CompleteRequest(message=None),
            )
        else:
            # Not all tool calls have been executed yet.
            # Return the message of the tool that was just executed.
            return CompleteResponse(
                conversation_id=conversation_id,
                response=LLMResponse(
                    content=ToolContent(
                        message_type="tool",
                        name=updated_tool_message.name,
                        call_id=updated_tool_message.call_id,
                        arguments=updated_tool_message.arguments,
                        output=updated_tool_message.output,
                    )
                ),
            )

    return app


def run_server(host: str = "0.0.0.0", port: int = 8000) -> None:
    """Start the FastAPI server with the default OpenAI completion backend."""
    check_sql_query_agent = OpenAICompletion(
        instructions=CHECK_SQL_QUERY_INSTRUCTIONS, api_key=os.getenv("OPENAI_API_KEY")
    )
    app = build_app(
        ai_completion=OpenAICompletion(
            instructions=SYSTEM_INSTRUCTIONS, api_key=os.getenv("OPENAI_API_KEY")
        ),
        check_sql_query_agent=check_sql_query_agent,
    )
    uvicorn.run(app, host=host, port=port)
