export type UserContent = {
  message_type: "text";
  text: string;
};

export type ToolContent = {
  message_type: "tool";
  name: string;
  call_id: string;
  arguments: Record<string, unknown>;
  output?: Record<string, unknown>;
};

export type AssistantContent = {
  message_type: "assistant";
  text: string;
};

export type LLMMessage = {
  id?: string;
  content: UserContent | ToolContent | AssistantContent;
};

export type Conversation = {
  id: string;
  messages: LLMMessage[];
};

export type CompleteResponse = {
  conversation_id: string;
  response: {
    content:
      | {
          message_type: "text";
          text: string;
        }
      | {
          message_type: "tool";
          name: string;
          call_id: string;
          arguments: Record<string, unknown>;
        };
  };
};

