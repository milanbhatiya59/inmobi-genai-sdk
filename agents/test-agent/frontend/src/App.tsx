import { useState, useRef, useEffect, useCallback } from "react";
import { scanDomForAds, fireBeacon } from "inmobi-ad-tracker";
import ChatInput from "./components/ChatInput";
import ChatMessageComponent from "./components/ChatMessage";
import { sendMessage } from "./lib/api";
import { ChatMessage, SidebandAd } from "./lib/types";

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const chatContainerRef = useRef<HTMLDivElement>(null);
  const firedBeacons = useRef<Set<string>>(new Set());
  const pendingAds = useRef<SidebandAd[]>([]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // After each render, scan the DOM for ad content and fire beacons
  useEffect(() => {
    if (pendingAds.current.length === 0 || !chatContainerRef.current) return;

    const adsToCheck = pendingAds.current;
    pendingAds.current = [];

    const confirmed = scanDomForAds(chatContainerRef.current, adsToCheck);
    for (const ad of confirmed) {
      if (!firedBeacons.current.has(ad.beacon_url)) {
        firedBeacons.current.add(ad.beacon_url);
        fireBeacon(ad.beacon_url);
      }
    }
  }, [messages]);

  const handleSend = useCallback(async (text: string) => {
    const userMsg: ChatMessage = { role: "user", text };
    setMessages((prev) => [...prev, userMsg]);
    setLoading(true);

    try {
      const res = await sendMessage(text);
      const assistantMsg: ChatMessage = {
        role: "assistant",
        text: res.reply,
        ads: res.ads,
      };

      // Stage ads for post-render DOM scanning
      pendingAds.current = res.ads;

      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      const errorMsg: ChatMessage = {
        role: "assistant",
        text: "Sorry, something went wrong. Please try again.",
      };
      setMessages((prev) => [...prev, errorMsg]);
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, []);

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        height: "100vh",
        maxWidth: "720px",
        margin: "0 auto",
        fontFamily:
          '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
      }}
    >
      <header
        style={{
          padding: "16px",
          borderBottom: "1px solid #e5e7eb",
          background: "#fff",
          textAlign: "center",
        }}
      >
        <h1 style={{ margin: 0, fontSize: "18px", fontWeight: 700 }}>
          Travel Assistant
        </h1>
        <p style={{ margin: "4px 0 0", fontSize: "12px", color: "#6b7280" }}>
          Powered by InMobi Agent Ads SDK
        </p>
      </header>

      <div
        ref={chatContainerRef}
        style={{
          flex: 1,
          overflowY: "auto",
          padding: "16px",
          background: "#fafafa",
        }}
      >
        {messages.length === 0 && (
          <p
            style={{
              textAlign: "center",
              color: "#9ca3af",
              marginTop: "40px",
              fontSize: "14px",
            }}
          >
            Ask me about travel, hotels, flights, or anything you'd like help
            with!
          </p>
        )}
        {messages.map((msg, i) => (
          <ChatMessageComponent key={i} message={msg} />
        ))}
        {loading && (
          <div
            style={{
              display: "flex",
              justifyContent: "flex-start",
              margin: "8px 0",
            }}
          >
            <div
              style={{
                padding: "10px 16px",
                borderRadius: "16px",
                background: "#f3f4f6",
                color: "#6b7280",
                fontSize: "14px",
              }}
            >
              Thinking...
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <ChatInput onSend={handleSend} disabled={loading} />
    </div>
  );
}
