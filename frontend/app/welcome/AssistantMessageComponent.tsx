type AssistantMessageComponentProps = {
  text: string;
};

export function AssistantMessageComponent({ text }: AssistantMessageComponentProps) {
  return (
    <div className="flex justify-start">
      <div className="max-w-[80%] rounded-lg bg-gray-100 p-3 text-sm text-gray-900">
        <p className="whitespace-pre-line">{text}</p>
      </div>
    </div>
  );
}

