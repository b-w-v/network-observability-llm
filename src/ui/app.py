"""FastAPI Web Application for Network Observability"""
import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ..agents import AgentOrchestrator
from ..rag import HybridRAG
from ..network import NetworkSimulator
from ..mcp_tools import MCPServer
from ..telemetry import TelemetryCollector


class QueryRequest(BaseModel):
    query: str
    session_id: str = "default"


class ApprovalRequest(BaseModel):
    approval_id: int
    approved: bool


class App:
    """Main application wrapper"""
    
    def __init__(self):
        self.logger = logging.getLogger("app")
        self.orchestrator: AgentOrchestrator = None
        self.hybrid_rag: HybridRAG = None
        self.simulator: NetworkSimulator = None
        self.mcp_server: MCPServer = None
        self.telemetry: TelemetryCollector = None
        self.websocket_manager = WebSocketManager()
        
    async def initialize(self, config: dict) -> None:
        """Initialize all components"""
        self.logger.info("Initializing application...")
        
        import yaml
        devices_config = {}
        devices_path = Path(config.get("devices_config", "config/devices.yaml"))
        if devices_path.exists():
            with open(devices_path) as f:
                devices_config = yaml.safe_load(f)
        
        self.simulator = NetworkSimulator(devices_config)
        
        self.hybrid_rag = HybridRAG(config.get("rag", {}))
        self.hybrid_rag.load_data(devices_config, config.get("runbooks_dir"))
        
        self.mcp_server = MCPServer(
            simulator=self.simulator,
            graph_rag=self.hybrid_rag.graph_rag,
        )
        
        tools = {
            "control": [],
            "status": self.mcp_server.get_tools_for_agent("status"),
            "diagnostic": self.mcp_server.get_tools_for_agent("diagnostic"),
            "remediation": self.mcp_server.get_tools_for_agent("remediation"),
        }
        
        from openai import AsyncOpenAI
        llm_client = AsyncOpenAI()
        
        self.orchestrator = AgentOrchestrator(
            llm_client=llm_client,
            graph_rag=self.hybrid_rag.graph_rag,
            vector_rag=self.hybrid_rag.vector_rag,
            tools=tools,
        )
        
        self.telemetry = TelemetryCollector(config.get("telemetry", {}))
        await self.telemetry.start()
        
        self.logger.info("Application initialized successfully")
    
    async def shutdown(self) -> None:
        """Shutdown all components"""
        if self.telemetry:
            await self.telemetry.stop()
        self.logger.info("Application shutdown complete")


app_instance = App()


def create_app(config: dict = None) -> FastAPI:
    """Create and configure the FastAPI application"""
    
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await app_instance.initialize(config or {})
        yield
        await app_instance.shutdown()
    
    app = FastAPI(
        title="Network Observability LLM",
        description="LLM-powered network troubleshooting and observability",
        version="0.1.0",
        lifespan=lifespan,
    )
    
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    @app.get("/", response_class=HTMLResponse)
    async def root():
        """Serve the main chat interface"""
        return get_chat_html()
    
    @app.post("/api/query")
    async def query(request: QueryRequest):
        """Process a natural language query"""
        if not app_instance.orchestrator:
            raise HTTPException(status_code=503, detail="Service not initialized")
        
        try:
            response = await app_instance.orchestrator.process_query(request.query)
            return {
                "success": response.success,
                "message": response.message,
                "agent": response.agent_type.value,
                "confidence": response.confidence,
                "data": response.data,
            }
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.post("/api/approve")
    async def approve_change(request: ApprovalRequest):
        """Approve or reject a pending change"""
        if not app_instance.orchestrator:
            raise HTTPException(status_code=503, detail="Service not initialized")
        
        try:
            response = await app_instance.orchestrator.handle_approval(
                request.approval_id,
                request.approved,
            )
            return {
                "success": response.success,
                "message": response.message,
            }
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.get("/api/tools")
    async def list_tools():
        """List available MCP tools"""
        if not app_instance.mcp_server:
            raise HTTPException(status_code=503, detail="Service not initialized")
        
        return {"tools": app_instance.mcp_server.list_tools()}
    
    @app.post("/api/tools/{tool_name}")
    async def call_tool(tool_name: str, arguments: dict):
        """Call an MCP tool directly"""
        if not app_instance.mcp_server:
            raise HTTPException(status_code=503, detail="Service not initialized")
        
        return await app_instance.mcp_server.call_tool(tool_name, arguments)
    
    @app.get("/api/devices")
    async def list_devices():
        """List all network devices"""
        if not app_instance.simulator:
            raise HTTPException(status_code=503, detail="Service not initialized")
        
        return {"devices": list(app_instance.simulator.device_state.keys())}
    
    @app.get("/api/telemetry/summary")
    async def telemetry_summary():
        """Get telemetry event summary"""
        if not app_instance.telemetry:
            raise HTTPException(status_code=503, detail="Service not initialized")
        
        return app_instance.telemetry.get_event_summary()
    
    @app.get("/api/telemetry/events")
    async def telemetry_events(
        count: int = 50,
        device: str = None,
        severity: str = None,
    ):
        """Get recent telemetry events"""
        if not app_instance.telemetry:
            raise HTTPException(status_code=503, detail="Service not initialized")
        
        events = app_instance.telemetry.get_recent_events(
            count=count,
            device=device,
            severity=severity,
        )
        
        return {
            "events": [
                {
                    "timestamp": e.timestamp.isoformat(),
                    "severity": e.severity,
                    "device": e.device,
                    "message": e.message,
                    "source_type": e.source_type,
                }
                for e in events
            ]
        }
    
    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket):
        """WebSocket endpoint for real-time chat"""
        await app_instance.websocket_manager.connect(websocket)
        try:
            while True:
                data = await websocket.receive_json()
                
                if data.get("type") == "query":
                    response = await app_instance.orchestrator.process_query(
                        data.get("query", "")
                    )
                    await websocket.send_json({
                        "type": "response",
                        "success": response.success,
                        "message": response.message,
                        "agent": response.agent_type.value,
                        "confidence": response.confidence,
                    })
                    
        except WebSocketDisconnect:
            app_instance.websocket_manager.disconnect(websocket)
    
    @app.post("/api/inject-fault")
    async def inject_fault(device: str, fault_type: str):
        """Inject a fault for testing (simulation only)"""
        if not app_instance.simulator:
            raise HTTPException(status_code=503, detail="Service not initialized")
        
        success = app_instance.simulator.inject_fault(device, fault_type)
        return {"success": success, "device": device, "fault_type": fault_type}
    
    return app


