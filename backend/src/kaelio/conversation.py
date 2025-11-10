from typing import Any

from kaelio.chat import LLMMessage, LLMResponse, ToolContent, UserContent
from kaelio.conversation_repository import Conversation, ConversationRepository
from kaelio.openai_adapter import llm_response_to_llm_message


class ConversationUnitOfWork:
    def __init__(self, conversation_repository: ConversationRepository):
        self.conversation_repository = conversation_repository

    async def new_conversation(self, initial_message: str) -> Conversation:
        print(
            "--------------------------------NEW_CONVERSATION--------------------------------"
        )
        return await self.conversation_repository.new_conversation(initial_message)

    async def get_conversation(self, conversation_id: str) -> Conversation:
        print(
            "--------------------------------GET_CONVERSATION--------------------------------"
        )
        print(conversation_id)
        print(
            "--------------------------------GET_CONVERSATION--------------------------------"
        )
        print()
        return await self.conversation_repository.get_conversation(conversation_id)

    async def add_llm_response_to_conversation(
        self, conversation_id: str, responses: list[LLMResponse]
    ) -> Conversation:
        print(
            "--------------------------------ADD_LLM_RESPONSE_TO_CONVERSATION--------------------------------"
        )
        print(conversation_id)
        print(responses)
        print(
            "--------------------------------ADD_LLM_RESPONSE_TO_CONVERSATION--------------------------------"
        )
        print()
        conversation = await self.conversation_repository.get_conversation(
            conversation_id
        )
        existing_call_ids = {
            msg.content.call_id
            for msg in conversation.messages
            if msg.content.message_type == "tool"
        }

        messages_to_add = []
        for response in responses:
            llm_message = llm_response_to_llm_message(response)
            if (
                llm_message.content.message_type == "tool"
                and llm_message.content.call_id in existing_call_ids
            ):
                # Update existing tool message if it's already in the conversation
                for i, msg in enumerate(conversation.messages):
                    if (
                        msg.content.message_type == "tool"
                        and msg.content.call_id == llm_message.content.call_id
                    ):
                        conversation.messages[i] = llm_message
                        break
            else:
                messages_to_add.append(llm_message)

        return await self.conversation_repository.add_messages_to_conversation(
            conversation_id, messages_to_add
        )

    async def list_conversations(self) -> list[Conversation]:
        print(
            "--------------------------------LIST_CONVERSATIONS--------------------------------"
        )
        print()
        return await self.conversation_repository.list_conversations()

    async def add_new_user_message_to_conversation(
        self, conversation_id: str, message: str
    ) -> Conversation:
        print(
            "--------------------------------ADD_NEW_USER_MESSAGE_TO_CONVERSATION--------------------------------"
        )
        print(conversation_id)
        print(message)
        print(
            "--------------------------------ADD_NEW_USER_MESSAGE_TO_CONVERSATION--------------------------------"
        )
        print()
        return await self.conversation_repository.add_messages_to_conversation(
            conversation_id,
            [LLMMessage(content=UserContent(message_type="text", text=message))],
        )

    async def accept_tool_call(
        self, conversation_id: str, call_id: str, tools: list[Any]
    ) -> tuple[Conversation, ToolContent]:
        conversation = await self.conversation_repository.get_conversation(
            conversation_id
        )
        tool_message = None
        for message in conversation.messages:
            if (
                message.content.message_type == "tool"
                and message.content.call_id == call_id
            ):
                tool_message = message
                break
        else:
            raise ValueError(f"Tool call {call_id} not found")
        assert isinstance(tool_message.content, ToolContent)

        # Execute the tool
        tool = next(
            (
                tool
                for tool in tools
                if tool._tool_dict["name"] == tool_message.content.name
            ),
            None,
        )
        if tool is None:
            raise ValueError(f"Tool {tool_message.content.name} not found")
        print(
            "--------------------------------ACCEPT_TOOL_CALL--------------------------------"
        )
        print(conversation_id)
        print(call_id)
        print(tool_message.content.name)
        print(
            "--------------------------------ACCEPT_TOOL_CALL--------------------------------"
        )
        print()
        result = tool(**tool_message.content.arguments)

        # Update the tool message with the output
        output = result
        if hasattr(result, "model_dump"):
            output = result.model_dump()

        updated_content = ToolContent(
            message_type="tool",
            name=tool_message.content.name,
            call_id=tool_message.content.call_id,
            arguments=tool_message.content.arguments,
            output=output,
        )

        # Replace the message in the conversation
        updated_message = LLMMessage(content=updated_content)
        updated_messages = []
        for msg in conversation.messages:
            if msg.content.message_type == "tool" and msg.content.call_id == call_id:
                updated_messages.append(updated_message)
            else:
                updated_messages.append(msg)

        # Update the conversation
        conversation.messages = updated_messages
        self.conversation_repository.conversations[conversation_id] = conversation

        return conversation, updated_content
