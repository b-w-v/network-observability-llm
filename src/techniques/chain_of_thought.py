"""
Chain-of-Thought (CoT) Reasoning for Network Diagnostics

Implements step-by-step reasoning to improve diagnostic accuracy.
"""
from typing import Any, Optional
from dataclasses import dataclass


@dataclass
class ReasoningStep:
    """A single step in the reasoning chain"""
    step_number: int
    action: str
    observation: str
    conclusion: str


class ChainOfThoughtReasoner:
    """
    Implements Chain-of-Thought reasoning for network troubleshooting.
    
    Forces the LLM to break down complex problems into steps,
    improving accuracy on diagnostic tasks.
    """
    
    def __init__(self):
        self.reasoning_template = self._get_template()
    
    def _get_template(self) -> str:
        """Get the CoT reasoning template"""
        return """You are a network diagnostic expert. Analyze the problem using step-by-step reasoning.

## Problem
{problem}

## Available Information
{context}

## Step-by-Step Analysis

### Step 1: Define the Problem
- What exactly is the symptom?
- What is the expected behavior?
- What is the actual behavior?

### Step 2: Identify Scope
- Which devices are involved?
- What is the network path?
- What protocols are in use?

### Step 3: Form Hypotheses
List possible causes ranked by likelihood:
1. [Most likely cause]
2. [Second most likely]
3. [Third possibility]

### Step 4: Gather Evidence
For each hypothesis, what evidence supports or refutes it?

### Step 5: Root Cause Determination
Based on the evidence, the root cause is:
[State the root cause with confidence level]

### Step 6: Resolution
Recommended fix:
[Specific commands or actions]

### Step 7: Verification
How to verify the fix:
[Verification steps]

Now, analyze the problem following these steps:"""

    def build_cot_prompt(
        self,
        problem: str,
        context: str = "No additional context provided.",
    ) -> str:
        """Build a chain-of-thought prompt"""
        return self.reasoning_template.format(
            problem=problem,
            context=context,
        )
    
    def parse_reasoning_steps(self, response: str) -> list[ReasoningStep]:
        """Parse the reasoning steps from LLM response"""
        steps = []
        current_step = None
        current_content = []
        
        for line in response.split('\n'):
            if line.startswith('### Step'):
                if current_step is not None:
                    steps.append(ReasoningStep(
                        step_number=current_step,
                        action=f"Step {current_step}",
                        observation='\n'.join(current_content),
                        conclusion="",
                    ))
                # Extract step number
                try:
                    current_step = int(line.split('Step')[1].split(':')[0].strip())
                except:
                    current_step = len(steps) + 1
                current_content = []
            else:
                current_content.append(line)
        
        # Add last step
        if current_step is not None:
            steps.append(ReasoningStep(
                step_number=current_step,
                action=f"Step {current_step}",
                observation='\n'.join(current_content),
                conclusion="",
            ))
        
        return steps
    
    def extract_root_cause(self, response: str) -> Optional[str]:
        """Extract the root cause from CoT response"""
        lines = response.split('\n')
        
        for i, line in enumerate(lines):
            if 'root cause' in line.lower():
                # Return this line and the next few
                return '\n'.join(lines[i:i+3])
        
        return None
    
    def extract_resolution(self, response: str) -> Optional[str]:
        """Extract the resolution steps from CoT response"""
        in_resolution = False
        resolution_lines = []
        
        for line in response.split('\n'):
            if 'resolution' in line.lower() or 'recommended fix' in line.lower():
                in_resolution = True
                continue
            elif in_resolution and line.startswith('###'):
                break
            elif in_resolution:
                resolution_lines.append(line)
        
        return '\n'.join(resolution_lines).strip() if resolution_lines else None


