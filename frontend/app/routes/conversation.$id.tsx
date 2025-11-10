import { useLoaderData } from "react-router";
import type { Route } from "./+types/conversation.$id";
import { API_BASE_URL } from "../lib/config";
import type { Conversation, LLMMessage } from "../lib/conversation";
import { UserMessageComponent } from "../welcome/UserMessageComponent";
import { AssistantMessageComponent } from "../welcome/AssistantMessageComponent";
import { ToolCallMessageComponent } from "../welcome/ToolCallMessageComponent";

export async function loader({ params }: Route.LoaderArgs) {
  const { id } = params;

  if (!id) {
    throw Response.json({ message: "Conversation id is required" }, { status: 400 });
  }

  const res = await fetch(`${API_BASE_URL}/complete/${id}`);

  if (!res.ok) {
    throw Response.json(
      {
        message:
          res.status === 404
            ? "Conversation not found"
            : "Failed to load conversation",
      },
      { status: res.status }
    );
  }

  const conversation: Conversation = await res.json();
  return { conversation };
}

export function meta({ params, data }: Route.MetaArgs) {
  const conversationId = data?.conversation?.id ?? params.id;
  return [
    { title: `Conversation ${conversationId}` },
    {
      name: "description",
      content: "Read-only view of a captured assistant conversation",
    },
  ];
}

function getMessageKey(message: LLMMessage, conversationId: string, index: number) {
  if (message.id) {
    return message.id;
  }

  if (message.content.message_type === "tool") {
    return `tool-${message.content.call_id}`;
  }

  const textValue =
    message.content.message_type === "assistant" || message.content.message_type === "text"
      ? message.content.text
      : index.toString();

  return `${conversationId}-${message.content.message_type}-${textValue}-${index}`;
}

export default function ConversationView() {
  const { conversation } = useLoaderData<typeof loader>();

  return (
    <main className="min-h-screen flex items-center justify-center p-6">
      <div className="w-full max-w-2xl space-y-6 rounded-2xl border border-gray-200 bg-white p-6 shadow-sm">
        <header className="space-y-2">
          <h1 className="text-2xl font-semibold">Conversation</h1>
          <p className="text-sm text-gray-500 font-mono">{conversation.id}</p>
        </header>

        <div className="space-y-4 max-h-[600px] overflow-y-auto rounded-lg border border-gray-200 bg-gray-50 p-4">
          {conversation.messages.length === 0 ? (
            <p className="text-center text-gray-500">
              No messages in this conversation
            </p>
          ) : (
            conversation.messages.map((message, index) => {
              const key = getMessageKey(message, conversation.id, index);

              if (message.content.message_type === "text") {
                return (
                  <UserMessageComponent
                    key={key}
                    text={message.content.text}
                  />
                );
              }

              if (message.content.message_type === "assistant") {
                return (
                  <AssistantMessageComponent
                    key={key}
                    text={message.content.text}
                  />
                );
              }

              if (message.content.message_type === "tool") {
                return (
                  <ToolCallMessageComponent
                    key={key}
                    name={message.content.name}
                    call_id={message.content.call_id}
                    arguments={message.content.arguments}
                    output={message.content.output}
                  />
                );
              }

              return null;
            })
          )}
        </div>
      </div>
    </main>
  );
}
