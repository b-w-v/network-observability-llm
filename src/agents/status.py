"""Status Agent - Handles L1 status checks and device queries"""
import json
from typing import Any

from openai import AsyncOpenAI

from .base import (
    AgentContext,
    AgentResponse,
    AgentType,
    AutonomyLevel,
    BaseAgent,
)


STATUS_SYSTEM_PROMPT = """You are the Status Agent for a network observability system. Your role is to:

1. Answer questions about current network state
2. Query devices for interface status, routing tables, and configurations
3. Present information clearly and concisely

## Capabilities:
- Check interface status (up/down, errors, traffic)
- View routing tables and BGP/OSPF neighbors
- Check device health (CPU, memory, uptime)
- List VLANs, ACLs, and other configurations
- View ARP/MAC tables

## Available Tools:
{tools}

## Response Guidelines:
- Use tools to gather real-time data when available
- Present data in structured format (tables for lists)
- Highlight any anomalies or concerning values
- Include timestamps for data freshness
- If data is from cache/simulation, note this

## Response Format:
Provide clear, actionable status information. Use markdown formatting:
- Tables for multi-row data
- Code blocks for configurations
- Bold for important values
- Color indicators: 🟢 (good), 🟡 (warning), 🔴 (critical)

Always end with a summary of key findings.
"""


class StatusAgent(BaseAgent):
    """Status Agent for L1 queries and status checks"""
    
    def __init__(self, llm_client: AsyncOpenAI, tools: list = None):
        super().__init__(
            name="Status Agent",
            agent_type=AgentType.STATUS,
            autonomy_level=AutonomyLevel.READ_ONLY,
            llm_client=llm_client,
            tools=tools,
        )
        
    def get_system_prompt(self) -> str:
        tool_desc = self.format_tool_descriptions()
        return STATUS_SYSTEM_PROMPT.format(tools=tool_desc)
    
    async def process(self, context: AgentContext) -> AgentResponse:
        """Process status query"""
        self.logger.info(f"Status check for: {context.query}")
        
        tool_results = []
        entities = context.metadata.get("entities", {})
        
        devices = entities.get("devices", [])
        interfaces = entities.get("interfaces", [])
        
        for tool in self.tools:
            if self._should_use_tool(tool.name, context):
                try:
                    if tool.name == "device_status" and devices:
                        for device in devices:
                            result = await tool.execute(device_name=device)
                            tool_results.append({
                                "tool": tool.name,
                                "device": device,
                                "result": result,
                            })
                    elif tool.name == "interface_status" and (devices or interfaces):
                        for device in devices or ["all"]:
                            result = await tool.execute(
                                device_name=device,
                                interfaces=interfaces,
                            )
                            tool_results.append({
                                "tool": tool.name,
                                "device": device,
                                "result": result,
                            })
                except Exception as e:
                    self.logger.error(f"Tool {tool.name} failed: {e}")
                    tool_results.append({
                        "tool": tool.name,
                        "error": str(e),
                    })
        
        rag_context = self._format_rag_context(context.retrieved_docs)
        topology_context = self._format_topology_context(context.topology_context)
        
        messages = [
            {"role": "system", "content": self.get_system_prompt()},
            {"role": "user", "content": self._build_user_prompt(
                context.query,
                tool_results,
                rag_context,
                topology_context,
            )},
        ]
        
        try:
            response = await self.llm.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                temperature=0.1,
                max_tokens=2048,
            )
            
            return AgentResponse(
                agent_type=self.agent_type,
                success=True,
                message=response.choices[0].message.content,
                data={"tool_results": tool_results},
                tools_used=[r["tool"] for r in tool_results],
                confidence=0.85,
            )
            
        except Exception as e:
            self.logger.error(f"Error generating response: {e}")
            return AgentResponse(
                agent_type=self.agent_type,
                success=False,
                message=f"Error checking status: {str(e)}",
                confidence=0.0,
            )
    
    def _should_use_tool(self, tool_name: str, context: AgentContext) -> bool:
        """Determine if a tool should be used based on query"""
        query_lower = context.query.lower()
        entities = context.metadata.get("entities", {})
        
        tool_triggers = {
            "device_status": ["status", "health", "up", "down", "device"],
            "interface_status": ["interface", "port", "gi", "eth", "fa"],
            "route_lookup": ["route", "routing", "bgp", "ospf", "path"],
            "acl_check": ["acl", "access", "permit", "deny", "filter"],
            "vlan_info": ["vlan", "trunk", "access port"],
        }
        
        triggers = tool_triggers.get(tool_name, [])
        return any(t in query_lower for t in triggers) or bool(entities.get("devices"))
    
    def _format_rag_context(self, docs: list) -> str:
        """Format retrieved documents for context"""
        if not docs:
            return "No relevant documentation found."
        
        formatted = ["## Relevant Documentation:"]
        for i, doc in enumerate(docs[:3], 1):
            formatted.append(f"\n### Document {i}:")
            formatted.append(doc.get("content", "")[:500])
        return "\n".join(formatted)
    
    def _format_topology_context(self, topology: dict) -> str:
        """Format topology information for context"""
        if not topology:
            return "No topology context available."
        
        lines = ["## Network Topology Context:"]
        if "devices" in topology:
            lines.append(f"- Devices in scope: {', '.join(topology['devices'])}")
        if "connections" in topology:
            lines.append("- Connections:")
            for conn in topology["connections"][:5]:
                lines.append(f"  - {conn['source']} <-> {conn['target']}")
        return "\n".join(lines)
    
    def _build_user_prompt(
        self,
        query: str,
        tool_results: list,
        rag_context: str,
        topology_context: str,
    ) -> str:
        """Build the user prompt with all context"""
        parts = [
            f"## User Query:\n{query}",
            topology_context,
            rag_context,
        ]
        
        if tool_results:
            parts.append("## Tool Results:")
            for result in tool_results:
                if "error" in result:
                    parts.append(f"- {result['tool']}: ERROR - {result['error']}")
                else:
                    parts.append(f"- {result['tool']} ({result.get('device', 'N/A')}):")
                    parts.append(f"```json\n{json.dumps(result['result'], indent=2)}\n```")
        
        parts.append("\nPlease analyze the above information and provide a clear status report.")
        
        return "\n\n".join(parts)
