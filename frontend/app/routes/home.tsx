import type { Route } from "./+types/home";
import { Welcome } from "../welcome/welcome";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "Kaelio Conversation Console" },
    {
      name: "description",
      content: "Start a chat with the FastAPI backend and review tool calls.",
    },
  ];
}

export default function Home() {
  return <Welcome />;
}
