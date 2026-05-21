"""Hybrid RAG - Combines Graph RAG and Vector RAG"""
import logging
from typing import Any, Optional

from .graph_rag import GraphRAG
from .vector_rag import VectorRAG


class HybridRAG:
    """
    Hybrid RAG system that combines:
    - Graph RAG for structured topology and relationship queries
    - Vector RAG for unstructured runbooks and documentation
    
    The hybrid approach:
    1. First identifies relevant network segments via graph traversal
    2. Then retrieves specific documentation for those segments
    3. Combines both for comprehensive context
    """
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.logger = logging.getLogger("hybrid_rag")
        
        self.graph_rag = GraphRAG(config.get("graph", {}))
        self.vector_rag = VectorRAG(config.get("vector", {}))
        
    async def retrieve(
        self,
        query: str,
        entities: dict = None,
        retrieval_mode: str = "hybrid",
    ) -> dict:
        """
        Retrieve context using hybrid approach.
        
        Args:
            query: The user's query
            entities: Extracted entities (devices, interfaces, etc.)
            retrieval_mode: "graph", "vector", or "hybrid"
        
        Returns:
            Combined context from both RAG systems
        """
        result = {
            "graph_context": {},
            "vector_context": [],
            "combined_summary": "",
        }
        
        entities = entities or {}
        devices = entities.get("devices", [])
        
        if retrieval_mode in ["graph", "hybrid"] and devices:
            result["graph_context"] = await self._graph_retrieval(query, entities)
        
        if retrieval_mode in ["vector", "hybrid"]:
            result["vector_context"] = await self._vector_retrieval(
                query,
                entities,
                result.get("graph_context", {}),
            )
        
        result["combined_summary"] = self._create_summary(result)
        
        return result
    
    async def _graph_retrieval(self, query: str, entities: dict) -> dict:
        """Retrieve context from Graph RAG"""
        context = {}
        devices = entities.get("devices", [])
        
        context["topology"] = await self.graph_rag.get_topology_context(devices)
        
        if len(devices) >= 2:
            context["path"] = await self.graph_rag.find_path(
                devices[0],
                devices[1],
            )
            context["acl_chain"] = await self.graph_rag.get_acl_chain(
                devices[0],
                devices[1],
            )
        
        if devices:
            context["affected_devices"] = await self.graph_rag.get_affected_devices(
                devices[0],
                depth=2,
            )
        
        return context
    
    async def _vector_retrieval(
        self,
        query: str,
        entities: dict,
        graph_context: dict,
    ) -> list[dict]:
        """Retrieve context from Vector RAG, enhanced with graph context"""
        enhanced_query = query
        
        if graph_context.get("topology", {}).get("devices"):
            device_roles = [
                d.get("role", "")
                for d in graph_context["topology"]["devices"]
            ]
            enhanced_query += f" (devices: {', '.join(device_roles)})"
        
        runbooks = await self.vector_rag.retrieve(
            query=enhanced_query,
            top_k=3,
            filters={"type": "runbook"},
        )
        
        incidents = await self.vector_rag.search_similar_incidents(
            description=query,
            top_k=2,
        )
        
        all_docs = runbooks + incidents
        all_docs.sort(key=lambda x: x.get("score", 0), reverse=True)
        
        return all_docs[:5]
    
    def _create_summary(self, result: dict) -> str:
        """Create a combined summary of retrieved context"""
        summary_parts = []
        
        graph_ctx = result.get("graph_context", {})
        if graph_ctx.get("topology", {}).get("devices"):
            device_count = len(graph_ctx["topology"]["devices"])
            summary_parts.append(f"Found {device_count} relevant devices in topology")
        
        if graph_ctx.get("path"):
            hop_count = len(graph_ctx["path"])
            summary_parts.append(f"Network path has {hop_count} hops")
        
        if graph_ctx.get("acl_chain"):
            acl_count = len(graph_ctx["acl_chain"])
            summary_parts.append(f"{acl_count} ACLs in path")
        
        vector_ctx = result.get("vector_context", [])
        if vector_ctx:
            runbook_count = sum(1 for d in vector_ctx if d.get("type") == "runbook")
            incident_count = sum(1 for d in vector_ctx if d.get("type") == "incident")
            if runbook_count:
                summary_parts.append(f"{runbook_count} relevant runbooks")
            if incident_count:
                summary_parts.append(f"{incident_count} similar past incidents")
        
        return "; ".join(summary_parts) if summary_parts else "No context retrieved"
    
    async def answer_topology_question(self, question: str) -> dict:
        """Answer a question specifically about network topology"""
        entities = self._extract_topology_entities(question)
        return await self.graph_rag.get_topology_context(entities.get("devices", []))
    
    async def find_similar_issue(self, description: str) -> list[dict]:
        """Find similar past issues"""
        return await self.vector_rag.search_similar_incidents(description)
    
    async def get_troubleshooting_guide(
        self,
        problem: str,
        affected_devices: list[str] = None,
    ) -> dict:
        """Get comprehensive troubleshooting guide"""
        result = {
            "topology_context": {},
            "runbooks": [],
            "past_incidents": [],
        }
        
        if affected_devices:
            result["topology_context"] = await self.graph_rag.get_topology_context(
                affected_devices
            )
        
        result["runbooks"] = await self.vector_rag.get_runbook(problem)
        
        result["past_incidents"] = await self.vector_rag.search_similar_incidents(
            problem,
            top_k=3,
        )
        
        return result
    
    def _extract_topology_entities(self, text: str) -> dict:
        """Simple entity extraction for topology queries"""
        entities = {"devices": [], "interfaces": []}
        
        import re
        
        device_patterns = [
            r"(?:router|switch|firewall|device)\s+(\S+)",
            r"(core-\S+|dist-\S+|access-\S+|fw-\S+)",
        ]
        for pattern in device_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            entities["devices"].extend(matches)
        
        interface_patterns = [
            r"(Gi\S+|Eth\S+|Fa\S+|Te\S+)",
            r"(GigabitEthernet\S+|Ethernet\S+|FastEthernet\S+)",
        ]
        for pattern in interface_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            entities["interfaces"].extend(matches)
        
        return entities
    
    def load_data(self, topology_data: dict, runbooks_dir: str = None) -> None:
        """Load topology and runbook data"""
        self.graph_rag.load_topology(topology_data)
        self.logger.info(f"Graph stats: {self.graph_rag.get_graph_stats()}")
        
        if runbooks_dir:
            from pathlib import Path
            self.vector_rag.load_runbooks_from_directory(Path(runbooks_dir))
            self.logger.info(f"Vector stats: {self.vector_rag.get_stats()}")
    
    def get_stats(self) -> dict:
        """Get combined statistics"""
        return {
            "graph": self.graph_rag.get_graph_stats(),
            "vector": self.vector_rag.get_stats(),
        }
