#!/usr/bin/env python3
"""
Load sample data into the RAG systems
Run this before starting the main application
"""
import asyncio
import json
import logging
from pathlib import Path

import yaml

from src.rag import GraphRAG, VectorRAG


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )


async def main():
    setup_logging()
    logger = logging.getLogger("data_loader")
    
    devices_path = Path("config/devices.yaml")
    if not devices_path.exists():
        logger.error(f"Devices config not found: {devices_path}")
        return
    
    with open(devices_path) as f:
        topology_data = yaml.safe_load(f)
    
    logger.info("Loading data into Graph RAG...")
    graph_rag = GraphRAG()
    graph_rag.load_topology(topology_data)
    
    for device_id in topology_data.get("devices", {}):
        sample_acls = [
            {
                "name": "INBOUND_FILTER",
                "rules": [
                    {"sequence": 10, "action": "permit", "protocol": "tcp", "port": "22"},
                    {"sequence": 20, "action": "permit", "protocol": "tcp", "port": "443"},
                    {"sequence": 100, "action": "deny", "protocol": "ip"},
                ],
                "applied_to": ["GigabitEthernet0/0"],
                "direction": "inbound",
            }
        ]
        graph_rag.add_acl_rules(device_id, sample_acls)
        
        sample_routes = [
            {"prefix": "0.0.0.0/0", "next_hop": "10.0.0.254", "protocol": "static"},
            {"prefix": "10.0.0.0/8", "next_hop": "connected", "protocol": "connected"},
        ]
        graph_rag.add_routes(device_id, sample_routes)
    
    logger.info(f"Graph RAG stats: {graph_rag.get_graph_stats()}")
    
    logger.info("Loading data into Vector RAG...")
    vector_rag = VectorRAG({
        "persist_directory": "./data/chroma_db",
        "collection_name": "network_runbooks",
    })
    
    runbooks_dir = Path("data/runbooks")
    if runbooks_dir.exists():
        count = vector_rag.load_runbooks_from_directory(runbooks_dir)
        logger.info(f"Loaded {count} runbooks")
    
    incidents_dir = Path("data/incidents")
    if incidents_dir.exists():
        for incident_file in incidents_dir.glob("*.json"):
            with open(incident_file) as f:
                incident = json.load(f)
            vector_rag.add_incident(incident)
            logger.info(f"Loaded incident: {incident.get('title')}")
    
    logger.info(f"Vector RAG stats: {vector_rag.get_stats()}")
    
    logger.info("Data loading complete!")
    
    logger.info("\nTesting retrieval...")
    
    test_query = "interface is down"
    docs = await vector_rag.retrieve(test_query, top_k=2)
    logger.info(f"Query: '{test_query}'")
    for doc in docs:
        logger.info(f"  - {doc['title']} (score: {doc['score']:.3f})")
    
    devices = list(topology_data.get("devices", {}).keys())[:2]
    context = await graph_rag.get_topology_context(devices)
    logger.info(f"Topology context for {devices}:")
    logger.info(f"  - Devices: {len(context.get('devices', []))}")
    logger.info(f"  - Interfaces: {len(context.get('interfaces', []))}")
    logger.info(f"  - ACLs: {len(context.get('acls', []))}")


if __name__ == "__main__":
    asyncio.run(main())
