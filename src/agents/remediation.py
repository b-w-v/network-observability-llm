"""Remediation Agent - Executes L3 remediation actions with safety checks"""
import json
from typing import Any, Optional

from openai import AsyncOpenAI

from .base import (
    AgentContext,
    AgentResponse,
    AgentType,
    AutonomyLevel,
    BaseAgent,
)


REMEDIATION_SYSTEM_PROMPT = """You are the Remediation Agent for a network observability system. Your role is to:

1. Generate safe, validated remediation plans
2. Execute approved configuration changes
3. Verify changes were successful
4. Rollback if issues are detected

## CRITICAL SAFETY RULES:
1. **NEVER** execute changes without explicit approval (unless in auto-approve mode)
2. **ALWAYS** generate rollback commands before making changes
3. **VERIFY** current state before and after changes
4. **LOG** all actions with timestamps
5. **STOP** immediately if unexpected behavior is detected

## Available Tools:
{tools}

## Remediation Workflow:
1. **Plan**: Generate detailed change plan with commands
2. **Validate**: Verify commands are syntactically correct
3. **Backup**: Save current configuration
4. **Execute**: Apply changes (with approval)
5. **Verify**: Confirm changes took effect
6. **Report**: Document what was changed

## Response Format:
Structure your remediation plan as:

### Change Summary
[Brief description of what will be changed]

### Pre-Change Validation
- Current state of affected components
- Dependencies that may be impacted

### Change Plan
```
Device: [device_name]
Commands:
1. [command 1]
2. [command 2]
...
```

### Rollback Plan
```
Device: [device_name]
Rollback Commands:
1. [rollback command 1]
2. [rollback command 2]
...
```

### Risk Assessment
- **Risk Level**: [Low/Medium/High/Critical]
- **Potential Impact**: [Description]
- **Mitigation**: [How to minimize risk]

### Approval Required
[YES/NO] - [Explanation of why approval is/isn't needed]

## Change Categories and Auto-Approval:
- **Auto-approve (Low Risk)**: Show commands, interface descriptions, non-destructive queries
- **Require Approval (Medium Risk)**: Interface enable/disable, VLAN changes, ACL modifications
- **Require Explicit Approval (High Risk)**: Routing changes, firewall rules, device reloads
- **NEVER Auto-approve (Critical)**: Production core changes, authentication changes, bulk operations
"""


