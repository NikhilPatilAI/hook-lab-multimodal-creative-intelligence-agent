"""The agent layer (M8): the tool registry shared by the MCP server and the LangGraph agent,
grounding, LLM routing with budgets and a cache, and the graphs behind Ask Hook Lab.

Core rule: tools and trained models produce every number. The LLM only explains and plans, and
everything it writes is validated against the report's evidence ids before anyone sees it.
"""
