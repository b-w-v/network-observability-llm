"""
Few-Shot Learning for Network Domain

Implements few-shot learning where examples are dynamically
selected based on similarity to the input query.
"""
from typing import Any, Optional
import json


class FewShotLearner:
    """
    Dynamic few-shot learning for network troubleshooting.
    
    Selects the most relevant examples from a bank of examples
    based on similarity to the input query.
    """
    
    def __init__(self):
        self.example_bank = self._initialize_examples()
    
    def _initialize_examples(self) -> list[dict]:
        """Initialize bank of few-shot examples"""
        return [
            # Interface issues
            {
                "category": "interface",
                "keywords": ["interface", "down", "link", "port", "cable"],
                "input": "Interface GigabitEthernet0/1 is down",
                "output": """**Analysis:**
1. Checked interface status: administratively down
2. No cable issues detected
3. Configuration shows 'shutdown' command

**Root Cause:** Interface was administratively disabled.

**Resolution:**
```
configure terminal
interface GigabitEthernet0/1
no shutdown
end
```

**Verification:** `show interface GigabitEthernet0/1` should show up/up"""
            },
            
            # Routing issues
            {
                "category": "routing",
                "keywords": ["route", "BGP", "OSPF", "unreachable", "path"],
                "input": "Cannot reach 10.0.1.0/24 network",
                "output": """**Analysis:**
1. Checked routing table - no route to 10.0.1.0/24
2. OSPF neighbor on connecting interface is down
3. Found MTU mismatch: local=1500, remote=9000

**Root Cause:** OSPF adjacency failed due to MTU mismatch.

**Resolution:**
```
interface GigabitEthernet0/1
ip mtu 9000
```
Or: `ip ospf mtu-ignore` if MTU can't be changed.

**Verification:** `show ip ospf neighbor` should show FULL state"""
            },
            
            # ACL issues
            {
                "category": "acl",
                "keywords": ["ACL", "blocked", "denied", "filter", "access"],
                "input": "Web traffic to server 10.0.1.100 is blocked",
                "output": """**Analysis:**
1. Traced path: User -> Router -> Server
2. Found ACL 'WEB_FILTER' on router interface
3. ACL denies TCP port 443 before permit rule

**Root Cause:** ACL rule order - deny before permit.

**Resolution:**
```
ip access-list extended WEB_FILTER
no 10 deny tcp any any eq 443
5 permit tcp any host 10.0.1.100 eq 443
```

**Verification:** `show access-lists WEB_FILTER` and test connectivity"""
            },
            
            # Performance issues
            {
                "category": "performance",
                "keywords": ["slow", "latency", "packet loss", "CPU", "memory"],
                "input": "Network is slow, high latency observed",
                "output": """**Analysis:**
1. Checked interface utilization - Gi0/0 at 95%
2. QoS policy shows all traffic in default queue
3. Large file transfers consuming bandwidth

**Root Cause:** Link saturation due to lack of QoS.

**Resolution:**
```
policy-map QOS_POLICY
 class VOICE
  priority percent 30
 class BUSINESS
  bandwidth percent 40
interface GigabitEthernet0/0
 service-policy output QOS_POLICY
```

**Verification:** `show policy-map interface Gi0/0`"""
            },
            
            # BGP specific
            {
                "category": "bgp",
                "keywords": ["BGP", "neighbor", "peer", "AS", "prefix"],
                "input": "BGP neighbor 10.0.0.2 stuck in Active state",
                "output": """**Analysis:**
1. BGP neighbor state: Active (trying to connect)
2. TCP port 179 connectivity: Failed
3. Found ACL blocking BGP on interface

**Root Cause:** ACL blocking TCP port 179 (BGP).

**Resolution:**
```
ip access-list extended INBOUND
 5 permit tcp host 10.0.0.2 host 10.0.0.1 eq 179
 6 permit tcp host 10.0.0.2 eq 179 host 10.0.0.1
```

**Verification:** `show ip bgp summary` - should show Established"""
            },
        ]
    
    def select_examples(
        self,
        query: str,
        n_examples: int = 3,
    ) -> list[dict]:
        """
        Select most relevant examples for the query.
        
        Uses keyword matching for simplicity.
        Can be enhanced with embeddings for semantic similarity.
        """
        query_lower = query.lower()
        
        # Score each example by keyword overlap
        scored_examples = []
        for example in self.example_bank:
            score = sum(
                1 for kw in example["keywords"]
                if kw.lower() in query_lower
            )
            if score > 0:
                scored_examples.append((score, example))
        
        # Sort by score and return top n
        scored_examples.sort(key=lambda x: x[0], reverse=True)
        return [ex for _, ex in scored_examples[:n_examples]]
    
    def build_few_shot_prompt(
        self,
        query: str,
        system_prompt: str = "You are a network troubleshooting expert.",
        n_examples: int = 2,
    ) -> list[dict]:
        """
        Build a few-shot prompt with dynamically selected examples.
        
        Returns messages in OpenAI chat format.
        """
        messages = [{"role": "system", "content": system_prompt}]
        
        # Add selected examples
        examples = self.select_examples(query, n_examples)
        
        for example in examples:
            messages.append({
                "role": "user",
                "content": f"Issue: {example['input']}"
            })
            messages.append({
                "role": "assistant", 
                "content": example["output"]
            })
        
        # Add the actual query
        messages.append({
            "role": "user",
            "content": f"Issue: {query}"
        })
        
        return messages
    
    def add_example(self, example: dict) -> None:
        """Add a new example to the bank"""
        required_keys = ["category", "keywords", "input", "output"]
        if all(k in example for k in required_keys):
            self.example_bank.append(example)
    
    def get_examples_by_category(self, category: str) -> list[dict]:
        """Get all examples in a category"""
        return [ex for ex in self.example_bank if ex["category"] == category]


# Demonstration
def demonstrate_few_shot():
    """Demonstrate few-shot learning"""
    learner = FewShotLearner()
    
    print("=" * 60)
    print("FEW-SHOT LEARNING DEMONSTRATION")
    print("=" * 60)
    
    query = "BGP session with 10.0.0.5 keeps dropping"
    
    print(f"\nQuery: {query}")
    print("\nSelected Examples:")
    
    examples = learner.select_examples(query, n_examples=2)
    for i, ex in enumerate(examples, 1):
        print(f"\n--- Example {i} ({ex['category']}) ---")
        print(f"Input: {ex['input']}")
        print(f"Output: {ex['output'][:200]}...")
    
    print("\n\nFull Few-Shot Prompt:")
    print("-" * 40)
    messages = learner.build_few_shot_prompt(query)
    for msg in messages:
        print(f"\n[{msg['role'].upper()}]")
        print(msg['content'][:300] + "..." if len(msg['content']) > 300 else msg['content'])


if __name__ == "__main__":
    demonstrate_few_shot()
