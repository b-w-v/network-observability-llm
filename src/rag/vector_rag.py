"""Vector RAG for Runbooks and Documentation"""
import logging
from pathlib import Path
from typing import Any, Optional

import chromadb
from chromadb.config import Settings


class VectorRAG:
    """
    Vector RAG implementation for runbooks, past incidents, and KB articles.
    Uses ChromaDB for local vector storage.
    """
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.logger = logging.getLogger("vector_rag")
        
        persist_dir = self.config.get("persist_directory", "./data/chroma_db")
        self.client = chromadb.PersistentClient(
            path=persist_dir,
            settings=Settings(anonymized_telemetry=False),
        )
        
        self.collection_name = self.config.get("collection_name", "network_runbooks")
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        
        self.chunk_size = self.config.get("chunk_size", 1000)
        self.chunk_overlap = self.config.get("chunk_overlap", 200)
        
    def add_document(
        self,
        content: str,
        metadata: dict,
        doc_id: Optional[str] = None,
    ) -> str:
        """Add a single document to the collection"""
        chunks = self._chunk_text(content)
        
        doc_id = doc_id or f"doc_{self.collection.count()}"
        
        for i, chunk in enumerate(chunks):
            chunk_id = f"{doc_id}_chunk_{i}"
            chunk_metadata = {
                **metadata,
                "chunk_index": i,
                "total_chunks": len(chunks),
                "doc_id": doc_id,
            }
            
            self.collection.add(
                ids=[chunk_id],
                documents=[chunk],
                metadatas=[chunk_metadata],
            )
        
        self.logger.info(f"Added document {doc_id} with {len(chunks)} chunks")
        return doc_id
    
    def add_runbook(self, runbook: dict) -> str:
        """Add a runbook document"""
        content = f"""
# {runbook['title']}

## Problem Description
{runbook.get('problem', '')}

## Symptoms
{runbook.get('symptoms', '')}

## Root Cause
{runbook.get('root_cause', '')}

## Resolution Steps
{runbook.get('resolution', '')}

## Prevention
{runbook.get('prevention', '')}
"""
        
        metadata = {
            "type": "runbook",
            "title": runbook["title"],
            "category": runbook.get("category", "general"),
            "severity": runbook.get("severity", "medium"),
            "devices": ",".join(runbook.get("devices", [])),
            "protocols": ",".join(runbook.get("protocols", [])),
        }
        
        return self.add_document(content, metadata, runbook.get("id"))
    
    def add_incident(self, incident: dict) -> str:
        """Add a past incident for learning"""
        content = f"""
# Incident: {incident['title']}

## Summary
{incident.get('summary', '')}

## Timeline
{incident.get('timeline', '')}

## Investigation
{incident.get('investigation', '')}

## Root Cause
{incident.get('root_cause', '')}

## Resolution
{incident.get('resolution', '')}

## Lessons Learned
{incident.get('lessons', '')}
"""
        
        metadata = {
            "type": "incident",
            "title": incident["title"],
            "date": incident.get("date", ""),
            "severity": incident.get("severity", "medium"),
            "affected_devices": ",".join(incident.get("affected_devices", [])),
            "root_cause_category": incident.get("root_cause_category", "unknown"),
        }
        
        return self.add_document(content, metadata, incident.get("id"))
    
    async def retrieve(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[dict] = None,
    ) -> list[dict]:
        """Retrieve relevant documents for a query"""
        where_filter = None
        if filters:
            where_clauses = []
            if filters.get("type"):
                where_clauses.append({"type": filters["type"]})
            if filters.get("severity"):
                where_clauses.append({"severity": filters["severity"]})
            
            if len(where_clauses) == 1:
                where_filter = where_clauses[0]
            elif len(where_clauses) > 1:
                where_filter = {"$and": where_clauses}
        
        results = self.collection.query(
            query_texts=[query],
            n_results=top_k,
            where=where_filter,
        )
        
        documents = []
        if results["documents"] and results["documents"][0]:
            for i, doc in enumerate(results["documents"][0]):
                metadata = results["metadatas"][0][i] if results["metadatas"] else {}
                distance = results["distances"][0][i] if results["distances"] else 0
                
                documents.append({
                    "content": doc,
                    "title": metadata.get("title", "Untitled"),
                    "type": metadata.get("type", "document"),
                    "score": 1 - distance,
                    "metadata": metadata,
                })
        
        return documents
    
    async def search_similar_incidents(
        self,
        description: str,
        top_k: int = 3,
    ) -> list[dict]:
        """Search for similar past incidents"""
        return await self.retrieve(
            query=description,
            top_k=top_k,
            filters={"type": "incident"},
        )
    
    async def get_runbook(
        self,
        problem_description: str,
        category: Optional[str] = None,
    ) -> list[dict]:
        """Get relevant runbooks for a problem"""
        filters = {"type": "runbook"}
        if category:
            filters["category"] = category
        
        return await self.retrieve(
            query=problem_description,
            top_k=3,
            filters=filters,
        )
    
    def _chunk_text(self, text: str) -> list[str]:
        """Split text into overlapping chunks"""
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + self.chunk_size
            
            if end < len(text):
                last_period = text.rfind(".", start, end)
                last_newline = text.rfind("\n", start, end)
                break_point = max(last_period, last_newline)
                
                if break_point > start:
                    end = break_point + 1
            
            chunks.append(text[start:end].strip())
            start = end - self.chunk_overlap
        
        return [c for c in chunks if c]
    
    def load_runbooks_from_directory(self, directory: Path) -> int:
        """Load all runbook files from a directory"""
        count = 0
        for file_path in directory.glob("*.md"):
            try:
                content = file_path.read_text()
                metadata = {
                    "type": "runbook",
                    "title": file_path.stem,
                    "source": str(file_path),
                }
                self.add_document(content, metadata, file_path.stem)
                count += 1
            except Exception as e:
                self.logger.error(f"Error loading {file_path}: {e}")
        
        self.logger.info(f"Loaded {count} runbooks from {directory}")
        return count
    
    def get_stats(self) -> dict:
        """Get collection statistics"""
        return {
            "collection_name": self.collection_name,
            "total_documents": self.collection.count(),
        }
