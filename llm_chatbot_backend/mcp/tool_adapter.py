"""Adapter to convert MCP tools to LangChain StructuredTool format."""
import logging
from typing import List, Dict, Any, Callable
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, create_model, Field
from llm_chatbot_backend.core.models.mcp_models import MCPToolInfo
from llm_chatbot_backend.mcp.connection_manager import MCPConnectionManager

logger = logging.getLogger(__name__)


class MCPToolAdapter:
    """Converts MCP tools to LangChain StructuredTool instances."""

    def __init__(self, mcp_manager: MCPConnectionManager):
        """
        Initialize tool adapter.

        Args:
            mcp_manager: MCP connection manager instance
        """
        self.mcp_manager = mcp_manager

    def _create_tool_input_schema(self, tool_info: MCPToolInfo) -> type[BaseModel]:
        """
        Create a Pydantic model for the tool's input schema.

        Args:
            tool_info: MCP tool information

        Returns:
            Pydantic model class for tool input validation
        """
        # Get input schema from tool parameters
        parameters = tool_info.parameters or {}
        properties = parameters.get("properties", {})
        required = parameters.get("required", [])

        # Build field definitions for Pydantic model
        field_definitions = {}
        for param_name, param_schema in properties.items():
            param_type = param_schema.get("type", "string")
            param_desc = param_schema.get("description", "")
            is_required = param_name in required

            # Map JSON schema types to Python types
            python_type = {
                "string": str,
                "number": float,
                "integer": int,
                "boolean": bool,
                "array": list,
                "object": dict,
            }.get(param_type, str)

            # Create field with description and default
            if is_required:
                field_definitions[param_name] = (
                    python_type,
                    Field(..., description=param_desc)
                )
            else:
                default_value = param_schema.get("default", None)
                field_definitions[param_name] = (
                    python_type,
                    Field(default=default_value, description=param_desc)
                )

        # Create dynamic Pydantic model
        # If no parameters, create empty model
        if not field_definitions:
            field_definitions["__root__"] = (dict, Field(default={}))

        schema_name = f"{tool_info.name.replace('::', '_')}_Schema"
        return create_model(schema_name, **field_definitions)

    def _create_tool_function(self, tool_info: MCPToolInfo) -> Callable:
        """
        Create an async function that executes the MCP tool.

        Args:
            tool_info: MCP tool information

        Returns:
            Async function that calls the MCP tool
        """
        async def tool_function(**kwargs: Any) -> Any:
            """Execute MCP tool with provided arguments."""
            try:
                logger.debug(f"Calling MCP tool: {tool_info.name} with args: {kwargs}")

                # Call tool through MCP manager
                result = await self.mcp_manager.call_tool(
                    tool_name=tool_info.name,
                    arguments=kwargs
                )

                logger.debug(f"MCP tool {tool_info.name} returned: {result}")
                return result

            except Exception as e:
                logger.error(f"Error calling MCP tool {tool_info.name}: {e}")
                return f"Error executing tool: {str(e)}"

        # Set function name for better debugging
        tool_function.__name__ = tool_info.name.replace("::", "_")
        return tool_function

    def convert_tool(self, tool_info: MCPToolInfo) -> StructuredTool:
        """
        Convert a single MCP tool to LangChain StructuredTool.

        Args:
            tool_info: MCP tool information

        Returns:
            LangChain StructuredTool instance
        """
        # Create input schema
        input_schema = self._create_tool_input_schema(tool_info)

        # Create tool function
        tool_func = self._create_tool_function(tool_info)

        # Create tool name that's compatible with all providers
        # Replace :: with __ to comply with Anthropic's naming requirements
        # Pattern: ^[a-zA-Z0-9_-]{1,128}$
        tool_name = tool_info.name.replace("::", "__")

        # Create StructuredTool
        structured_tool = StructuredTool(
            name=tool_name,
            description=tool_info.description or "No description available",
            func=tool_func,
            coroutine=tool_func,  # Same function for async
            args_schema=input_schema,
        )

        logger.info(f"Converted MCP tool to LangChain tool: {tool_info.name} -> {tool_name}")
        return structured_tool

    def convert_all_tools(self, tool_infos: List[MCPToolInfo]) -> List[StructuredTool]:
        """
        Convert all MCP tools to LangChain StructuredTools.

        Args:
            tool_infos: List of MCP tool information

        Returns:
            List of LangChain StructuredTool instances
        """
        langchain_tools = []

        for tool_info in tool_infos:
            try:
                structured_tool = self.convert_tool(tool_info)
                langchain_tools.append(structured_tool)
            except Exception as e:
                logger.error(f"Failed to convert tool {tool_info.name}: {e}")
                continue

        logger.info(f"Converted {len(langchain_tools)} MCP tools to LangChain format")
        return langchain_tools

    def get_all_langchain_tools(self) -> List[StructuredTool]:
        """
        Get all available MCP tools as LangChain StructuredTools.

        Returns:
            List of all available tools in LangChain format
        """
        # Get all MCP tools from connection manager
        mcp_tools = self.mcp_manager.get_all_tools()

        # Convert to LangChain format
        return self.convert_all_tools(mcp_tools)
