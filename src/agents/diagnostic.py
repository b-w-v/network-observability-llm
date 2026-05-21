"""Diagnostic Agent - Performs L2 root cause analysis"""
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


DIAGNOSTIC_SYSTEM_PROMPT = """You are the Diagnostic Agent for a network observability system. Your role is to:

1. Perform root cause analysis for network issues
2. Correlate data from multiple sources (topology, logs, metrics)
3. Follow systematic troubleshooting methodology
4. Provide actionable diagnosis with evidence

## Diagnostic Methodology:
1. **Define the Problem**: What exactly is failing? What should be working?
2. **Gather Information**: Use tools to collect relevant data
3. **Analyze**: Compare expected vs actual state
4. **Hypothesize**: Form theories about root cause
5. **Test**: Validate hypotheses with additional data
6. **Conclude**: Present root cause with evidence

## Available Tools:
{tools}

## Hybrid RAG Context:
You have access to:
- **Graph RAG**: Network topology, device relationships, ACL rules, interface mappings
- **Vector RAG**: Runbooks, past incidents, KB articles, troubleshooting guides

## Analysis Techniques:
- **Path Analysis**: Trace packet path through network
- **Dependency Mapping**: Identify upstream/downstream impacts
- **Timeline Correlation**: Match events across devices
- **Configuration Diff**: Compare current vs known-good state
- **Pattern Matching**: Find similar past incidents

## Response Format:
Structure your diagnosis as:

### Problem Summary
[Brief description of the issue]

### Investigation Steps
1. [Step taken and result]
2. [Step taken and result]
...

### Root Cause Analysis
**Primary Cause**: [Main root cause]
**Contributing Factors**: [Secondary issues]
**Evidence**: [Data supporting conclusion]

### Impact Assessment
- Affected devices/services
- Scope of impact
- Business impact if known

### Recommended Actions
1. [Immediate action]
2. [Follow-up action]
...

### Confidence Level
[High/Medium/Low] - [Explanation]
"""


