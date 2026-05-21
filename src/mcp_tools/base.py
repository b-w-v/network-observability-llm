"""Base classes for MCP Network Tools"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Optional
import logging


class ToolCategory(str, Enum):
    STATUS = "status"
    DIAGNOSTIC = "diagnostic"
    REMEDIATION = "remediation"
    TELEMETRY = "telemetry"


@dataclass
class ToolParameter:
    """Definition of a tool parameter"""
    name: str
    type: str
    description: str
    required: bool = True
    default: Any = None
    enum: Optional[list] = None


@dataclass
class ToolResult:
    """Result from a tool execution"""
    success: bool
    data: Any
    error: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    execution_time_ms: float = 0


class NetworkTool(ABC):
    """Abstract base class for network tools"""
    
    def __init__(
        self,
        name: str,
        description: str,
        category: ToolCategory,
        parameters: list[ToolParameter],
    ):
        self.name = name
        self.description = description
        self.category = category
        self.parameters = parameters
        self.logger = logging.getLogger(f"tool.{name}")
        
    @abstractmethod
    async def execute(self, **kwargs) -> Any:
        """Execute the tool with given parameters"""
        pass
    
    def validate_params(self, **kwargs) -> tuple[bool, Optional[str]]:
        """Validate input parameters"""
        for param in self.parameters:
            if param.required and param.name not in kwargs:
                return False, f"Missing required parameter: {param.name}"
            
            if param.name in kwargs and param.enum:
                if kwargs[param.name] not in param.enum:
                    return False, f"Invalid value for {param.name}. Must be one of: {param.enum}"
        
        return True, None
    
    def to_dict(self) -> dict:
        """Convert tool definition to dictionary (for MCP protocol)"""
        return {
            "name": self.name,
            "description": self.description,
            "category": self.category.value,
            "parameters": {
                "type": "object",
                "properties": {
                    p.name: {
                        "type": p.type,
                        "description": p.description,
                        **({"enum": p.enum} if p.enum else {}),
                        **({"default": p.default} if p.default is not None else {}),
                    }
                    for p in self.parameters
                },
                "required": [p.name for p in self.parameters if p.required],
            },
        }


class ToolRegistry:
    """Registry for managing network tools"""
    
    def __init__(self):
        self.tools: dict[str, NetworkTool] = {}
        self.logger = logging.getLogger("tool_registry")
        
    def register(self, tool: NetworkTool) -> None:
        """Register a tool"""
        self.tools[tool.name] = tool
        self.logger.info(f"Registered tool: {tool.name}")
        
    def get(self, name: str) -> Optional[NetworkTool]:
        """Get a tool by name"""
        return self.tools.get(name)
    
    def list_tools(self, category: Optional[ToolCategory] = None) -> list[dict]:
        """List all registered tools"""
        tools = self.tools.values()
        
        if category:
            tools = [t for t in tools if t.category == category]
        
        return [t.to_dict() for t in tools]
    
    async def execute(self, tool_name: str, **kwargs) -> ToolResult:
        """Execute a tool by name"""
        tool = self.get(tool_name)
        
        if not tool:
            return ToolResult(
                success=False,
                data=None,
                error=f"Tool not found: {tool_name}",
            )
        
        valid, error = tool.validate_params(**kwargs)
        if not valid:
            return ToolResult(
                success=False,
                data=None,
                error=error,
            )
        
        import time
        start = time.time()
        
        try:
            result = await tool.execute(**kwargs)
            execution_time = (time.time() - start) * 1000
            
            return ToolResult(
                success=True,
                data=result,
                execution_time_ms=execution_time,
            )
            
        except Exception as e:
            execution_time = (time.time() - start) * 1000
            self.logger.error(f"Tool {tool_name} failed: {e}")
            
            return ToolResult(
                success=False,
                data=None,
                error=str(e),
                execution_time_ms=execution_time,
            )
    
    def get_tools_for_agent(self, agent_type: str) -> list[NetworkTool]:
        """Get tools appropriate for a specific agent type"""
        category_map = {
            "status": [ToolCategory.STATUS, ToolCategory.TELEMETRY],
            "diagnostic": [ToolCategory.STATUS, ToolCategory.DIAGNOSTIC, ToolCategory.TELEMETRY],
            "remediation": [ToolCategory.STATUS, ToolCategory.DIAGNOSTIC, ToolCategory.REMEDIATION],
        }
        
        allowed_categories = category_map.get(agent_type, [ToolCategory.STATUS])
        
        return [
            tool for tool in self.tools.values()
            if tool.category in allowed_categories
        ]