class WebSocketManager:
    """Manages WebSocket connections for real-time updates"""
    
    def __init__(self):
        self.active_connections: list[WebSocket] = []
        
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        
    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
        
    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            await connection.send_json(message)


def get_chat_html() -> str:
    """Return the chat interface HTML"""
    return """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Network Observability - LLM Assistant</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
    <style>
        .chat-container { height: calc(100vh - 200px); }
        .message-user { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }
        .message-assistant { background: #1e293b; }
        pre { background: #0f172a; padding: 1rem; border-radius: 0.5rem; overflow-x: auto; }
        code { font-family: 'Monaco', 'Menlo', monospace; }
    </style>
</head>
<body class="bg-gray-900 text-white">
    <div class="container mx-auto px-4 py-6 max-w-4xl">
        <header class="mb-6">
            <h1 class="text-3xl font-bold text-transparent bg-clip-text bg-gradient-to-r from-blue-400 to-purple-500">
                Network Observability Assistant
            </h1>
            <p class="text-gray-400 mt-2">Ask questions about your network, diagnose issues, or request changes</p>
        </header>
        
        <div class="flex gap-4 mb-4">
            <button onclick="showDevices()" class="px-4 py-2 bg-gray-700 hover:bg-gray-600 rounded-lg text-sm">
                View Devices
            </button>
            <button onclick="showTelemetry()" class="px-4 py-2 bg-gray-700 hover:bg-gray-600 rounded-lg text-sm">
                Telemetry Events
            </button>
            <button onclick="showTools()" class="px-4 py-2 bg-gray-700 hover:bg-gray-600 rounded-lg text-sm">
                Available Tools
            </button>
        </div>
        
        <div id="chat-container" class="chat-container overflow-y-auto bg-gray-800 rounded-lg p-4 mb-4 space-y-4">
            <div class="message-assistant p-4 rounded-lg">
                <div class="text-xs text-gray-400 mb-2">System</div>
                <div>Welcome! I can help you with:
                    <ul class="list-disc list-inside mt-2 text-gray-300">
                        <li>Check device and interface status</li>
                        <li>Diagnose connectivity or routing issues</li>
                        <li>Analyze ACL rules and traffic flow</li>
                        <li>Execute configuration changes (with approval)</li>
                    </ul>
                    <p class="mt-2 text-gray-400">Try: "Is core-rtr-01 up?" or "Why can't I reach 10.0.1.0/24?"</p>
                </div>
            </div>
        </div>
        
        <form id="chat-form" class="flex gap-2">
            <input 
                type="text" 
                id="query-input" 
                placeholder="Ask about your network..."
                class="flex-1 bg-gray-700 text-white px-4 py-3 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
            <button 
                type="submit"
                class="px-6 py-3 bg-blue-600 hover:bg-blue-700 rounded-lg font-medium transition-colors"
            >
                Send
            </button>
        </form>
        
        <div id="modal" class="hidden fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
            <div class="bg-gray-800 rounded-lg p-6 max-w-2xl w-full mx-4 max-h-[80vh] overflow-y-auto">
                <div class="flex justify-between items-center mb-4">
                    <h2 id="modal-title" class="text-xl font-bold"></h2>
                    <button onclick="closeModal()" class="text-gray-400 hover:text-white">✕</button>
                </div>
                <div id="modal-content"></div>
            </div>
        </div>
    </div>
    
    <script>
        const chatContainer = document.getElementById('chat-container');
        const chatForm = document.getElementById('chat-form');
        const queryInput = document.getElementById('query-input');
        
        chatForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const query = queryInput.value.trim();
            if (!query) return;
            
            addMessage('user', query);
            queryInput.value = '';
            
            const loadingId = addMessage('assistant', '<div class="animate-pulse">Thinking...</div>');
            
            try {
                const response = await fetch('/api/query', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ query })
                });
                
                const data = await response.json();
                updateMessage(loadingId, formatResponse(data));
            } catch (error) {
                updateMessage(loadingId, `<div class="text-red-400">Error: ${error.message}</div>`);
            }
        });
        
        function addMessage(type, content) {
            const id = 'msg-' + Date.now();
            const div = document.createElement('div');
            div.id = id;
            div.className = type === 'user' ? 'message-user p-4 rounded-lg ml-8' : 'message-assistant p-4 rounded-lg mr-8';
            div.innerHTML = `
                <div class="text-xs text-gray-400 mb-2">${type === 'user' ? 'You' : 'Assistant'}</div>
                <div class="prose prose-invert max-w-none">${content}</div>
            `;
            chatContainer.appendChild(div);
            chatContainer.scrollTop = chatContainer.scrollHeight;
            return id;
        }
        
        function updateMessage(id, content) {
            const div = document.getElementById(id);
            if (div) {
                div.querySelector('.prose').innerHTML = content;
                chatContainer.scrollTop = chatContainer.scrollHeight;
            }
        }
        
        function formatResponse(data) {
            let html = marked.parse(data.message || 'No response');
            
            if (data.agent) {
                html += `<div class="mt-2 text-xs text-gray-500">Agent: ${data.agent} | Confidence: ${(data.confidence * 100).toFixed(0)}%</div>`;
            }
            
            return html;
        }
        
        async function showDevices() {
            const response = await fetch('/api/devices');
            const data = await response.json();
            
            const content = `
                <ul class="space-y-2">
                    ${data.devices.map(d => `<li class="p-2 bg-gray-700 rounded">${d}</li>`).join('')}
                </ul>
            `;
            showModal('Network Devices', content);
        }
        
        async function showTelemetry() {
            const response = await fetch('/api/telemetry/events?count=20');
            const data = await response.json();
            
            const content = `
                <div class="space-y-2">
                    ${data.events.map(e => `
                        <div class="p-2 bg-gray-700 rounded text-sm">
                            <span class="text-${getSeverityColor(e.severity)}-400">[${e.severity}]</span>
                            <span class="text-gray-400">${e.device || 'unknown'}</span>:
                            ${e.message}
                        </div>
                    `).join('')}
                </div>
            `;
            showModal('Recent Telemetry Events', content);
        }
        
        async function showTools() {
            const response = await fetch('/api/tools');
            const data = await response.json();
            
            const content = `
                <div class="space-y-3">
                    ${data.tools.map(t => `
                        <div class="p-3 bg-gray-700 rounded">
                            <div class="font-medium text-blue-400">${t.name}</div>
                            <div class="text-sm text-gray-400">${t.description}</div>
                        </div>
                    `).join('')}
                </div>
            `;
            showModal('Available Tools', content);
        }
        
        function getSeverityColor(severity) {
            const colors = {
                'CRITICAL': 'red',
                'ERROR': 'red',
                'WARNING': 'yellow',
                'INFO': 'blue',
                'DEBUG': 'gray'
            };
            return colors[severity] || 'gray';
        }
        
        function showModal(title, content) {
            document.getElementById('modal-title').textContent = title;
            document.getElementById('modal-content').innerHTML = content;
            document.getElementById('modal').classList.remove('hidden');
        }
        
        function closeModal() {
            document.getElementById('modal').classList.add('hidden');
        }
    </script>
</body>
</html>
"""
