import pytest

from kaelio.chat import (
    AssistantContent,
    LLMMessage,
    LLMResponse,
    LLMTextResponse,
    ToolContent,
    UserContent,
)
from kaelio.conversation import ConversationUnitOfWork
from kaelio.conversation_repository import Conversation, ConversationRepository
from kaelio.duckdb import DuckDB


@pytest.fixture
def conversation_repository() -> ConversationRepository:
    return ConversationRepository()


@pytest.fixture
def conversation_uow(
    conversation_repository: ConversationRepository,
) -> ConversationUnitOfWork:
    return ConversationUnitOfWork(conversation_repository=conversation_repository)


@pytest.mark.asyncio
async def test_conversation_unit_of_work(conversation_uow: ConversationUnitOfWork):
    conversation = await conversation_uow.new_conversation("Hello, world!")
    conversation = await conversation_uow.get_conversation(conversation.id)
    assert conversation == Conversation(
        id=conversation.id,
        messages=[
            LLMMessage(content=UserContent(message_type="text", text="Hello, world!"))
        ],
    )


@pytest.mark.asyncio
async def test_conversation_unit_of_work_add_llm_response_to_conversation(
    conversation_uow: ConversationUnitOfWork,
):
    conversation = await conversation_uow.new_conversation("Hello, world!")
    conversation = await conversation_uow.add_llm_response_to_conversation(
        conversation.id,
        [
            LLMResponse(
                content=LLMTextResponse(message_type="text", text="Hello, world!")
            )
        ],
    )
    assert conversation == Conversation(
        id=conversation.id,
        messages=[
            LLMMessage(content=UserContent(message_type="text", text="Hello, world!")),
            LLMMessage(
                content=AssistantContent(message_type="assistant", text="Hello, world!")
            ),
        ],
    )
    assert conversation.messages == [
        LLMMessage(content=UserContent(message_type="text", text="Hello, world!")),
        LLMMessage(
            content=AssistantContent(message_type="assistant", text="Hello, world!")
        ),
    ]


@pytest.mark.asyncio
async def test_conversation_unit_of_work_add_new_user_message_to_conversation(
    conversation_uow: ConversationUnitOfWork,
):
    conversation = await conversation_uow.new_conversation("Hello, world!")
    conversation = await conversation_uow.add_new_user_message_to_conversation(
        conversation.id, "Hello, world!"
    )
    assert conversation.messages == [
        LLMMessage(content=UserContent(message_type="text", text="Hello, world!")),
        LLMMessage(content=UserContent(message_type="text", text="Hello, world!")),
    ]


@pytest.mark.asyncio
async def test_conversation_unit_of_work_get_conversation(
    conversation_uow: ConversationUnitOfWork,
):
    conversation = await conversation_uow.new_conversation("Hello, world!")
    assert await conversation_uow.get_conversation(conversation.id) == conversation


@pytest.mark.asyncio
async def test_conversation_unit_of_work_list_conversations(
    conversation_uow: ConversationUnitOfWork,
):
    first = await conversation_uow.new_conversation("First")
    second = await conversation_uow.new_conversation("Second")

    conversations = await conversation_uow.list_conversations()

    assert conversations == [first, second]


@pytest.mark.asyncio
async def test_conversation_unit_of_work_can_accept_tool_call(
    conversation_uow: ConversationUnitOfWork,
):
    duckdb = DuckDB()
    conversation = await conversation_uow.new_conversation("Hello, world!")
    conversation = await conversation_uow.add_llm_response_to_conversation(
        conversation.id,
        [
            LLMResponse(
                content=LLMTextResponse(message_type="text", text="Hello, world!")
            ),
            LLMResponse(
                content=ToolContent(
                    message_type="tool",
                    name="check_query",
                    call_id="1",
                    arguments={"sql": "SELECT * FROM customers"},
                    output=None,
                )
            ),
        ],
    )
    conversation, _ = await conversation_uow.accept_tool_call(
        conversation.id,
        "1",
        tools=[duckdb.check_query, duckdb.sample_rows, duckdb.describe_database],
    )
    last_message = conversation.messages[-1]
    assert last_message.content.message_type == "tool"
