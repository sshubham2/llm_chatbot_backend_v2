"""Agent factory for creating LangGraph agents with MCP tools."""
import logging
from typing import List, Optional, Dict, Any
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import StructuredTool
from langchain_core.messages import SystemMessage
from langgraph.prebuilt import create_react_agent
from llm_chatbot_backend.mcp.tool_adapter import MCPToolAdapter
from llm_chatbot_backend.mcp.connection_manager import get_mcp_manager
from config.settings import get_settings

logger = logging.getLogger(__name__)


class AgentFactory:
    """Factory for creating LangGraph ReAct agents with MCP tools."""

    def __init__(self):
        """Initialize agent factory."""
        self.settings = get_settings()
        self.mcp_manager = get_mcp_manager()
        self.tool_adapter = MCPToolAdapter(self.mcp_manager)

    def create_agent(
        self,
        llm: BaseChatModel,
        system_prompt: Optional[str] = None,
        tools: Optional[List[StructuredTool]] = None,
        **kwargs
    ):
        """
        Create a LangGraph ReAct agent with MCP tools.

        Args:
            llm: Language model instance
            system_prompt: System prompt for the agent
            tools: Optional list of tools (if None, uses all MCP tools)
            **kwargs: Additional arguments for create_react_agent

        Returns:
            LangGraph agent instance
        """
        # Get tools from MCP if not provided
        if tools is None:
            tools = self.tool_adapter.get_all_langchain_tools()
            logger.info(f"Loaded {len(tools)} MCP tools for agent")
        else:
            logger.info(f"Using {len(tools)} provided tools for agent")

        # Get default system prompt if not provided
        if system_prompt is None:
            system_prompt = self._get_default_system_prompt()

        # Create system message
        system_message = SystemMessage(content=system_prompt)

        # Build agent kwargs
        # Note: create_react_agent accepts: model, tools, state_modifier (optional), checkpointer (optional)
        agent_kwargs = {
            "model": llm,
            "tools": tools,
        }

        # Add state_modifier if system prompt is provided
        if system_prompt:
            agent_kwargs["state_modifier"] = system_message

        # Merge any additional kwargs
        agent_kwargs.update(kwargs)

        try:
            # Create ReAct agent using LangGraph
            agent = create_react_agent(**agent_kwargs)

            logger.info(
                f"Created ReAct agent with {len(tools)} tools"
            )

            return agent

        except Exception as e:
            logger.error(f"Failed to create agent: {e}")
            raise

    def create_agent_with_selected_tools(
        self,
        llm: BaseChatModel,
        tool_names: List[str],
        system_prompt: Optional[str] = None,
        **kwargs
    ):
        """
        Create an agent with only selected MCP tools.

        Args:
            llm: Language model instance
            tool_names: List of tool names to include (format: "server_id::tool_name")
            system_prompt: System prompt for the agent
            **kwargs: Additional arguments for create_react_agent

        Returns:
            LangGraph agent instance
        """
        # Get all available tools
        all_tools = self.tool_adapter.get_all_langchain_tools()

        # Filter tools by name
        selected_tools = [
            tool for tool in all_tools
            if tool.name in tool_names
        ]

        if not selected_tools:
            logger.warning(f"No tools matched the requested names: {tool_names}")

        logger.info(
            f"Selected {len(selected_tools)} tools out of {len(all_tools)} available"
        )

        return self.create_agent(
            llm=llm,
            system_prompt=system_prompt,
            tools=selected_tools,
            **kwargs
        )

    def get_available_tools(self) -> List[Dict[str, Any]]:
        """
        Get information about all available tools.

        Returns:
            List of tool information dictionaries
        """
        tools = self.tool_adapter.get_all_langchain_tools()

        tool_info = []
        for tool in tools:
            tool_info.append({
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.args_schema.model_json_schema() if tool.args_schema else {}
            })

        return tool_info

    def _get_default_system_prompt(self) -> str:
        """
        Get default system prompt from configuration.

        Returns:
            Default system prompt text
        """
        try:
            # Get default prompt from system prompts config
            system_prompts = self.settings.system_prompts
            default_prompt = system_prompts.get("default", {})

            if isinstance(default_prompt, dict):
                prompt_text = default_prompt.get("prompt", "")
            else:
                prompt_text = str(default_prompt)

            if not prompt_text:
                # Fallback prompt
                prompt_text = (
                    "You are a helpful AI assistant with access to various tools. "
                    "Use the available tools to help answer user questions accurately. "
                    "Think step by step and explain your reasoning."
                )
                logger.warning("Using fallback system prompt")

            return prompt_text

        except Exception as e:
            logger.error(f"Error loading system prompt: {e}")
            return (
                "You are a helpful AI assistant. "
                "Use the available tools to answer questions."
            )


# Singleton instance
_agent_factory: Optional[AgentFactory] = None


def get_agent_factory() -> AgentFactory:
    """Get or create agent factory singleton."""
    global _agent_factory
    if _agent_factory is None:
        _agent_factory = AgentFactory()
    return _agent_factory
