# Video Demo Script - LLM-Powered Network Observability

## Duration: ~5 minutes

---

## SLIDE 1: Introduction (30 sec)

**Script:**
"Hello! Today I'll demonstrate an LLM-powered Network Observability system that uses AI to troubleshoot network issues automatically.

The problem: Network teams spend 6-8 days on average resolving incidents due to fragmented tools and the need for expert knowledge.

Our solution: A multi-agent LLM system combining Graph RAG and Vector RAG for intelligent network troubleshooting."

---

## SLIDE 2: Architecture Overview (45 sec)

**Script:**
"The system has 4 main components:

1. **Control Agent** - Understands your query and routes it
2. **Status Agent** - Handles simple status checks (Is device X up?)
3. **Diagnostic Agent** - Performs root cause analysis
4. **Remediation Agent** - Executes fixes with approval

Below that, we have:
- **Graph RAG** - Stores network topology (which device connects to which)
- **Vector RAG** - Stores runbooks and past incidents
- **MCP Tools** - Connects to actual network devices"

---

## SLIDE 3: Demo - Running the System (1 min)

**Terminal Commands:**
```bash
cd /Users/bwv/Desktop/network-observability-llm

# Run simulation demo
python scripts/run_demo.py
```

**Script:**
"Let me run the demo. You can see:
- 3 simulated Cisco devices (CSR1000v, Catalyst 8000v, Nexus 9000v)
- Each showing CPU, memory, and uptime
- Interface status with up/down indicators
- Routing table showing BGP, OSPF, and static routes
- Fault injection capability for testing"

---

## SLIDE 4: Demo - Web Interface (1 min)

**Terminal Commands:**
```bash
python -m http.server 8000
# Open http://localhost:8000/index.html
```

**Script:**
"Here's our chat interface. Users can:
- Ask natural language questions like 'Is csr1000v-1 up?'
- View device inventory
- See available tools
- Get diagnostic responses

The system classifies queries as STATUS, DIAGNOSTIC, or REMEDIATION and routes to the appropriate agent."

---

## SLIDE 5: Key Features (45 sec)

**Script:**
"Key features of our system:

1. **Hybrid RAG** - Combines Graph RAG for topology with Vector RAG for documentation
   - Graph RAG knows: Device A connects to Device B via interface Gi0/0
   - Vector RAG knows: 'If interface is down, check cable first'

2. **Three-tier Autonomy**:
   - L1: Read-only status checks (automatic)
   - L2: Diagnostic analysis (automatic)
   - L3: Config changes (requires approval)

3. **MCP Integration** - Standard protocol for LLM-to-tool communication"

---

## SLIDE 6: Code Structure (30 sec)

**Script:**
"The codebase has 51 files organized as:
- `src/agents/` - Multi-agent framework
- `src/rag/` - Graph and Vector RAG implementations
- `src/network/` - Device communication and simulator
- `src/mcp_tools/` - Network tools (device_status, acl_analysis, etc.)
- `data/runbooks/` - Troubleshooting documentation"

---

## SLIDE 7: Sample Queries (30 sec)

**Script:**
"Example queries the system handles:

**Status:** 'Is core-router up?'
**Diagnostic:** 'Why can't traffic reach 10.0.1.0/24?'
**Remediation:** 'Enable interface GigabitEthernet0/2'

The diagnostic agent will:
1. Check device status
2. Trace the network path
3. Analyze ACLs
4. Search runbooks for similar issues
5. Present root cause with evidence"

---

## SLIDE 8: Conclusion (30 sec)

**Script:**
"In summary:
- We built an LLM-powered system for network troubleshooting
- Uses hybrid RAG (Graph + Vector) for comprehensive knowledge
- Multi-agent architecture with progressive autonomy
- Ready to connect to real devices via Cisco DevNet or EVE-NG

Future work:
- Fine-tuning on network-specific data
- Real-time telemetry integration
- Automated remediation with rollback

Thank you!"

---

## Quick Demo Commands

```bash
# 1. Run simulation
cd /Users/bwv/Desktop/network-observability-llm
python scripts/run_demo.py

# 2. Start web UI
python -m http.server 8000
open http://localhost:8000/index.html

# 3. Load RAG data
python scripts/load_data.py

# 4. Full system (needs OpenAI key)
python main.py
```

---

## GitHub Repository

https://github.com/b-w-v/network-observability-llm

---

## Key Metrics to Mention

| Metric | Target |
|--------|--------|
| Diagnostic Accuracy | >90% |
| Retrieval Precision | >85% |
| Response Time | <30 seconds |
| Hallucination Rate | <5% |
