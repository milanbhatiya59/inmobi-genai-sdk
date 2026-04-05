import type { SidebandAd } from "inmobi-ad-tracker";

export type { SidebandAd };

export interface ChatResponse {
  reply: string;
  ads: SidebandAd[];
}

export interface ChatMessage {
  role: "user" | "assistant";
  text: string;
  ads?: SidebandAd[];
}
