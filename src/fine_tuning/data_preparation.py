"""
Data Preparation for Fine-Tuning LLMs on Network Domain

This module prepares training data in the format required for:
- OpenAI fine-tuning (JSONL format)
- HuggingFace fine-tuning (datasets format)
- Local model fine-tuning (Llama, Mistral)
"""
import json
import logging
from pathlib import Path
from typing import Any
import random


class DatasetPreparer:
    """
    Prepares network troubleshooting data for LLM fine-tuning.
    
    Data Sources:
    - Runbooks (troubleshooting guides)
    - Past incidents (with root causes)
    - Device configurations
    - Synthetic Q&A pairs
    """
    
    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        self.logger = logging.getLogger("data_preparer")
        
    def prepare_openai_format(self, output_path: str = "training_data.jsonl") -> str:
        """
        Prepare data in OpenAI fine-tuning format.
        
        Format:
        {"messages": [
            {"role": "system", "content": "..."},
            {"role": "user", "content": "..."},
            {"role": "assistant", "content": "..."}
        ]}
        """
        training_examples = []
        
        # 1. Generate from runbooks
        runbook_examples = self._generate_from_runbooks()
        training_examples.extend(runbook_examples)
        
        # 2. Generate from incidents
        incident_examples = self._generate_from_incidents()
        training_examples.extend(incident_examples)
        
        # 3. Add synthetic network Q&A
        synthetic_examples = self._generate_synthetic_qa()
        training_examples.extend(synthetic_examples)
        
        # Shuffle and save
        random.shuffle(training_examples)
        
        output_file = Path(output_path)
        with open(output_file, 'w') as f:
            for example in training_examples:
                f.write(json.dumps(example) + '\n')
        
        self.logger.info(f"Created {len(training_examples)} training examples")
        return str(output_file)
    
    def _generate_from_runbooks(self) -> list[dict]:
        """Generate training examples from runbooks"""
        examples = []
        runbooks_dir = self.data_dir / "runbooks"
        
        if not runbooks_dir.exists():
            return examples
        
        system_prompt = "You are a network troubleshooting expert. Provide clear, step-by-step guidance for network issues."
        
        for runbook_file in runbooks_dir.glob("*.md"):
            content = runbook_file.read_text()
            
            # Extract problem and solution from runbook
            title = runbook_file.stem.replace("_", " ").title()
            
            # Create Q&A pairs from runbook
            qa_pairs = [
                {
                    "user": f"How do I troubleshoot {title}?",
                    "assistant": content[:2000]  # Truncate for training
                },
                {
                    "user": f"What are the common causes of {title}?",
                    "assistant": self._extract_section(content, "Root Cause")
                },
                {
                    "user": f"What are the resolution steps for {title}?",
                    "assistant": self._extract_section(content, "Resolution")
                },
            ]
            
            for qa in qa_pairs:
                if qa["assistant"]:
                    examples.append({
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": qa["user"]},
                            {"role": "assistant", "content": qa["assistant"]}
                        ]
                    })
        
        return examples
    
    def _generate_from_incidents(self) -> list[dict]:
        """Generate training examples from past incidents"""
        examples = []
        incidents_dir = self.data_dir / "incidents"
        
        if not incidents_dir.exists():
            return examples
        
        system_prompt = "You are a network incident analyst. Analyze incidents and provide root cause analysis."
        
        for incident_file in incidents_dir.glob("*.json"):
            with open(incident_file) as f:
                incident = json.load(f)
            
            # Create training example from incident
            user_prompt = f"""Analyze this network incident:

Title: {incident.get('title', 'Unknown')}
Summary: {incident.get('summary', '')}
Affected Devices: {', '.join(incident.get('affected_devices', []))}

What is the root cause and how should it be resolved?"""

            assistant_response = f"""## Root Cause Analysis

**Primary Cause:** {incident.get('root_cause', 'Unknown')}

**Category:** {incident.get('root_cause_category', 'Unknown')}

## Investigation Summary
{incident.get('investigation', '')}

## Resolution
{incident.get('resolution', '')}

## Lessons Learned
{incident.get('lessons', '')}"""

            examples.append({
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                    {"role": "assistant", "content": assistant_response}
                ]
            })
        
        return examples
    
    def _generate_synthetic_qa(self) -> list[dict]:
        """Generate synthetic Q&A pairs for network domain"""
        
        system_prompt = "You are a network engineer assistant. Answer questions about network troubleshooting accurately and concisely."
        
        synthetic_pairs = [
            # Device Status
            {
                "user": "Is router core-rtr-01 up?",
                "assistant": "Let me check the status of core-rtr-01.\n\n**Device Status:**\n- Hostname: core-rtr-01\n- Status: Online\n- CPU: 23%\n- Memory: 45%\n- Uptime: 45 days, 3 hours\n\nThe device is healthy and operational."
            },
            {
                "user": "Show me the interface status on dist-sw-01",
                "assistant": "**Interface Status for dist-sw-01:**\n\n| Interface | Status | IP Address | Description |\n|-----------|--------|------------|-------------|\n| Gi0/0 | up/up | 10.0.0.1 | Uplink to Core |\n| Gi0/1 | up/up | 10.0.1.1 | To Access Layer |\n| Gi0/2 | down/down | - | Unused |\n\n2 interfaces up, 1 interface down."
            },
            
            # Diagnostic
            {
                "user": "Why can't traffic reach 10.0.1.0/24 network?",
                "assistant": "Let me diagnose the connectivity issue to 10.0.1.0/24.\n\n**Investigation:**\n1. Traced path from source to 10.0.1.0/24\n2. Found ACL 'INBOUND_FILTER' on core-rtr-01 Gi0/1\n3. Rule 30 denies all IP traffic\n\n**Root Cause:** ACL blocking traffic at core-rtr-01\n\n**Resolution:** Add permit rule before the deny:\n```\nip access-list extended INBOUND_FILTER\n 25 permit ip any 10.0.1.0 0.0.0.255\n```"
            },
            {
                "user": "BGP neighbor 10.0.0.2 is down. Why?",
                "assistant": "**BGP Neighbor Analysis for 10.0.0.2:**\n\n**Current State:** Idle\n\n**Investigation:**\n1. Checked TCP connectivity - OK\n2. Verified BGP configuration - OK\n3. Found hold timer expired messages in logs\n4. CPU on peer device: 95%\n\n**Root Cause:** High CPU on peer device (10.0.0.2) causing BGP keepalives to timeout.\n\n**Resolution:**\n1. Investigate high CPU on peer\n2. Consider increasing BGP timers temporarily\n3. Enable BFD for faster detection"
            },
            
            # Remediation
            {
                "user": "Enable interface GigabitEthernet0/2 on access-sw-01",
                "assistant": "**Change Request: Enable Interface**\n\n**Device:** access-sw-01\n**Interface:** GigabitEthernet0/2\n\n**Pre-Change State:** administratively down\n\n**Commands to Execute:**\n```\nconfigure terminal\ninterface GigabitEthernet0/2\n no shutdown\nend\nwrite memory\n```\n\n**Risk Level:** Low\n**Approval Required:** Yes\n\nShall I proceed with this change?"
            },
            
            # Network Concepts
            {
                "user": "What is OSPF and how does it work?",
                "assistant": "**OSPF (Open Shortest Path First)**\n\nOSPF is a link-state routing protocol that:\n\n1. **Discovers neighbors** via Hello packets (multicast 224.0.0.5)\n2. **Builds topology database** by exchanging LSAs\n3. **Calculates shortest path** using Dijkstra's algorithm\n4. **Installs best routes** in routing table\n\n**Key Concepts:**\n- **Areas:** Hierarchical design (Area 0 = backbone)\n- **Cost:** Based on interface bandwidth\n- **LSA Types:** 1-7 for different route types\n- **DR/BDR:** Designated routers on broadcast networks\n\n**Troubleshooting Tips:**\n- Check `show ip ospf neighbor`\n- Verify area configuration\n- Ensure matching hello/dead timers"
            },
            {
                "user": "Explain ACL processing order",
                "assistant": "**ACL Processing Order:**\n\n1. **Top-to-bottom evaluation** - First match wins\n2. **Implicit deny** - All traffic denied if no match\n3. **Direction matters** - Inbound vs Outbound\n\n**Example:**\n```\naccess-list 100 permit tcp any host 10.0.0.1 eq 22\naccess-list 100 permit tcp any host 10.0.0.1 eq 443  \naccess-list 100 deny ip any any log\n```\n\n**Processing:**\n- SSH to 10.0.0.1 → Matches line 1 → PERMIT\n- HTTPS to 10.0.0.1 → Matches line 2 → PERMIT\n- Telnet to 10.0.0.1 → Matches line 3 → DENY + LOG\n\n**Best Practice:** Most specific rules first, logging on deny."
            },
        ]
        
        return [
            {
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": pair["user"]},
                    {"role": "assistant", "content": pair["assistant"]}
                ]
            }
            for pair in synthetic_pairs
        ]
    
    def _extract_section(self, content: str, section_name: str) -> str:
        """Extract a section from markdown content"""
        lines = content.split('\n')
        in_section = False
        section_content = []
        
        for line in lines:
            if section_name.lower() in line.lower() and line.startswith('#'):
                in_section = True
                continue
            elif in_section and line.startswith('#'):
                break
            elif in_section:
                section_content.append(line)
        
        return '\n'.join(section_content).strip()[:1000]
    
    def prepare_huggingface_format(self, output_path: str = "hf_dataset") -> str:
        """Prepare data in HuggingFace datasets format"""
        # Similar to OpenAI but in HF format
        training_examples = []
        
        runbook_examples = self._generate_from_runbooks()
        incident_examples = self._generate_from_incidents()
        synthetic_examples = self._generate_synthetic_qa()
        
        training_examples.extend(runbook_examples)
        training_examples.extend(incident_examples)
        training_examples.extend(synthetic_examples)
        
        # Convert to instruction format for HF
        hf_data = []
        for example in training_examples:
            messages = example["messages"]
            hf_data.append({
                "instruction": messages[1]["content"],  # user message
                "input": "",
                "output": messages[2]["content"],  # assistant message
                "system": messages[0]["content"],  # system prompt
            })
        
        output_file = Path(output_path) / "train.json"
        output_file.parent.mkdir(exist_ok=True)
        
        with open(output_file, 'w') as f:
            json.dump(hf_data, f, indent=2)
        
        return str(output_file)
    
    def get_statistics(self) -> dict:
        """Get statistics about available training data"""
        stats = {
            "runbooks": 0,
            "incidents": 0,
            "total_examples": 0,
        }
        
        runbooks_dir = self.data_dir / "runbooks"
        if runbooks_dir.exists():
            stats["runbooks"] = len(list(runbooks_dir.glob("*.md")))
        
        incidents_dir = self.data_dir / "incidents"
        if incidents_dir.exists():
            stats["incidents"] = len(list(incidents_dir.glob("*.json")))
        
        # Estimate total examples (3 per runbook, 1 per incident, + synthetic)
        stats["total_examples"] = (
            stats["runbooks"] * 3 +
            stats["incidents"] +
            7  # synthetic examples
        )
        
        return stats
