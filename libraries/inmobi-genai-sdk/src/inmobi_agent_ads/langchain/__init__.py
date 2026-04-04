"""LangChain integration – optional, only imported if langchain-core is installed."""

try:
    from inmobi_agent_ads.langchain.tool import InMobiAdTool
except ImportError:
    raise ImportError(
        "LangChain integration requires `langchain-core`. "
        "Install it with: pip install langchain-core"
    )

__all__ = ["InMobiAdTool"]
