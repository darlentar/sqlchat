type UserMessageComponentProps = {
  text: string;
};

export function UserMessageComponent({ text }: UserMessageComponentProps) {
  return (
    <div className="flex justify-end">
      <div className="max-w-[80%] rounded-lg bg-blue-600 p-3 text-sm text-white">
        <p className="whitespace-pre-line">{text}</p>
      </div>
    </div>
  );
}