class ReActReasoner:
    """
    ReAct (Reasoning + Acting) implementation.
    
    Combines reasoning with tool use for network diagnostics.
    """
    
    def __init__(self, tools: dict[str, callable] = None):
        self.tools = tools or {}
        self.max_iterations = 5
    
    def get_react_prompt(self, problem: str, tools_description: str) -> str:
        """Get the ReAct prompt template"""
        return f"""You are a network diagnostic agent. Solve problems by alternating between Thought, Action, and Observation.

## Available Tools
{tools_description}

## Problem
{problem}

## Format
Thought: [Your reasoning about what to do next]
Action: [tool_name(parameters)]
Observation: [Result from the tool - will be filled in]
... (repeat until solved)
Thought: [Final conclusion]
Answer: [Final answer with resolution]

Begin:

Thought:"""

    def parse_action(self, response: str) -> Optional[tuple[str, dict]]:
        """Parse an action from the response"""
        for line in response.split('\n'):
            if line.startswith('Action:'):
                action_str = line.replace('Action:', '').strip()
                # Parse tool_name(params)
                if '(' in action_str:
                    tool_name = action_str.split('(')[0]
                    params_str = action_str.split('(')[1].rstrip(')')
                    # Simple param parsing
                    params = {}
                    if params_str:
                        for param in params_str.split(','):
                            if '=' in param:
                                k, v = param.split('=')
                                params[k.strip()] = v.strip().strip('"\'')
                    return tool_name, params
        return None
    
    async def run_react_loop(
        self,
        problem: str,
        llm_func: callable,
    ) -> str:
        """
        Run the ReAct reasoning loop.
        
        Args:
            problem: The problem to solve
            llm_func: Async function to call LLM
        
        Returns:
            Final answer
        """
        tools_desc = "\n".join([
            f"- {name}: {func.__doc__ or 'No description'}"
            for name, func in self.tools.items()
        ])
        
        prompt = self.get_react_prompt(problem, tools_desc)
        history = prompt
        
        for i in range(self.max_iterations):
            # Get LLM response
            response = await llm_func(history)
            history += response
            
            # Check if we have an answer
            if 'Answer:' in response:
                return response.split('Answer:')[1].strip()
            
            # Parse and execute action
            action = self.parse_action(response)
            if action:
                tool_name, params = action
                if tool_name in self.tools:
                    observation = await self.tools[tool_name](**params)
                    history += f"\nObservation: {observation}\n\nThought:"
                else:
                    history += f"\nObservation: Tool '{tool_name}' not found.\n\nThought:"
        
        return "Max iterations reached without finding an answer."


# Demonstration
def demonstrate_cot():
    """Demonstrate Chain-of-Thought reasoning"""
    reasoner = ChainOfThoughtReasoner()
    
    print("=" * 60)
    print("CHAIN-OF-THOUGHT REASONING DEMONSTRATION")
    print("=" * 60)
    
    problem = "Users in VLAN 10 cannot access the internet but can reach local servers."
    context = """
    - Core router: 10.0.0.1
    - VLAN 10 gateway: 10.10.0.1
    - Internet gateway: 10.0.0.254
    - NAT configured on core router
    """
    
    prompt = reasoner.build_cot_prompt(problem, context)
    
    print("\nGenerated CoT Prompt:")
    print("-" * 40)
    print(prompt)
    
    # Simulated response
    simulated_response = """
### Step 1: Define the Problem
- Symptom: VLAN 10 users cannot access internet
- Expected: Users should reach external IPs
- Actual: Local connectivity works, internet fails

### Step 2: Identify Scope
- Devices: VLAN 10 switch, Core router
- Path: User -> VLAN 10 GW -> Core -> NAT -> Internet
- Protocols: IP routing, NAT

### Step 3: Form Hypotheses
1. NAT misconfiguration (most likely - local works)
2. Default route missing
3. ACL blocking outbound traffic

### Step 4: Gather Evidence
- NAT translations: Empty (no translations)
- Default route: Present (0.0.0.0/0 via 10.0.0.254)
- ACL: No blocking rules for VLAN 10

### Step 5: Root Cause Determination
Root cause: NAT inside interface not configured on VLAN 10 interface.
Confidence: High

### Step 6: Resolution
```
interface Vlan10
 ip nat inside
```

### Step 7: Verification
`show ip nat translations` should show active translations after fix.
"""
    
    print("\n\nParsed Reasoning Steps:")
    print("-" * 40)
    steps = reasoner.parse_reasoning_steps(simulated_response)
    for step in steps:
        print(f"Step {step.step_number}: {step.observation[:100]}...")
    
    print("\n\nExtracted Root Cause:")
    print("-" * 40)
    print(reasoner.extract_root_cause(simulated_response))


if __name__ == "__main__":
    demonstrate_cot()
