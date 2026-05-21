"""
Prompt Engineering Techniques for Network Domain

Demonstrates various prompting strategies:
1. Zero-shot prompting
2. Few-shot prompting
3. Role-based prompting
4. Chain-of-thought prompting
5. Structured output prompting
"""
from typing import Any


class PromptTemplates:
    """Collection of prompt templates for network troubleshooting"""
    
    # Zero-shot prompts
    ZERO_SHOT_STATUS = """Check the status of {device_name} and report if it's operational."""
    
    ZERO_SHOT_DIAGNOSTIC = """Analyze why {problem_description} and identify the root cause."""
    
    # Role-based prompts (more effective)
    ROLE_BASED_STATUS = """You are a senior network engineer with 15 years of experience.
    
Check the status of {device_name}. Report:
1. Device health (CPU, memory, uptime)
2. Interface states
3. Any anomalies or warnings

Be concise and factual."""

    ROLE_BASED_DIAGNOSTIC = """You are a network incident responder specializing in root cause analysis.

Analyze this issue: {problem_description}

Follow this methodology:
1. Define the exact symptoms
2. List possible causes
3. Gather evidence for each
4. Identify the most likely root cause
5. Recommend resolution steps

Support your analysis with specific technical details."""

    # Chain-of-thought prompts
    COT_DIAGNOSTIC = """You are a network troubleshooting expert.

Problem: {problem_description}

Let's think through this step by step:

Step 1 - Understand the symptoms:
What exactly is failing? What should be working?

Step 2 - Identify the path:
What devices and links are involved?

Step 3 - Check each component:
For each device in the path, what could cause this issue?

Step 4 - Analyze evidence:
What does the data tell us?

Step 5 - Conclude:
What is the root cause and how do we fix it?

Now, analyze the problem following these steps:"""

    # Structured output prompts
    STRUCTURED_OUTPUT = """Analyze the network issue and respond in this exact JSON format:

{{
    "summary": "Brief description of the issue",
    "affected_devices": ["device1", "device2"],
    "root_cause": "Primary cause of the issue",
    "severity": "low|medium|high|critical",
    "resolution_steps": [
        "Step 1",
        "Step 2"
    ],
    "verification": "How to verify the fix worked"
}}

Issue: {problem_description}

JSON Response:"""

    # Few-shot prompts
    FEW_SHOT_DIAGNOSTIC = """You are a network diagnostic expert. Here are some examples:

Example 1:
Issue: Users can't access the file server at 10.0.1.100
Analysis: Traced path from user VLAN to server. Found ACL on core-rtr-01 blocking port 445. 
Root Cause: ACL rule "deny tcp any any eq 445" blocking SMB traffic.
Fix: Add "permit tcp 10.0.0.0/24 host 10.0.1.100 eq 445" before the deny rule.

Example 2:
Issue: BGP neighbor 10.0.0.2 keeps going down
Analysis: Checked BGP timers and logs. Hold timer expiring due to high CPU on peer.
Root Cause: Peer device CPU at 98% due to routing table churn.
Fix: Stabilize peer device, consider increasing hold timer temporarily.

Example 3:
Issue: Intermittent packet loss on WAN link
Analysis: Interface counters show CRC errors increasing. Checked optical levels.
Root Cause: Degraded fiber optic cable causing bit errors.
Fix: Replace fiber patch cable or engage carrier for repair.

Now analyze this issue:
Issue: {problem_description}
Analysis:"""


class PromptOptimizer:
    """Optimize prompts for better LLM performance"""
    
    def __init__(self):
        self.templates = PromptTemplates()
    
    def optimize_for_task(self, task_type: str, context: dict) -> str:
        """
        Select and optimize prompt based on task type.
        
        Args:
            task_type: "status", "diagnostic", "remediation"
            context: Variables to fill in the prompt
        
        Returns:
            Optimized prompt string
        """
        if task_type == "status":
            template = self.templates.ROLE_BASED_STATUS
        elif task_type == "diagnostic":
            # Use chain-of-thought for complex diagnostics
            if context.get("complexity", "low") == "high":
                template = self.templates.COT_DIAGNOSTIC
            else:
                template = self.templates.FEW_SHOT_DIAGNOSTIC
        elif task_type == "structured":
            template = self.templates.STRUCTURED_OUTPUT
        else:
            template = self.templates.ZERO_SHOT_STATUS
        
        return template.format(**context)
    
    def add_context(self, base_prompt: str, context_items: list[str]) -> str:
        """Add relevant context to a prompt"""
        if not context_items:
            return base_prompt
        
        context_section = "\n\nRelevant Context:\n"
        for item in context_items[:5]:  # Limit context
            context_section += f"- {item}\n"
        
        return base_prompt + context_section
    
    def add_constraints(self, prompt: str, constraints: list[str]) -> str:
        """Add output constraints to prompt"""
        if not constraints:
            return prompt
        
        constraint_section = "\n\nConstraints:\n"
        for constraint in constraints:
            constraint_section += f"- {constraint}\n"
        
        return prompt + constraint_section


# Example usage
def demonstrate_prompting_techniques():
    """Demonstrate different prompting techniques"""
    
    optimizer = PromptOptimizer()
    
    print("=" * 60)
    print("PROMPT ENGINEERING TECHNIQUES DEMONSTRATION")
    print("=" * 60)
    
    # 1. Zero-shot
    print("\n1. ZERO-SHOT PROMPTING:")
    print("-" * 40)
    zero_shot = PromptTemplates.ZERO_SHOT_DIAGNOSTIC.format(
        problem_description="BGP neighbor is down"
    )
    print(zero_shot)
    
    # 2. Role-based
    print("\n2. ROLE-BASED PROMPTING:")
    print("-" * 40)
    role_based = PromptTemplates.ROLE_BASED_DIAGNOSTIC.format(
        problem_description="BGP neighbor is down"
    )
    print(role_based)
    
    # 3. Chain-of-thought
    print("\n3. CHAIN-OF-THOUGHT PROMPTING:")
    print("-" * 40)
    cot = PromptTemplates.COT_DIAGNOSTIC.format(
        problem_description="Users cannot reach external websites"
    )
    print(cot)
    
    # 4. Few-shot
    print("\n4. FEW-SHOT PROMPTING:")
    print("-" * 40)
    few_shot = PromptTemplates.FEW_SHOT_DIAGNOSTIC.format(
        problem_description="VoIP calls dropping randomly"
    )
    print(few_shot)
    
    # 5. Structured output
    print("\n5. STRUCTURED OUTPUT PROMPTING:")
    print("-" * 40)
    structured = PromptTemplates.STRUCTURED_OUTPUT.format(
        problem_description="Database server unreachable"
    )
    print(structured)


if __name__ == "__main__":
    demonstrate_prompting_techniques()