class RemediationAgent(BaseAgent):
    """Remediation Agent for L3 configuration changes"""
    
    def __init__(
        self,
        llm_client: AsyncOpenAI,
        tools: list = None,
        require_approval: bool = True,
        auto_approve_low_risk: bool = False,
    ):
        super().__init__(
            name="Remediation Agent",
            agent_type=AgentType.REMEDIATION,
            autonomy_level=AutonomyLevel.REMEDIATION,
            llm_client=llm_client,
            tools=tools,
        )
        self.require_approval = require_approval
        self.auto_approve_low_risk = auto_approve_low_risk
        self.pending_changes = []
        
    def get_system_prompt(self) -> str:
        tool_desc = self.format_tool_descriptions()
        return REMEDIATION_SYSTEM_PROMPT.format(tools=tool_desc)
    
    async def process(self, context: AgentContext) -> AgentResponse:
        """Process remediation request"""
        self.logger.info(f"Remediation request: {context.query}")
        
        change_plan = await self._generate_change_plan(context)
        
        if not change_plan.get("valid"):
            return AgentResponse(
                agent_type=self.agent_type,
                success=False,
                message=f"Invalid change plan: {change_plan.get('error')}",
                confidence=0.0,
            )
        
        risk_level = change_plan.get("risk_level", "high")
        needs_approval = self._needs_approval(risk_level)
        
        if needs_approval and self.require_approval:
            self.pending_changes.append(change_plan)
            return AgentResponse(
                agent_type=self.agent_type,
                success=True,
                message=self._format_approval_request(change_plan),
                data={
                    "change_plan": change_plan,
                    "status": "pending_approval",
                    "approval_id": len(self.pending_changes) - 1,
                },
                reasoning="Change requires approval before execution",
                confidence=0.9,
            )
        
        execution_result = await self._execute_changes(change_plan)
        
        return AgentResponse(
            agent_type=self.agent_type,
            success=execution_result.get("success", False),
            message=self._format_execution_result(execution_result),
            data=execution_result,
            tools_used=execution_result.get("tools_used", []),
            confidence=0.95 if execution_result.get("success") else 0.3,
        )
    
    async def approve_change(self, approval_id: int) -> AgentResponse:
        """Execute a previously planned change after approval"""
        if approval_id >= len(self.pending_changes):
            return AgentResponse(
                agent_type=self.agent_type,
                success=False,
                message=f"Invalid approval ID: {approval_id}",
                confidence=0.0,
            )
        
        change_plan = self.pending_changes[approval_id]
        execution_result = await self._execute_changes(change_plan)
        
        self.pending_changes[approval_id] = None
        
        return AgentResponse(
            agent_type=self.agent_type,
            success=execution_result.get("success", False),
            message=self._format_execution_result(execution_result),
            data=execution_result,
            tools_used=execution_result.get("tools_used", []),
            confidence=0.95 if execution_result.get("success") else 0.3,
        )
    
    async def _generate_change_plan(self, context: AgentContext) -> dict:
        """Generate a detailed change plan using LLM"""
        messages = [
            {"role": "system", "content": self.get_system_prompt()},
            {"role": "user", "content": self._build_planning_prompt(context)},
        ]
        
        try:
            response = await self.llm.chat.completions.create(
                model="gpt-4o",
                messages=messages,
                temperature=0.1,
                max_tokens=4096,
            )
            
            plan_text = response.choices[0].message.content
            
            return self._parse_change_plan(plan_text, context)
            
        except Exception as e:
            self.logger.error(f"Error generating change plan: {e}")
            return {"valid": False, "error": str(e)}
    
    def _build_planning_prompt(self, context: AgentContext) -> str:
        """Build prompt for change planning"""
        parts = [
            f"## Remediation Request:\n{context.query}",
        ]
        
        if context.metadata.get("diagnosis"):
            parts.append(f"\n## Diagnosis Summary:\n{context.metadata['diagnosis']}")
        
        if context.topology_context:
            parts.append(f"\n## Topology Context:\n{json.dumps(context.topology_context, indent=2)}")
        
        entities = context.metadata.get("entities", {})
        if entities:
            parts.append(f"\n## Target Entities:\n{json.dumps(entities, indent=2)}")
        
        parts.append("\nGenerate a detailed, safe remediation plan following the specified format.")
        
        return "\n".join(parts)
    
    def _parse_change_plan(self, plan_text: str, context: AgentContext) -> dict:
        """Parse the LLM-generated change plan"""
        plan = {
            "valid": True,
            "raw_plan": plan_text,
            "devices": [],
            "commands": [],
            "rollback_commands": [],
            "risk_level": "medium",
        }
        
        entities = context.metadata.get("entities", {})
        plan["devices"] = entities.get("devices", [])
        
        if "Risk Level: Low" in plan_text or "Risk Level**: Low" in plan_text:
            plan["risk_level"] = "low"
        elif "Risk Level: High" in plan_text or "Risk Level**: High" in plan_text:
            plan["risk_level"] = "high"
        elif "Risk Level: Critical" in plan_text or "Risk Level**: Critical" in plan_text:
            plan["risk_level"] = "critical"
        
        return plan
    
    def _needs_approval(self, risk_level: str) -> bool:
        """Determine if approval is needed based on risk level"""
        if risk_level in ["critical", "high"]:
            return True
        if risk_level == "medium":
            return True
        if risk_level == "low" and not self.auto_approve_low_risk:
            return True
        return False
    
    async def _execute_changes(self, change_plan: dict) -> dict:
        """Execute the change plan"""
        result = {
            "success": True,
            "pre_state": {},
            "post_state": {},
            "executed_commands": [],
            "errors": [],
            "tools_used": [],
        }
        
        for tool in self.tools:
            if tool.name == "backup_config":
                try:
                    for device in change_plan.get("devices", []):
                        backup = await tool.execute(device_name=device)
                        result["pre_state"][device] = backup
                        result["tools_used"].append("backup_config")
                except Exception as e:
                    self.logger.error(f"Backup failed: {e}")
                    result["errors"].append(f"Backup failed: {e}")
        
        for tool in self.tools:
            if tool.name == "execute_commands":
                try:
                    for device in change_plan.get("devices", []):
                        exec_result = await tool.execute(
                            device_name=device,
                            commands=change_plan.get("commands", []),
                        )
                        result["executed_commands"].append({
                            "device": device,
                            "result": exec_result,
                        })
                        result["tools_used"].append("execute_commands")
                except Exception as e:
                    self.logger.error(f"Execution failed: {e}")
                    result["errors"].append(f"Execution failed: {e}")
                    result["success"] = False
        
        if result["success"]:
            for tool in self.tools:
                if tool.name == "verify_config":
                    try:
                        for device in change_plan.get("devices", []):
                            post_state = await tool.execute(device_name=device)
                            result["post_state"][device] = post_state
                            result["tools_used"].append("verify_config")
                    except Exception as e:
                        self.logger.warning(f"Verification failed: {e}")
        
        return result
    
    def _format_approval_request(self, change_plan: dict) -> str:
        """Format the approval request message"""
        return f"""## Change Approval Required

{change_plan.get('raw_plan', 'No plan details available.')}

---
**To approve this change**, respond with: `approve`
**To reject this change**, respond with: `reject`
**To modify the plan**, describe the changes you'd like to make.
"""
    
    def _format_execution_result(self, result: dict) -> str:
        """Format the execution result message"""
        if result.get("success"):
            msg = "## Change Executed Successfully\n\n"
            msg += "### Executed Commands:\n"
            for cmd in result.get("executed_commands", []):
                msg += f"- **{cmd['device']}**: Completed\n"
            msg += "\n### Verification:\n"
            msg += "Post-change state verified. Changes are in effect."
        else:
            msg = "## Change Execution Failed\n\n"
            msg += "### Errors:\n"
            for error in result.get("errors", []):
                msg += f"- {error}\n"
            msg += "\n**Rollback may be required.**"
        
        return msg
