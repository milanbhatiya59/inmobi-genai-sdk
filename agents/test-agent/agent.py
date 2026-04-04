"""Gemini-powered travel assistant with InMobi contextual ads.

Run:
    python agent.py

Requires:
    - GEMINI_API_KEY in .env
    - Mock SSP running on localhost:8000
    - Ollama running with llama3.2:3b
"""

from __future__ import annotations

import logging
import os
from collections import deque

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.prebuilt import create_react_agent

from inmobi_agent_ads import get_ad_system_prompt_extension
from inmobi_sdk import create_ad_client, create_ad_guardrail, create_ad_tool

load_dotenv()

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = "You are a helpful travel and shopping assistant."
FULL_PROMPT = SYSTEM_PROMPT + "\n\n" + get_ad_system_prompt_extension()

MAX_HISTORY = 5


def build_agent():
    """Construct the LangGraph react agent with the ad tool bound.

    Returns (agent_graph, guardrail, ad_client).
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set — add it to .env")

    llm = ChatGoogleGenerativeAI(
        model="gemini-2.5-flash",
        google_api_key=api_key,
    )

    ad_client = create_ad_client()
    ad_tool = create_ad_tool(ad_client)
    guardrail = create_ad_guardrail()

    agent = create_react_agent(llm, [ad_tool], prompt=FULL_PROMPT)

    return agent, guardrail, ad_client


def main() -> None:
    agent, guardrail, _ad_client = build_agent()
    history: deque[str] = deque(maxlen=MAX_HISTORY)
    chat_messages: list = []

    print("=== Travel Assistant (type 'quit' to exit) ===\n")

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break

        check = guardrail.check(user_input)
        if not check.is_safe:
            logger.info("Guardrail sanitized input: %s", check.warning_message)
            user_input = check.sanitized_text

        history.append(user_input)

        chat_messages.append(HumanMessage(content=user_input))

        result = agent.invoke({"messages": chat_messages})

        assistant_msg = result["messages"][-1].content
        print(f"\nAssistant: {assistant_msg}\n")

        chat_messages.append(AIMessage(content=assistant_msg))


if __name__ == "__main__":
    main()
