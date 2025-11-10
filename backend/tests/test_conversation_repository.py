import pytest
import pytest_asyncio
from pydantic import BaseModel

from kaelio.chat import LLMMessage, ToolContent, UserContent
from kaelio.conversation import ConversationUnitOfWork
from kaelio.conversation_repository import Conversation, ConversationRepository


@pytest.fixture
def conversation_repository() -> ConversationRepository:
    return ConversationRepository()


@pytest_asyncio.fixture
async def new_conversation(
    conversation_repository: ConversationRepository,
) -> Conversation:
    conversation = await conversation_repository.new_conversation("Hello, world!")
    return conversation


@pytest.mark.asyncio
async def test_new_conversation(new_conversation):
    assert new_conversation.messages == [
        LLMMessage(content=UserContent(text="Hello, world!"))
    ]


@pytest.mark.asyncio
async def test_get_conversation(conversation_repository, new_conversation):
    conversation = await conversation_repository.get_conversation(new_conversation.id)
    assert conversation.messages == [
        LLMMessage(content=UserContent(text="Hello, world!"))
    ]


@pytest.mark.asyncio
async def test_add_messages_to_conversation(conversation_repository, new_conversation):
    await conversation_repository.add_messages_to_conversation(
        new_conversation.id,
        [
            LLMMessage(
                content=ToolContent(
                    message_type="tool",
                    name="test",
                    call_id="1",
                    output={"test": "test"},
                    arguments={"test": "test"},
                )
            ),
        ],
    )
    conversation = await conversation_repository.get_conversation(new_conversation.id)
    assert conversation.messages == [
        LLMMessage(content=UserContent(text="Hello, world!")),
        LLMMessage(
            content=ToolContent(
                message_type="tool",
                name="test",
                call_id="1",
                output={"test": "test"},
                arguments={"test": "test"},
            )
        ),
    ]


@pytest.mark.asyncio
async def test_list_conversations(conversation_repository):
    first = await conversation_repository.new_conversation("First")
    second = await conversation_repository.new_conversation("Second")

    conversations = await conversation_repository.list_conversations()

    assert len(conversations) == 2
    assert conversations[0] == first
    assert conversations[1] == second


class _DummyToolResult(BaseModel):
    status: str


def _dummy_tool(status: str) -> _DummyToolResult:
    return _DummyToolResult(status=status)


_dummy_tool._tool_dict = {"name": "dummy_tool"}  # type: ignore[attr-defined]


@pytest.mark.asyncio
async def test_accept_tool_call_updates_tool_output(conversation_repository):
    conversation_uow = ConversationUnitOfWork(conversation_repository)
    conversation = await conversation_uow.new_conversation("Start")
    await conversation_repository.add_messages_to_conversation(
        conversation.id,
        [
            LLMMessage(
                content=ToolContent(
                    message_type="tool",
                    name="dummy_tool",
                    call_id="call-1",
                    arguments={"status": "accepted"},
                    output=None,
                )
            )
        ],
    )

    updated_conversation, _ = await conversation_uow.accept_tool_call(
        conversation.id, "call-1", tools=[_dummy_tool]
    )

    tool_message = updated_conversation.messages[-1]
    assert tool_message.content.message_type == "tool"
    assert tool_message.content.output == {"status": "accepted"}
