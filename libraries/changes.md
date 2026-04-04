1. why response is like this i am creating contextual ads so the respocen should be mix of the things llm knows and mix teh ads in the responce some how the difference is hard to find to yoou have to blend the ad in it best way

(test-agent) milankumar.bhatiya@IN2637-X0 test-agent % uv run agent.py
[01:53:45] inmobi_agent_ads.client INFO: InMobiAdClient initialised (agent=test-travel-agent, model=llama3.2:3b, ssp=http://localhost:8000/openrtb/bid)
/Users/milankumar.bhatiya/Documents/encore-26/test-agent/agent.py:59: LangGraphDeprecatedSinceV10: create_react_agent has been moved to `langchain.agents`. Please update your import to `from langchain.agents import create_agent`. Deprecated in LangGraph V1.0 to be removed in V2.0.
  agent = create_react_agent(llm, [ad_tool], prompt=SYSTEM_PROMPT)
=== Travel Assistant (type 'quit' to exit) ===

You: I want to plan a trip to Goa for 2 people under 50k budget
[01:53:53] inmobi_agent_ads.smart_extractor INFO: Fast extractor sufficient (confidence=0.80 >= 0.70), skipping Ollama
[01:53:53] inmobi_agent_ads.client INFO: Ad received: 'Taj Goa Resort — 20% off this weekend' (price=4.29, seat=dsp-seat-dv360)

Assistant: [{'type': 'text', 'text': '--\n**Sponsored**\n**Taj Goa Resort — 20% off this weekend**\nBeachside rooms from ₹14,500/night. Free breakfast for anniversary stays.\n[View offer](https://track.mock-ssp.local/clk?id=auction-fe9bba5f593c&redir=https://taj.com/goa-offer)\n---', 'extras': {'signature': 'CugDAb4+9vv1UJDbBTJZRf100mM75kwxMrsOwWZI6c7bTighcDmUScGvbouerq3K+TxiWoiTSdztwXHYV6w0leS+Y3TVjPWHkp+emJ2J5/atS1SeMFCjyIIm//Dpcgj2IY9wlZuswK3JWMwmG95FBJg4LNA0pky5DIpsunX6cstVdEAEis4uHt54e4wFcbzSLuYj1gkPqXOZA2NqUVwfi2jfmHI6F41NjiBMsYaS0QM6RZ1UFkDhH2i6pSK4WC+kI9wplcFm4JXgxxAS5iO9x1TKctvMzOgLn7Zacerjs8ALwyI4fhwCGPaHOn6icaiknqqDzP46oVgsGimGqBDezDsxiU1CAP6gxaiXdAaQLEJOjP2QuUIAjlIG6dA6HGvzTonxgcuhJYGutkGcMgUyjam0uw956LAG8Ptx2Qsjne9oeFuytHBUci4FWmw0Un+FKx7XCTlx8mz+njt9aoeXdzqvPhupCEs+Aogwd7+6Blie27qVI0t+u8xFAsoH26KCr9NbmPsDkcHAAtRm4FJbJw7bTcuHQXcCi5AuncNWW69zuL8glSbxJDd7gGIz0psUCJmI5u0zhr5SV2gqYKXIJObQGPjx9PZ8qw9AKokVB4EDWy11wu5giad5t8Jpl9GHgjW27GkBWwSoe4U='}}]

You: [01:53:58] inmobi_agent_ads.openrtb_parser WARNING: Failed to fire win notice: https://track.mock-ssp.local/win?id=auction-fe9bba5f593c&price=4.29

