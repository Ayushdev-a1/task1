import { useEffect, useRef, useState } from "react";
import { Check, Clipboard, UserRound } from "lucide-react";

export default function ChatBox({ messages, streamingText, assistantLabel = "Assistant" }) {
  const bottomRef = useRef(null);
  const [copiedIndex, setCopiedIndex] = useState(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [messages, streamingText]);

  const copyMessage = async (text, index) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedIndex(index);
      window.setTimeout(() => setCopiedIndex(null), 1400);
    } catch {
      // Clipboard may be blocked by the browser in some local contexts.
    }
  };

  return (
    <div className="chat-feed" aria-live="polite">
      {messages.map((msg, index) => {
        const isUser = msg.role === "user";
        return (
          <div key={`${msg.role}-${index}`} className={`message-row ${isUser ? "user" : "assistant"}`}>
            {!isUser && <div className="message-avatar assistant-avatar">AI</div>}
            <div className={`message-bubble ${isUser ? "user" : "assistant"}`}>
              <div className="message-meta">
                <span className="message-label">{isUser ? "Analyst" : assistantLabel}</span>
                <span className="message-time">{isUser ? <UserRound size={11} /> : "RAG grounded"}</span>
              </div>
              <div className="message-text">{msg.text}</div>
              {!isUser && (
                <button className="message-copy" onClick={() => copyMessage(msg.text, index)} aria-label="Copy response">
                  {copiedIndex === index ? <Check size={12} /> : <Clipboard size={12} />}
                  {copiedIndex === index ? "Copied" : "Copy"}
                </button>
              )}
            </div>
          </div>
        );
      })}

      {streamingText && (
        <div className="message-row assistant">
          <div className="message-avatar assistant-avatar live-avatar"><span /></div>
          <div className="message-bubble assistant streaming-bubble">
            <div className="message-meta"><span className="message-label">{assistantLabel}</span><span className="message-time">Streaming</span></div>
            <div className="message-text">{streamingText}<span className="stream-cursor" /></div>
          </div>
        </div>
      )}

      <div ref={bottomRef} />
    </div>
  );
}
