import { useReducer, useEffect, useRef, useCallback, useState } from "react";
import type { FormEvent } from "react";
import { API_BASE_URL } from "./constants";
import type { Conversation, CompleteResponse, LLMMessage, ToolContent } from "./types";
import { UserMessageComponent } from "./UserMessageComponent";
import { AssistantMessageComponent } from "./AssistantMessageComponent";
import { ToolCallMessageComponent } from "./ToolCallMessageComponent";

type ChatState = {
  input: string;
  conversation: Conversation | null;
  conversations: Conversation[];
  isLoading: boolean;
  isAccepting: boolean;
  acceptingCallId: string | null;
  error: string | null;
  autoAcceptTools: boolean;
  isFetchingConversations: boolean;
};

type ChatAction =
  | { type: "SET_INPUT"; input: string }
  | { type: "SET_CONVERSATION"; conversation: Conversation | null }
  | { type: "SET_CONVERSATIONS"; conversations: Conversation[] }
  | { type: "SET_LOADING"; isLoading: boolean }
  | {
      type: "SET_ACCEPTING";
      isAccepting: boolean;
      acceptingCallId: string | null;
    }
  | { type: "SET_ERROR"; error: string | null }
  | { type: "SET_AUTO_ACCEPT"; autoAcceptTools: boolean }
  | { type: "SET_LOADING_CONVERSATIONS"; isFetchingConversations: boolean }
  | {
      type: "ADD_USER_MESSAGE_TO_CONVERSATION" | "ADD_LLM_RESPONSE_TO_CONVERSATION";
      conversationId: string;
      message: LLMMessage;
    };

type AcceptToolCallOptions = {
  withUiFeedback?: boolean;
};

const initialState: ChatState = {
  input: "",
  conversation: null,
  conversations: [],
  isLoading: false,
  isAccepting: false,
  acceptingCallId: null,
  error: null,
  autoAcceptTools: false,
  isFetchingConversations: false,
};

type ToolMessage = LLMMessage & { content: ToolContent };

function isToolMessage(message: LLMMessage): message is ToolMessage {
  return message.content.message_type === "tool";
}

function createUserMessage(text: string): LLMMessage {
  return {
    content: {
      message_type: "text",
      text,
    },
  };
}

function createMessageFromResponse(
  content: CompleteResponse["response"]["content"]
): LLMMessage {
  if (content.message_type === "tool") {
    return {
      content: {
        message_type: "tool",
        name: content.name,
        call_id: content.call_id,
        arguments: content.arguments,
      },
    };
  }

  return {
    content: {
      message_type: "assistant",
      text: content.text,
    },
  };
}

async function sendConversationMessage(endpoint: string, text: string) {
  const res = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      message: {
        message_type: "text",
        text,
      },
    }),
  });

  if (!res.ok) {
    throw new Error(`Request failed with status ${res.status}`);
  }

  return (await res.json()) as CompleteResponse;
}

function chatReducer(state: ChatState, action: ChatAction): ChatState {
  switch (action.type) {
    case "SET_INPUT":
      return { ...state, input: action.input };
    case "SET_CONVERSATION":
      return { ...state, conversation: action.conversation };
    case "SET_CONVERSATIONS":
      return { ...state, conversations: action.conversations };
    case "SET_LOADING":
      return { ...state, isLoading: action.isLoading };
    case "SET_ACCEPTING":
      return {
        ...state,
        isAccepting: action.isAccepting,
        acceptingCallId: action.acceptingCallId,
      };
    case "SET_ERROR":
      return { ...state, error: action.error };
    case "SET_AUTO_ACCEPT":
      return { ...state, autoAcceptTools: action.autoAcceptTools };
    case "SET_LOADING_CONVERSATIONS":
      return { ...state, isFetchingConversations: action.isFetchingConversations };
    case "ADD_USER_MESSAGE_TO_CONVERSATION":
    case "ADD_LLM_RESPONSE_TO_CONVERSATION": {
      const currentConversation = state.conversation;
      if (!currentConversation || currentConversation.id !== action.conversationId) {
        return state;
      }

      return {
        ...state,
        conversation: {
          ...currentConversation,
          messages: [...currentConversation.messages, action.message],
        },
      };
    }
    default:
      return state;
  }
}

