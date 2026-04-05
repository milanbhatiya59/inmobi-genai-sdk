import { stripAdMarkers } from "inmobi-ad-tracker";
import { ChatMessage as ChatMsg } from "../lib/types";

interface Props {
  message: ChatMsg;
}

export default function ChatMessage({ message }: Props) {
  const isUser = message.role === "user";

  const text =
    isUser ? message.text : stripAdMarkers(message.text);

  return (
    <div
      style={{
        display: "flex",
        justifyContent: isUser ? "flex-end" : "flex-start",
        margin: "8px 0",
      }}
    >
      <div
        style={{
          maxWidth: isUser ? "75%" : "80%",
          padding: "10px 16px",
          borderRadius: isUser
            ? "16px 16px 4px 16px"
            : "16px 16px 16px 4px",
          background: isUser ? "#3b82f6" : "#f3f4f6",
          color: isUser ? "#fff" : "#1a1a1a",
          fontSize: "14px",
          lineHeight: 1.6,
          whiteSpace: "pre-wrap",
        }}
      >
        {text}
      </div>
    </div>
  );
}
