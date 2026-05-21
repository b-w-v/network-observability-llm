"""Tests for RAG components"""
import pytest
import asyncio
from pathlib import Path

from src.rag import GraphRAG, VectorRAG, HybridRAG


@pytest.fixture
def sample_topology():
    return {
        "devices": {
            "router1": {
                "hostname": "router1",
                "ip": "10.0.0.1",
                "platform": "cisco_ios",
                "device_type": "router",
                "role": "core",
            },
            "switch1": {
                "hostname": "switch1",
                "ip": "10.0.0.10",
                "platform": "cisco_ios",
                "device_type": "switch",
                "role": "distribution",
            },
        },
        "topology": {
            "links": [
                {
                    "source": "router1",
                    "source_interface": "Gi0/0",
                    "target": "switch1",
                    "target_interface": "Gi0/1",
                    "link_type": "trunk",
                },
            ],
        },
    }


class TestGraphRAG:
    def test_load_topology(self, sample_topology):
        graph_rag = GraphRAG()
        graph_rag.load_topology(sample_topology)
        
        stats = graph_rag.get_graph_stats()
        assert stats["devices"] == 2
    
    def test_add_acls(self, sample_topology):
        graph_rag = GraphRAG()
        graph_rag.load_topology(sample_topology)
        
        acls = [
            {
                "name": "TEST_ACL",
                "rules": [{"action": "permit", "protocol": "tcp"}],
            }
        ]
        graph_rag.add_acl_rules("router1", acls)
        
        stats = graph_rag.get_graph_stats()
        assert stats["acls"] == 1
    
    @pytest.mark.asyncio
    async def test_get_topology_context(self, sample_topology):
        graph_rag = GraphRAG()
        graph_rag.load_topology(sample_topology)
        
        context = await graph_rag.get_topology_context(["router1"])
        
        assert len(context["devices"]) >= 1
        assert context["devices"][0]["hostname"] == "router1"


class TestVectorRAG:
    def test_add_document(self, tmp_path):
        vector_rag = VectorRAG({
            "persist_directory": str(tmp_path / "chroma"),
            "collection_name": "test",
        })
        
        doc_id = vector_rag.add_document(
            content="Test document content",
            metadata={"type": "test"},
        )
        
        assert doc_id is not None
        assert vector_rag.get_stats()["total_documents"] > 0
    
    def test_add_runbook(self, tmp_path):
        vector_rag = VectorRAG({
            "persist_directory": str(tmp_path / "chroma"),
            "collection_name": "test",
        })
        
        runbook = {
            "id": "rb1",
            "title": "Interface Troubleshooting",
            "problem": "Interface is down",
            "resolution": "Check cable and run no shutdown",
        }
        
        doc_id = vector_rag.add_runbook(runbook)
        assert doc_id == "rb1"
    
    @pytest.mark.asyncio
    async def test_retrieve(self, tmp_path):
        vector_rag = VectorRAG({
            "persist_directory": str(tmp_path / "chroma"),
            "collection_name": "test",
        })
        
        vector_rag.add_document(
            content="BGP neighbor is down. Check the peer configuration.",
            metadata={"type": "runbook", "title": "BGP Troubleshooting"},
        )
        
        docs = await vector_rag.retrieve("BGP session flapping", top_k=1)
        
        assert len(docs) > 0
        assert "BGP" in docs[0]["content"]


class TestHybridRAG:
    @pytest.mark.asyncio
    async def test_hybrid_retrieval(self, sample_topology, tmp_path):
        config = {
            "vector": {
                "persist_directory": str(tmp_path / "chroma"),
                "collection_name": "test",
            }
        }
        
        hybrid_rag = HybridRAG(config)
        hybrid_rag.graph_rag.load_topology(sample_topology)
        hybrid_rag.vector_rag.add_document(
            content="Router troubleshooting guide",
            metadata={"type": "runbook", "title": "Router Guide"},
        )
        
        result = await hybrid_rag.retrieve(
            query="router1 interface status",
            entities={"devices": ["router1"]},
            retrieval_mode="hybrid",
        )
        
        assert "graph_context" in result
        assert "vector_context" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