function getConversationPreview(conversation: Conversation) {
  if (conversation.messages.length === 0) {
    return "Empty conversation";
  }
  const firstNonTool = conversation.messages.find(
    (message) => message.content.message_type !== "tool"
  );
  if (!firstNonTool) {
    return "Tool activity only";
  }
  if (firstNonTool.content.message_type === "assistant" || firstNonTool.content.message_type === "text") {
    return firstNonTool.content.text;
  }

  return `${firstNonTool.content.name} tool call`;
}

export function Welcome() {
  const [state, dispatch] = useReducer(chatReducer, initialState);
  const {
    input,
    conversation,
    conversations,
    isLoading,
    isAccepting,
    acceptingCallId,
    error,
    autoAcceptTools,
    isFetchingConversations,
  } = state;
  const [isConversationListOpen, setConversationListOpen] = useState(false);
  const [isWaitingForLlmResponse, setIsWaitingForLlmResponse] = useState(false);
  const messagesContainerRef = useRef<HTMLDivElement>(null);
  const pendingToolCallIds = useRef<Set<string>>(new Set());
  const autoAcceptedToolCallIds = useRef<Set<string>>(new Set());
  const getMessageKey = useCallback(
    (message: Conversation["messages"][number], index: number) => {
      if (message.id) {
        return message.id;
      }

      if (message.content.message_type === "tool") {
        return `tool-${message.content.call_id}`;
      }

      const textValue =
        message.content.message_type === "text" || message.content.message_type === "assistant"
          ? message.content.text
          : index.toString();

      return `${conversation?.id ?? "new"}-${message.content.message_type}-${textValue}-${index}`;
    },
    [conversation?.id]
  );

  const fetchConversation = useCallback(async (conversation_id: string) => {
    try {
      const res = await fetch(`${API_BASE_URL}/complete/${conversation_id}`);
      if (!res.ok) {
        throw new Error(`Request failed with status ${res.status}`);
      }
      const data: Conversation = await res.json();
      dispatch({ type: "SET_CONVERSATION", conversation: data });
    } catch (err) {
      dispatch({
        type: "SET_ERROR",
        error: err instanceof Error ? err.message : "Unknown error",
      });
    }
  }, []);

  const fetchConversations = useCallback(async () => {
    dispatch({
      type: "SET_LOADING_CONVERSATIONS",
      isFetchingConversations: true,
    });
    dispatch({ type: "SET_ERROR", error: null });
    try {
      const res = await fetch(`${API_BASE_URL}/conversations`);
      if (!res.ok) {
        throw new Error(`Request failed with status ${res.status}`);
      }
      const data: Conversation[] = await res.json();
      dispatch({ type: "SET_CONVERSATIONS", conversations: data });
    } catch (err) {
      dispatch({
        type: "SET_ERROR",
        error: err instanceof Error ? err.message : "Unknown error",
      });
    } finally {
      dispatch({
        type: "SET_LOADING_CONVERSATIONS",
        isFetchingConversations: false,
      });
    }
  }, []);

  useEffect(() => {
    pendingToolCallIds.current.clear();
    autoAcceptedToolCallIds.current.clear();
  }, [conversation?.id]);

  useEffect(() => {
    if (messagesContainerRef.current) {
      messagesContainerRef.current.scrollTop =
        messagesContainerRef.current.scrollHeight;
    }
  }, [conversation?.messages]);

  useEffect(() => {
    if (!conversation) {
      setIsWaitingForLlmResponse(false);
      return;
    }

    const lastMessage = conversation.messages[conversation.messages.length - 1];
    const hasUnacceptedToolCalls = conversation.messages.some(
      (msg) => isToolMessage(msg) && !msg.content.output
    );

    if (lastMessage && lastMessage.content.message_type === "assistant" && !hasUnacceptedToolCalls) {
      setIsWaitingForLlmResponse(false);
    } else {
      setIsWaitingForLlmResponse(true);
    }
  }, [conversation]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = input.trim();
    if (!text) return;

    dispatch({ type: "SET_LOADING", isLoading: true });
    dispatch({ type: "SET_ERROR", error: null });

    try {
      const data = await sendConversationMessage(`${API_BASE_URL}/complete`, text);
      const userMessage = createUserMessage(text);
      const responseMessage = createMessageFromResponse(data.response.content);
      dispatch({
        type: "SET_CONVERSATION",
        conversation: {
          id: data.conversation_id,
          messages: [userMessage, responseMessage],
        },
      });
      dispatch({ type: "SET_INPUT", input: "" });
    } catch (err) {
      dispatch({
        type: "SET_ERROR",
        error: err instanceof Error ? err.message : "Unknown error",
      });
    } finally {
      dispatch({ type: "SET_LOADING", isLoading: false });
    }
  }

  const acceptToolCall = useCallback(
    async (
      conversation_id: string,
      call_id: string,
      { withUiFeedback = true }: AcceptToolCallOptions = {}
    ): Promise<boolean> => {
      if (withUiFeedback) {
        dispatch({
          type: "SET_ACCEPTING",
          isAccepting: true,
          acceptingCallId: call_id,
        });
      }
      dispatch({ type: "SET_ERROR", error: null });

      try {
        const res = await fetch(
          `${API_BASE_URL}/complete/${conversation_id}/tool/${call_id}`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
          }
        );

        if (!res.ok) {
          throw new Error(`Request failed with status ${res.status}`);
        }

        await fetchConversation(conversation_id);
        return true;
      } catch (err) {
        dispatch({
          type: "SET_ERROR",
          error: err instanceof Error ? err.message : "Unknown error",
        });
        return false;
      } finally {
        if (withUiFeedback) {
          dispatch({
            type: "SET_ACCEPTING",
            isAccepting: false,
            acceptingCallId: null,
          });
        }
      }
    },
    [fetchConversation]
  );


  const handleAcceptToolCall = useCallback(
    (conversation_id: string, call_id: string) =>
      acceptToolCall(conversation_id, call_id),
    [acceptToolCall]
  );

  useEffect(() => {
    if (!autoAcceptTools || !conversation || isAccepting) {
      return;
    }

    // Find unaccepted tool calls that aren't already being processed
    const toolMessages = conversation.messages.filter(isToolMessage);
    const unacceptedToolCalls = toolMessages
      .filter((msg) => {
        const isAccepted = !!msg.content.output;
        const alreadyPending = pendingToolCallIds.current.has(msg.content.call_id);
        const alreadyAutoAccepted = autoAcceptedToolCallIds.current.has(msg.content.call_id);
        return !isAccepted && !alreadyPending && !alreadyAutoAccepted;
      })
      .map((msg) => msg.content.call_id);

    unacceptedToolCalls.forEach((callId) => {
      pendingToolCallIds.current.add(callId);
      acceptToolCall(conversation.id, callId, {
        withUiFeedback: true,
      })
        .then((wasAccepted) => {
          if (wasAccepted) {
            autoAcceptedToolCallIds.current.add(callId);
          }
        })
        .finally(() => {
          pendingToolCallIds.current.delete(callId);
        });
    });
  }, [conversation, autoAcceptTools, isAccepting, acceptToolCall]);

  async function handleContinueConversation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = input.trim();
    if (!text || !conversation) return;
    const conversationId = conversation.id;

    dispatch({ type: "SET_LOADING", isLoading: true });
    dispatch({ type: "SET_ERROR", error: null });

    try {
      const data = await sendConversationMessage(`${API_BASE_URL}/complete/${conversationId}`, text);
      dispatch({
        type: "ADD_USER_MESSAGE_TO_CONVERSATION",
        conversationId,
        message: createUserMessage(text),
      });
      dispatch({
        type: "ADD_LLM_RESPONSE_TO_CONVERSATION",
        conversationId,
        message: createMessageFromResponse(data.response.content),
      });
      dispatch({ type: "SET_INPUT", input: "" });
    } catch (err) {
      dispatch({
        type: "SET_ERROR",
        error: err instanceof Error ? err.message : "Unknown error",
      });
    } finally {
      dispatch({ type: "SET_LOADING", isLoading: false });
    }
  }

  const onSubmit = conversation ? handleContinueConversation : handleSubmit;

  const handleToggleConversationList = () => {
    const willOpen = !isConversationListOpen;
    setConversationListOpen(willOpen);
    if (willOpen) {
      fetchConversations();
    }
  };

  const handleSelectConversation = useCallback(
    (conversationId: string) => {
      fetchConversation(conversationId);
      setConversationListOpen(false);
    },
    [fetchConversation]
  );

  return (
    <main className="min-h-screen flex justify-center p-4 sm:p-6">
      <div className="w-full max-w-full mx-auto space-y-6 rounded-2xl border border-gray-200 bg-white p-6 shadow-sm">
        <header className="space-y-2 text-center">
          <h1 className="text-2xl font-semibold">Chat with the backend</h1>
          <p className="text-sm text-gray-500">
            Enter any text below and we&apos;ll relay it to the FastAPI server.
          </p>
          <div className="flex items-center justify-center gap-2 pt-2">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={autoAcceptTools}
                onChange={(e) =>
                  dispatch({
                    type: "SET_AUTO_ACCEPT",
                    autoAcceptTools: e.target.checked,
                  })
                }
                className="h-4 w-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
              />
              <span className="text-sm text-gray-700">Auto-accept tools</span>
            </label>
          </div>
        </header>

        <div className="space-y-3">
          <button
            type="button"
            onClick={handleToggleConversationList}
            className="w-full rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            {isConversationListOpen ? "Hide conversations" : "Show conversations"}
          </button>
          {isConversationListOpen && (
            <div className="rounded-lg border border-gray-200 bg-gray-50 p-4">
              <div className="flex items-center justify-between pb-3">
                <p className="text-sm font-medium text-gray-700">Previous conversations</p>
                <button
                  type="button"
                  onClick={fetchConversations}
                  className="text-xs font-medium text-blue-600 hover:text-blue-700 disabled:opacity-60"
                  disabled={isFetchingConversations}
                >
                  Refresh
                </button>
              </div>
              {isFetchingConversations ? (
                <p className="text-sm text-gray-500">Loading conversations…</p>
              ) : conversations.length === 0 ? (
                <p className="text-sm text-gray-500">No conversations yet.</p>
              ) : (
                <ul className="space-y-2">
                  {conversations.map((item) => (
                    <li key={item.id}>
                      <button
                        type="button"
                        onClick={() => handleSelectConversation(item.id)}
                        className="w-full rounded-lg border border-transparent bg-white px-3 py-2 text-left shadow-sm transition hover:border-blue-200"
                      >
                        <p className="text-xs font-mono text-gray-500">{item.id}</p>
                        <p className="text-sm text-gray-700 truncate">
                          {getConversationPreview(item)}
                        </p>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>

        {conversation && (
          <div
            ref={messagesContainerRef}
            className="space-y-4 max-h-96 overflow-y-auto rounded-lg border border-gray-200 bg-gray-50 p-4"
          >
            {conversation.messages.map((message, index) => {
              const key = getMessageKey(message, index);
              if (message.content.message_type === "text") {
                return (
                  <UserMessageComponent
                    key={key}
                    text={message.content.text}
                  />
                );
              } else if (message.content.message_type === "assistant") {
                return (
                  <AssistantMessageComponent
                    key={key}
                    text={message.content.text}
                  />
                );
              } else if (message.content.message_type === "tool") {
                // A tool call is considered accepted if it has output
                const isAccepted = !!message.content.output;
                return (
                  <ToolCallMessageComponent
                    key={key}
                    name={message.content.name}
                    call_id={message.content.call_id}
                    arguments={message.content.arguments}
                    output={message.content.output}
                    conversation_id={conversation.id}
                    onAccept={handleAcceptToolCall}
                    isAccepting={isAccepting && acceptingCallId === message.content.call_id}
                    isAccepted={isAccepted}
                  />
                );
              }
              return null;
            })}
          </div>
        )}

        <form className="space-y-4" onSubmit={onSubmit}>
          <label className="block text-sm font-medium text-gray-700">
            Your message
            <textarea
              className="mt-2 w-full rounded-lg border border-gray-300 p-3 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200"
              rows={4}
              value={input}
              onChange={(event) =>
                dispatch({ type: "SET_INPUT", input: event.target.value })
              }
              placeholder="Type something to send to the FastAPI server…"
              disabled={isLoading}
            />
          </label>
          <button
            type="submit"
            className="w-full rounded-lg bg-blue-600 px-4 py-2 text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
            disabled={isLoading || isAccepting || isWaitingForLlmResponse}
          >
            {(isAccepting || isWaitingForLlmResponse) ? "Waiting..." : isLoading ? "Sending…" : conversation ? "Send message" : "Start conversation"}
          </button>
        </form>

        {error && (
          <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
            {error}
          </p>
        )}
      </div>
    </main>
  );
}
