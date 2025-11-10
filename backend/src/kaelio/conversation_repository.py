import uuid

from pydantic import BaseModel

from kaelio.chat import LLMMessage, UserContent


class Conversation(BaseModel):
    id: str
    messages: list[LLMMessage]


class ConversationRepository:
    def __init__(self):
        self.conversations = {}

    async def new_conversation(self, initial_message: str) -> Conversation:
        conversation_id = str(uuid.uuid4())
        new_conversation = Conversation(
            id=conversation_id,
            messages=[LLMMessage(content=UserContent(text=initial_message))],
        )
        self.conversations[conversation_id] = new_conversation
        return new_conversation

    async def get_conversation(self, conversation_id: str) -> Conversation:
        return self.conversations[conversation_id]

    async def add_messages_to_conversation(
        self, conversation_id: str, messages: list[LLMMessage]
    ) -> Conversation:
        conversation = self.conversations[conversation_id]
        conversation.messages.extend(messages)
        return conversation

    async def list_conversations(self) -> list[Conversation]:
        return list(self.conversations.values())
