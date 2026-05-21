"""MCP Server for Network Tools"""
import asyncio
import json
import logging
from typing import Any

from .base import ToolRegistry, ToolCategory
from .device_tools import (
    DeviceStatusTool,
    InterfaceStatusTool,
    RouteAnalysisTool,
    ACLAnalysisTool,
    PathTraceTool,
    LogSearchTool,
    ConfigBackupTool,
    ExecuteCommandsTool,
    VerifyConfigTool,
)


class MCPServer:
    """
    MCP (Model Context Protocol) Server for network tools.
    Provides a standardized interface for LLMs to interact with network devices.
    """
    
    def __init__(
        self,
        device_manager: Any = None,
        simulator: Any = None,
        graph_rag: Any = None,
    ):
        self.logger = logging.getLogger("mcp_server")
        self.registry = ToolRegistry()
        self.device_manager = device_manager
        self.simulator = simulator
        self.graph_rag = graph_rag
        
        self._register_tools()
    
    def _register_tools(self) -> None:
        """Register all available tools"""
        self.registry.register(DeviceStatusTool(
            device_manager=self.device_manager,
            simulator=self.simulator,
        ))
        
        self.registry.register(InterfaceStatusTool(
            device_manager=self.device_manager,
            simulator=self.simulator,
        ))
        
        self.registry.register(RouteAnalysisTool(
            device_manager=self.device_manager,
            simulator=self.simulator,
        ))
        
        self.registry.register(ACLAnalysisTool(
            device_manager=self.device_manager,
            simulator=self.simulator,
        ))
        
        self.registry.register(PathTraceTool(
            device_manager=self.device_manager,
            simulator=self.simulator,
            graph_rag=self.graph_rag,
        ))
        
        self.registry.register(LogSearchTool(
            device_manager=self.device_manager,
            simulator=self.simulator,
        ))
        
        self.registry.register(ConfigBackupTool(
            device_manager=self.device_manager,
        ))
        
        self.registry.register(ExecuteCommandsTool(
            device_manager=self.device_manager,
        ))
        
        self.registry.register(VerifyConfigTool(
            device_manager=self.device_manager,
            simulator=self.simulator,
        ))
        
        self.logger.info(f"Registered {len(self.registry.tools)} tools")
    
    def list_tools(self, category: str = None) -> list[dict]:
        """List available tools"""
        cat = ToolCategory(category) if category else None
        return self.registry.list_tools(cat)
    
    async def call_tool(self, tool_name: str, arguments: dict) -> dict:
        """
        Call a tool by name with arguments.
        This is the main entry point for tool invocation.
        """
        self.logger.info(f"Tool call: {tool_name} with args: {arguments}")
        
        result = await self.registry.execute(tool_name, **arguments)
        
        return {
            "success": result.success,
            "data": result.data,
            "error": result.error,
            "execution_time_ms": result.execution_time_ms,
        }
    
    def get_tool_schema(self, tool_name: str) -> dict:
        """Get the schema for a specific tool"""
        tool = self.registry.get(tool_name)
        if tool:
            return tool.to_dict()
        return {"error": f"Tool not found: {tool_name}"}
    
    def get_tools_for_agent(self, agent_type: str) -> list:
        """Get tool objects appropriate for an agent type"""
        return self.registry.get_tools_for_agent(agent_type)
    
    async def handle_mcp_request(self, request: dict) -> dict:
        """
        Handle an MCP protocol request.
        Supports: list_tools, call_tool, get_tool_schema
        """
        method = request.get("method")
        params = request.get("params", {})
        
        if method == "tools/list":
            return {
                "tools": self.list_tools(params.get("category")),
            }
        
        elif method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            return await self.call_tool(tool_name, arguments)
        
        elif method == "tools/schema":
            tool_name = params.get("name")
            return self.get_tool_schema(tool_name)
        
        else:
            return {"error": f"Unknown method: {method}"}


async def run_stdio_server(
    device_manager: Any = None,
    simulator: Any = None,
    graph_rag: Any = None,
) -> None:
    """
    Run MCP server in stdio mode for direct LLM integration.
    Reads JSON-RPC requests from stdin, writes responses to stdout.
    """
    import sys
    
    server = MCPServer(
        device_manager=device_manager,
        simulator=simulator,
        graph_rag=graph_rag,
    )
    
    logger = logging.getLogger("mcp_stdio")
    
    while True:
        try:
            line = await asyncio.to_thread(sys.stdin.readline)
            if not line:
                break
            
            request = json.loads(line.strip())
            response = await server.handle_mcp_request(request)
            
            print(json.dumps(response), flush=True)
            
        except json.JSONDecodeError as e:
            print(json.dumps({"error": f"Invalid JSON: {e}"}), flush=True)
        except Exception as e:
            logger.error(f"Error handling request: {e}")
            print(json.dumps({"error": str(e)}), flush=True)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_stdio_server())