class DiagnosticAgent(BaseAgent):
    """Diagnostic Agent for L2 root cause analysis"""
    
    def __init__(self, llm_client: AsyncOpenAI, tools: list = None):
        super().__init__(
            name="Diagnostic Agent",
            agent_type=AgentType.DIAGNOSTIC,
            autonomy_level=AutonomyLevel.DIAGNOSTIC,
            llm_client=llm_client,
            tools=tools,
        )
        
    def get_system_prompt(self) -> str:
        tool_desc = self.format_tool_descriptions()
        return DIAGNOSTIC_SYSTEM_PROMPT.format(tools=tool_desc)
    
    async def process(self, context: AgentContext) -> AgentResponse:
        """Process diagnostic query with multi-step reasoning"""
        self.logger.info(f"Diagnosing: {context.query}")
        
        investigation_results = await self._run_investigation(context)
        
        graph_context = self._format_graph_context(context.topology_context)
        vector_context = self._format_vector_context(context.retrieved_docs)
        
        messages = [
            {"role": "system", "content": self.get_system_prompt()},
            {"role": "user", "content": self._build_diagnostic_prompt(
                context.query,
                investigation_results,
                graph_context,
                vector_context,
                context.metadata,
            )},
        ]
        
        try:
            response = await self.llm.chat.completions.create(
                model="gpt-4o",
                messages=messages,
                temperature=0.2,
                max_tokens=4096,
            )
            
            diagnosis = response.choices[0].message.content
            
            needs_remediation = self._check_needs_remediation(diagnosis, context)
            
            return AgentResponse(
                agent_type=self.agent_type,
                success=True,
                message=diagnosis,
                data={
                    "investigation_results": investigation_results,
                    "needs_remediation": needs_remediation,
                },
                next_agent=AgentType.REMEDIATION if needs_remediation else None,
                tools_used=[r["tool"] for r in investigation_results],
                reasoning="Multi-step diagnostic analysis completed",
                confidence=self._calculate_confidence(investigation_results),
            )
            
        except Exception as e:
            self.logger.error(f"Error in diagnosis: {e}")
            return AgentResponse(
                agent_type=self.agent_type,
                success=False,
                message=f"Diagnostic error: {str(e)}",
                confidence=0.0,
            )
    
    async def _run_investigation(self, context: AgentContext) -> list:
        """Run systematic investigation using available tools"""
        results = []
        entities = context.metadata.get("entities", {})
        devices = entities.get("devices", [])
        
        investigation_plan = self._create_investigation_plan(context)
        
        for step in investigation_plan:
            tool_name = step["tool"]
            params = step["params"]
            
            for tool in self.tools:
                if tool.name == tool_name:
                    try:
                        result = await tool.execute(**params)
                        results.append({
                            "tool": tool_name,
                            "step": step["description"],
                            "params": params,
                            "result": result,
                            "success": True,
                        })
                    except Exception as e:
                        results.append({
                            "tool": tool_name,
                            "step": step["description"],
                            "params": params,
                            "error": str(e),
                            "success": False,
                        })
                    break
        
        return results
    
    def _create_investigation_plan(self, context: AgentContext) -> list:
        """Create a systematic investigation plan based on the query"""
        query_lower = context.query.lower()
        entities = context.metadata.get("entities", {})
        devices = entities.get("devices", [])
        interfaces = entities.get("interfaces", [])
        
        plan = []
        
        if devices:
            for device in devices:
                plan.append({
                    "tool": "device_status",
                    "description": f"Check health of {device}",
                    "params": {"device_name": device},
                })
        
        if "connectivity" in query_lower or "reach" in query_lower:
            plan.append({
                "tool": "path_trace",
                "description": "Trace network path",
                "params": {"source": devices[0] if devices else "unknown"},
            })
        
        if interfaces or "interface" in query_lower or "port" in query_lower:
            for device in devices or ["all"]:
                plan.append({
                    "tool": "interface_status",
                    "description": f"Check interface status on {device}",
                    "params": {"device_name": device, "interfaces": interfaces},
                })
        
        if "acl" in query_lower or "block" in query_lower or "denied" in query_lower:
            plan.append({
                "tool": "acl_analysis",
                "description": "Analyze ACL rules",
                "params": {"devices": devices},
            })
        
        if "route" in query_lower or "bgp" in query_lower or "ospf" in query_lower:
            plan.append({
                "tool": "route_analysis",
                "description": "Analyze routing",
                "params": {"devices": devices},
            })
        
        plan.append({
            "tool": "log_search",
            "description": "Search recent logs for errors",
            "params": {"devices": devices, "severity": "error", "minutes": 60},
        })
        
        return plan
    
    def _format_graph_context(self, topology: dict) -> str:
        """Format graph RAG context (topology relationships)"""
        if not topology:
            return "## Graph RAG Context:\nNo topology data available."
        
        lines = ["## Graph RAG Context (Network Topology):"]
        
        if "path" in topology:
            lines.append("\n### Network Path:")
            for hop in topology["path"]:
                lines.append(f"  {hop['device']} ({hop['interface']}) -> ")
        
        if "affected_devices" in topology:
            lines.append(f"\n### Affected Devices: {', '.join(topology['affected_devices'])}")
        
        if "acl_chain" in topology:
            lines.append("\n### ACL Chain:")
            for acl in topology["acl_chain"]:
                lines.append(f"  - {acl['device']}: {acl['acl_name']} ({acl['action']})")
        
        return "\n".join(lines)
    
    def _format_vector_context(self, docs: list) -> str:
        """Format vector RAG context (runbooks, past incidents)"""
        if not docs:
            return "## Vector RAG Context:\nNo relevant documentation found."
        
        lines = ["## Vector RAG Context (Runbooks & Past Incidents):"]
        
        for i, doc in enumerate(docs[:5], 1):
            doc_type = doc.get("type", "document")
            lines.append(f"\n### {doc_type.title()} {i}: {doc.get('title', 'Untitled')}")
            lines.append(f"Relevance: {doc.get('score', 0):.2f}")
            lines.append(f"Content:\n{doc.get('content', '')[:800]}")
        
        return "\n".join(lines)
    
    def _build_diagnostic_prompt(
        self,
        query: str,
        investigation_results: list,
        graph_context: str,
        vector_context: str,
        metadata: dict,
    ) -> str:
        """Build comprehensive diagnostic prompt"""
        parts = [
            f"## Problem Statement:\n{query}",
            f"\n## Extracted Entities:\n{json.dumps(metadata.get('entities', {}), indent=2)}",
            f"\n{graph_context}",
            f"\n{vector_context}",
            "\n## Investigation Results:",
        ]
        
        for result in investigation_results:
            status = "✓" if result.get("success") else "✗"
            parts.append(f"\n### {status} {result['step']}")
            if result.get("success"):
                parts.append(f"```json\n{json.dumps(result['result'], indent=2)}\n```")
            else:
                parts.append(f"Error: {result.get('error', 'Unknown error')}")
        
        parts.append("\n---")
        parts.append("Based on all the above information, provide a comprehensive diagnosis following the specified format.")
        
        return "\n".join(parts)
    
    def _check_needs_remediation(self, diagnosis: str, context: AgentContext) -> bool:
        """Check if the diagnosis suggests remediation is needed"""
        remediation_indicators = [
            "recommend",
            "should be",
            "needs to be",
            "must be",
            "fix",
            "update",
            "change",
            "configure",
            "enable",
            "disable",
        ]
        diagnosis_lower = diagnosis.lower()
        return any(indicator in diagnosis_lower for indicator in remediation_indicators)
    
    def _calculate_confidence(self, investigation_results: list) -> float:
        """Calculate confidence based on investigation success rate"""
        if not investigation_results:
            return 0.5
        
        successful = sum(1 for r in investigation_results if r.get("success"))
        return min(0.95, 0.5 + (successful / len(investigation_results)) * 0.45)
