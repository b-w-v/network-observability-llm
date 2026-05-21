"""Agent Orchestrator - Coordinates multi-agent workflow"""
import asyncio
import logging
from datetime import datetime
from typing import Any, Optional

from openai import AsyncOpenAI

from .base import AgentContext, AgentResponse, AgentType
from .control import ControlAgent
from .status import StatusAgent
from .diagnostic import DiagnosticAgent
from .remediation import RemediationAgent


class AgentOrchestrator:
    """Orchestrates the multi-agent network observability system"""
    
    def __init__(
        self,
        llm_client: AsyncOpenAI,
        graph_rag: Any,
        vector_rag: Any,
        tools: dict[str, list],
    ):
        self.llm = llm_client
        self.graph_rag = graph_rag
        self.vector_rag = vector_rag
        self.logger = logging.getLogger("orchestrator")
        
        self.agents = {
            AgentType.CONTROL: ControlAgent(llm_client, tools.get("control", [])),
            AgentType.STATUS: StatusAgent(llm_client, tools.get("status", [])),
            AgentType.DIAGNOSTIC: DiagnosticAgent(llm_client, tools.get("diagnostic", [])),
            AgentType.REMEDIATION: RemediationAgent(llm_client, tools.get("remediation", [])),
        }
        
        self.conversation_history = []
        self.session_context = {}
        
    async def process_query(self, query: str, stream: bool = False) -> AgentResponse:
        """Process a user query through the agent pipeline"""
        self.logger.info(f"Processing query: {query}")
        
        context = AgentContext(
            query=query,
            conversation_history=self.conversation_history[-10:],
            metadata={"session": self.session_context},
        )
        
        control_response = await self.agents[AgentType.CONTROL].process(context)
        
        if not control_response.success:
            return control_response
        
        if control_response.next_agent is None:
            return control_response
        
        context.metadata.update(control_response.data or {})
        
        await self._enrich_context(context)
        
        next_agent = control_response.next_agent
        final_response = None
        max_hops = 3
        
        for hop in range(max_hops):
            self.logger.info(f"Routing to {next_agent.value} agent (hop {hop + 1})")
            
            agent = self.agents.get(next_agent)
            if not agent:
                break
                
            response = await agent.process(context)
            
            if response.next_agent and response.next_agent != next_agent:
                context.metadata["previous_response"] = response.message
                next_agent = response.next_agent
            else:
                final_response = response
                break
        
        if final_response is None:
            final_response = response
        
        self._update_history(query, final_response)
        
        return final_response
    
    async def _enrich_context(self, context: AgentContext) -> None:
        """Enrich context with RAG retrieval"""
        entities = context.metadata.get("entities", {})
        devices = entities.get("devices", [])
        
        if self.graph_rag and devices:
            try:
                topology = await self.graph_rag.get_topology_context(devices)
                context.topology_context = topology
            except Exception as e:
                self.logger.warning(f"Graph RAG retrieval failed: {e}")
        
        if self.vector_rag:
            try:
                docs = await self.vector_rag.retrieve(
                    query=context.query,
                    top_k=5,
                    filters={"entities": entities},
                )
                context.retrieved_docs = docs
            except Exception as e:
                self.logger.warning(f"Vector RAG retrieval failed: {e}")
    
    def _update_history(self, query: str, response: AgentResponse) -> None:
        """Update conversation history"""
        self.conversation_history.append({
            "role": "user",
            "content": query,
            "timestamp": datetime.now().isoformat(),
        })
        self.conversation_history.append({
            "role": "assistant",
            "content": response.message,
            "agent": response.agent_type.value,
            "timestamp": datetime.now().isoformat(),
        })
    
    async def handle_approval(self, approval_id: int, approved: bool) -> AgentResponse:
        """Handle approval/rejection of pending changes"""
        remediation_agent = self.agents[AgentType.REMEDIATION]
        
        if approved:
            return await remediation_agent.approve_change(approval_id)
        else:
            return AgentResponse(
                agent_type=AgentType.REMEDIATION,
                success=True,
                message="Change rejected by user. No changes were made.",
                confidence=1.0,
            )
    
    def get_conversation_history(self) -> list:
        """Get the conversation history"""
        return self.conversation_history
    
    def clear_history(self) -> None:
        """Clear conversation history"""
        self.conversation_history = []
        self.session_context = {}
