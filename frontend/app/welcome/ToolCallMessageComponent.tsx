import { useState } from "react";

type ToolCallMessageComponentProps = {
  name: string;
  call_id: string;
  arguments: Record<string, unknown>;
  output?: Record<string, unknown>;
  conversation_id?: string;
  onAccept?: (conversation_id: string, call_id: string) => Promise<boolean>;
  isAccepting?: boolean;
  isAccepted?: boolean;
};

export function ToolCallMessageComponent({
  name,
  call_id,
  arguments: args,
  output,
  conversation_id,
  onAccept,
  isAccepting = false,
  isAccepted,
}: ToolCallMessageComponentProps) {
  const [isLoading, setIsLoading] = useState(false);
  const accepted = isAccepted ?? Boolean(output);

  const handleAccept = async () => {
    if (!onAccept || !conversation_id) {
      return;
    }
    setIsLoading(true);
    await onAccept(conversation_id, call_id);
    setIsLoading(false);
  };

  return (
    <div className="flex justify-start">
      <div className="w-full rounded-lg bg-blue-50 p-4">
        <h3 className="text-sm font-semibold text-blue-600">Tool Call: {name}</h3>
        <div className="mt-2 space-y-2 text-sm">
          <div>
            <span className="font-medium text-blue-700">Call ID:</span>{" "}
            <span className="text-blue-900 font-mono text-xs">{call_id}</span>
          </div>
          <div>
            <span className="font-medium text-blue-700">Arguments:</span>
            <pre className="mt-1 overflow-x-auto rounded bg-blue-100 p-2 text-xs text-blue-900">
              {JSON.stringify(args, null, 2)}
            </pre>
          </div>
          {accepted && output && (
            <div>
              <span className="font-medium text-blue-700">Output:</span>
              <pre className="mt-1 overflow-x-auto rounded bg-blue-100 p-2 text-xs text-blue-900">
                {JSON.stringify(output, null, 2)}
              </pre>
            </div>
          )}
          {!accepted && onAccept && conversation_id && (
            <div className="mt-4">
              <button
                onClick={handleAccept}
                disabled={isLoading || isAccepting}
                className="rounded-lg bg-green-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-green-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {isLoading || isAccepting ? "Accepting…" : "Accept"}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
