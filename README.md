# LLM-Powered Network Observability and Autonomous Troubleshooting

**Course:** LLMs: A Hands-on Approach, CCE IISc  
**Author:** Balasubramanian W V (wvbalan@gmail.com)  
**Date:** May 2026

A multi-agent LLM system combining Graph RAG and Vector RAG for intelligent network troubleshooting, automated root cause analysis, and guided remediation.

## Project Overview

This system addresses the challenge of network operations teams spending significant time on manual triage, diagnosis, and remediation. It uses LLMs to:

- **Democratize expert knowledge** through natural language querying
- **Automate root cause analysis** using hybrid RAG (Graph + Vector)
- **Enable autonomous diagnosis** with three-tier agent architecture
- **Integrate with network tools** via MCP (Model Context Protocol)

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                  User Interface (Chat)                       │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│               Control Agent (Orchestrator)                   │
│  • Query understanding & intent classification               │
│  • Agent routing (Status / Diagnostic / Remediation)         │
└─────────────────────────────────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        ▼                   ▼                   ▼
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│Status Agent │     │ Diagnostic  │     │ Remediation │
│   (L1)      │     │   Agent     │     │   Agent     │
│             │     │   (L2)      │     │   (L3)      │
└─────────────┘     └─────────────┘     └─────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                   Hybrid RAG System                          │
│  ┌──────────────┐              ┌──────────────┐             │
│  │  Graph RAG   │              │  Vector RAG  │             │
│  │  (Topology)  │              │  (Runbooks)  │             │
│  └──────────────┘              └──────────────┘             │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                  MCP Tool Gateway                            │
│    Network Devices (Simulator / EVE-NG / Cisco Sandbox)      │
└─────────────────────────────────────────────────────────────┘
```

## Features

- **Multi-Agent Architecture**: Control, Status, Diagnostic, and Remediation agents
- **Hybrid RAG**: Graph RAG for topology + Vector RAG for runbooks
- **MCP Tools**: device_status, interface_status, route_analysis, acl_analysis, etc.
- **Network Simulator**: Test without real devices
- **Web UI**: Interactive chat interface
- **Telemetry Collection**: Syslog and SNMP trap receivers

## Quick Start

### 1. Clone and Install

```bash
git clone https://github.com/YOUR_USERNAME/network-observability-llm.git
cd network-observability-llm

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Run Demo (Simulation Mode)

```bash
# Run the simulation demo
python scripts/run_demo.py
```

Output:
```
============================================================
Network Observability LLM - Demo Mode
============================================================

Running with simulated Cisco devices:
  - CSR1000v (IOS XE Router)
  - Catalyst 8000v (IOS XE Router)
  - Nexus 9000v (NX-OS Switch)

Device Status:
  csr1000v-1: online, CPU: 26%, Memory: 48%
  cat8000v-1: online, CPU: 22%, Memory: 39%
  nexus9000v-1: online, CPU: 10%, Memory: 41%
```

### 3. Run Web Interface

```bash
# Start the web server
python -m http.server 8000

# Open browser
open http://localhost:8000/index.html
```

### 4. Run Full System (with LLM)

```bash
# Set your OpenAI API key
cp .env.example .env
# Edit .env and add: OPENAI_API_KEY=your-key-here

# Run the full system
python main.py
```

## Evaluation Metrics (from Proposal Section 5)

| Metric | Target | Description |
|--------|--------|-------------|
| **Diagnostic Accuracy** | >90% | Correct root cause identification |
| **Retrieval Precision@5** | >85% | Relevant docs in top-5 chunks |
| **Time to Resolution** | <30s | Query to recommendation latency |
| **Hallucination Rate** | <5% | Fabricated network facts |
| **Tool Accuracy** | >95% | Correct tool selection |

### Run Evaluation

```bash
# Run all evaluations
python scripts/run_evaluation.py --mode all

# Run specific evaluations
python scripts/run_evaluation.py --mode metrics
python scripts/run_evaluation.py --mode ablations
python scripts/run_evaluation.py --mode baselines
```

## Ablation Studies (from Proposal Section 5)

1. **RAG Architecture**: Graph RAG vs Vector RAG vs Hybrid
2. **Topology Encoding**: Adjacency list vs GNN embeddings vs Text
3. **Learning Strategy**: Zero-shot vs Few-shot vs Fine-tuned
4. **Context Window**: 1K vs 4K vs 8K vs 16K tokens
5. **Chunking Strategy**: Fixed vs Semantic vs Sliding vs Recursive

## Baselines (from Proposal Section 5)

1. **BM25**: Keyword-based search over runbooks
2. **Vector RAG Only**: Without graph context
3. **Direct LLM**: No retrieval (parametric knowledge only)
4. **Rule-based**: Traditional expert system

## Project Structure

