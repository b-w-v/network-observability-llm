"""Base Agent Class for Network Observability"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
import logging

from pydantic import BaseModel


class AgentType(str, Enum):
    CONTROL = "control"
    STATUS = "status"
    DIAGNOSTIC = "diagnostic"
    REMEDIATION = "remediation"


class AutonomyLevel(int, Enum):
    READ_ONLY = 1
    DIAGNOSTIC = 2
    REMEDIATION = 3


@dataclass
class AgentContext:
    """Context passed between agents"""
    query: str
    device_context: dict = field(default_factory=dict)
    topology_context: dict = field(default_factory=dict)
    retrieved_docs: list = field(default_factory=list)
    tool_results: list = field(default_factory=list)
    conversation_history: list = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


class AgentResponse(BaseModel):
    """Structured response from an agent"""
    agent_type: AgentType
    success: bool
    message: str
    data: Optional[dict] = None
    next_agent: Optional[AgentType] = None
    tools_used: list[str] = []
    reasoning: Optional[str] = None
    confidence: float = 0.0
    timestamp: datetime = datetime.now()


class BaseAgent(ABC):
    """Abstract base class for all agents"""
    
    def __init__(
        self,
        name: str,
        agent_type: AgentType,
        autonomy_level: AutonomyLevel,
        llm_client: Any,
        tools: list[Any] = None,
    ):
        self.name = name
        self.agent_type = agent_type
        self.autonomy_level = autonomy_level
        self.llm = llm_client
        self.tools = tools or []
        self.logger = logging.getLogger(f"agent.{name}")
        
    @abstractmethod
    async def process(self, context: AgentContext) -> AgentResponse:
        """Process a query and return a response"""
        pass
    
    @abstractmethod
    def get_system_prompt(self) -> str:
        """Return the system prompt for this agent"""
        pass
    
    def can_execute_action(self, action_level: AutonomyLevel) -> bool:
        """Check if agent has permission to execute an action"""
        return self.autonomy_level.value >= action_level.value
    
    async def invoke_tool(self, tool_name: str, **kwargs) -> dict:
        """Invoke a registered tool"""
        for tool in self.tools:
            if tool.name == tool_name:
                self.logger.info(f"Invoking tool: {tool_name}")
                result = await tool.execute(**kwargs)
                return {"tool": tool_name, "result": result}
        raise ValueError(f"Tool not found: {tool_name}")
    
    def format_tool_descriptions(self) -> str:
        """Format tool descriptions for LLM context"""
        if not self.tools:
            return "No tools available."
        
        descriptions = []
        for tool in self.tools:
            descriptions.append(
                f"- **{tool.name}**: {tool.description}\n"
                f"  Parameters: {tool.parameters}"
            )
        return "\n".join(descriptions)
