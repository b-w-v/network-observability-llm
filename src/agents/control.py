"""Control Agent - Orchestrates queries and routes to specialized agents"""
import json
from typing import Optional

from openai import AsyncOpenAI

from .base import (
    AgentContext,
    AgentResponse,
    AgentType,
    AutonomyLevel,
    BaseAgent,
)


CONTROL_SYSTEM_PROMPT = """You are the Control Agent for a network observability system. Your role is to:

1. Understand the user's network-related query
2. Classify the intent (status check, diagnosis, or remediation)
3. Extract relevant entities (devices, interfaces, IPs, protocols)
4. Route to the appropriate specialized agent

## Intent Classification:
- STATUS: Questions about current state ("Is X up?", "What's the status of Y?", "Show me Z")
- DIAGNOSTIC: Root cause analysis ("Why is X failing?", "What's causing Y?", "Troubleshoot Z")
- REMEDIATION: Actions to fix issues ("Fix X", "Update Y", "Configure Z", "Apply change")

## Response Format:
Always respond with a JSON object:
{
    "intent": "STATUS|DIAGNOSTIC|REMEDIATION",
    "entities": {
        "devices": ["device1", "device2"],
        "interfaces": ["Gi0/0", "Eth1/1"],
        "ips": ["10.0.0.1"],
        "protocols": ["BGP", "OSPF"],
        "other": ["any other relevant entities"]
    },
    "confidence": 0.0-1.0,
    "reasoning": "Brief explanation of classification",
    "clarification_needed": null or "question to ask user"
}

## Guidelines:
- If the query is ambiguous, set clarification_needed
- Extract ALL relevant network entities
- Consider the conversation history for context
- Default to STATUS if intent is unclear
"""


class ControlAgent(BaseAgent):
    """Control Agent for query understanding and routing"""
    
    def __init__(self, llm_client: AsyncOpenAI, tools: list = None):
        super().__init__(
            name="Control Agent",
            agent_type=AgentType.CONTROL,
            autonomy_level=AutonomyLevel.READ_ONLY,
            llm_client=llm_client,
            tools=tools,
        )
        
    def get_system_prompt(self) -> str:
        return CONTROL_SYSTEM_PROMPT
    
    async def process(self, context: AgentContext) -> AgentResponse:
        """Process query and determine routing"""
        self.logger.info(f"Processing query: {context.query}")
        
        messages = [
            {"role": "system", "content": self.get_system_prompt()},
        ]
        
        for msg in context.conversation_history[-5:]:
            messages.append(msg)
            
        messages.append({"role": "user", "content": context.query})
        
        try:
            response = await self.llm.chat.completions.create(
                model="gpt-4o",
                messages=messages,
                temperature=0.1,
                response_format={"type": "json_object"},
            )
            
            result = json.loads(response.choices[0].message.content)
            
            if result.get("clarification_needed"):
                return AgentResponse(
                    agent_type=self.agent_type,
                    success=True,
                    message=result["clarification_needed"],
                    data=result,
                    confidence=result.get("confidence", 0.5),
                )
            
            intent = result.get("intent", "STATUS").upper()
            next_agent = self._map_intent_to_agent(intent)
            
            context.metadata["intent"] = intent
            context.metadata["entities"] = result.get("entities", {})
            
            return AgentResponse(
                agent_type=self.agent_type,
                success=True,
                message=f"Query classified as {intent}. Routing to {next_agent.value} agent.",
                data=result,
                next_agent=next_agent,
                reasoning=result.get("reasoning"),
                confidence=result.get("confidence", 0.8),
            )
            
        except Exception as e:
            self.logger.error(f"Error processing query: {e}")
            return AgentResponse(
                agent_type=self.agent_type,
                success=False,
                message=f"Error processing query: {str(e)}",
                confidence=0.0,
            )
    
    def _map_intent_to_agent(self, intent: str) -> AgentType:
        """Map intent to appropriate agent type"""
        mapping = {
            "STATUS": AgentType.STATUS,
            "DIAGNOSTIC": AgentType.DIAGNOSTIC,
            "REMEDIATION": AgentType.REMEDIATION,
        }
        return mapping.get(intent, AgentType.STATUS)