```
network-observability-llm/
├── config/
│   ├── settings.yaml         # Application configuration
│   ├── devices.yaml          # Network device inventory
│   └── cisco_sandbox.yaml    # Cisco DevNet sandbox config
├── data/
│   ├── runbooks/             # Troubleshooting runbooks (4 files)
│   └── incidents/            # Past incident records (2 files)
├── src/
│   ├── agents/               # Multi-agent framework
│   │   ├── base.py           # Base agent class
│   │   ├── control.py        # Query routing agent
│   │   ├── status.py         # L1 status queries
│   │   ├── diagnostic.py     # L2 root cause analysis
│   │   ├── remediation.py    # L3 config changes
│   │   └── orchestrator.py   # Agent coordinator
│   ├── rag/                  # RAG implementations
│   │   ├── graph_rag.py      # NetworkX-based topology RAG
│   │   ├── vector_rag.py     # ChromaDB-based document RAG
│   │   └── hybrid.py         # Combined Graph + Vector RAG
│   ├── network/              # Device interaction
│   │   ├── device.py         # SSH/Netmiko device class
│   │   ├── device_manager.py # Multi-device manager
│   │   ├── simulator.py      # Network simulator
│   │   └── cisco_sandbox.py  # DevNet sandbox client
│   ├── mcp_tools/            # MCP tool implementations
│   │   ├── base.py           # Tool registry
│   │   ├── device_tools.py   # Network tools
│   │   └── server.py         # MCP server
│   ├── telemetry/            # Telemetry collection
│   │   ├── collector.py      # Event aggregator
│   │   ├── syslog.py         # Syslog receiver
│   │   └── snmp.py           # SNMP trap receiver
│   ├── ui/                   # Web interface
│   │   └── app.py            # FastAPI application
│   ├── evaluation/           # Evaluation framework
│   │   ├── metrics.py        # 5 evaluation metrics
│   │   ├── harness.py        # Evaluation harness
│   │   ├── ablations.py      # Ablation studies
│   │   └── baselines.py      # Baseline comparisons
│   ├── fine_tuning/          # Fine-tuning module
│   │   ├── data_preparation.py
│   │   ├── openai_finetune.py
│   │   └── evaluation.py
│   └── techniques/           # LLM techniques
│       ├── prompt_engineering.py
│       ├── few_shot.py
│       ├── chain_of_thought.py
│       └── self_consistency.py
├── scripts/
│   ├── run_demo.py           # Simulation demo
│   ├── run_evaluation.py     # Run evaluation suite
│   ├── load_data.py          # Load RAG data
│   └── eve_ng_topology.py    # EVE-NG topology generator
├── tests/                    # Unit tests
├── main.py                   # Application entry point
├── requirements.txt          # Python dependencies
├── Dockerfile                # Container build
└── docker-compose.yaml       # Multi-container setup
```

## Usage Examples

### Status Queries
```
"Is csr1000v-1 up?"
"Show interface status on cat8000v-1"
"What's the CPU utilization?"
```

### Diagnostic Queries
```
"Why can't traffic reach 10.0.1.0/24?"
"Analyze the ACLs between router1 and firewall"
"What's causing BGP to flap?"
```

### Remediation Requests
```
"Enable interface GigabitEthernet0/2"
"Add permit rule for HTTPS traffic"
"Fix the OSPF configuration"
```

## Connecting to Real Devices

### Option 1: Cisco DevNet Sandbox (Free)
```bash
# Get credentials from https://devnetsandbox.cisco.com
# Update config/cisco_sandbox.yaml with current credentials
python scripts/test_cisco_sandbox.py
```

### Option 2: EVE-NG Lab
```bash
# Generate topology
python scripts/eve_ng_topology.py

# Update config/devices.yaml with your EVE-NG device IPs
# Run the system
python main.py
```

## Evaluation Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| Diagnostic Accuracy | Correct root cause identification | >90% |
| Retrieval Precision@5 | Relevant docs in top-5 | >85% |
| Time to Resolution | Query to recommendation | <30s |
| Hallucination Rate | Fabricated network facts | <5% |
| Tool Invocation Accuracy | Correct tool selection | >95% |

## Technologies Used

- **LLM**: OpenAI GPT-4 / GPT-4o-mini
- **Graph RAG**: NetworkX (can use Neo4j for production)
- **Vector RAG**: ChromaDB with sentence-transformers
- **Network Automation**: Netmiko, NAPALM, RESTCONF
- **Web Framework**: FastAPI, WebSockets
- **Telemetry**: Syslog, SNMP

## References

1. Edge, D., et al. "From Local to Global: A Graph RAG Approach" - Microsoft Research, 2024
2. Yao, S., et al. "ReAct: Synergizing Reasoning and Acting" - ICLR 2023
3. Qin, Y., et al. "ToolLLM: Facilitating LLMs to Master APIs" - NeurIPS 2023
4. Lewis, P., et al. "Retrieval-Augmented Generation for NLP" - NeurIPS 2020

## License

MIT License

## Author

**Balasubramanian W V**  
CCE IISc - LLMs: A Hands-on Approach Course Project (May 2026)
