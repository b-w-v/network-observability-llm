"""Graph RAG for Network Topology Knowledge"""
import logging
from typing import Any, Optional

import networkx as nx


class GraphRAG:
    """
    Graph RAG implementation for network topology.
    Uses NetworkX for local testing, can be switched to Neo4j for production.
    """
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.logger = logging.getLogger("graph_rag")
        self.graph = nx.DiGraph()
        self.device_index = {}
        self.interface_index = {}
        
    def load_topology(self, topology_data: dict) -> None:
        """Load network topology into the graph"""
        self.logger.info("Loading network topology into graph")
        
        for device_id, device_info in topology_data.get("devices", {}).items():
            self.graph.add_node(
                device_id,
                node_type="device",
                hostname=device_info.get("hostname"),
                ip=device_info.get("ip"),
                platform=device_info.get("platform"),
                device_type=device_info.get("device_type"),
                role=device_info.get("role"),
            )
            self.device_index[device_id] = device_info
            
            for interface_name, interface_info in device_info.get("interfaces", {}).items():
                interface_id = f"{device_id}:{interface_name}"
                self.graph.add_node(
                    interface_id,
                    node_type="interface",
                    name=interface_name,
                    device=device_id,
                    **interface_info,
                )
                self.interface_index[interface_id] = interface_info
                
                self.graph.add_edge(
                    device_id,
                    interface_id,
                    relation="has_interface",
                )
        
        for link in topology_data.get("topology", {}).get("links", []):
            source_if = f"{link['source']}:{link['source_interface']}"
            target_if = f"{link['target']}:{link['target_interface']}"
            
            self.graph.add_edge(
                source_if,
                target_if,
                relation="connected_to",
                link_type=link.get("link_type"),
            )
            self.graph.add_edge(
                target_if,
                source_if,
                relation="connected_to",
                link_type=link.get("link_type"),
            )
    
    def add_acl_rules(self, device_id: str, acl_data: list) -> None:
        """Add ACL rules to the graph"""
        for acl in acl_data:
            acl_id = f"{device_id}:acl:{acl['name']}"
            self.graph.add_node(
                acl_id,
                node_type="acl",
                name=acl["name"],
                device=device_id,
                rules=acl.get("rules", []),
            )
            self.graph.add_edge(
                device_id,
                acl_id,
                relation="has_acl",
            )
            
            if acl.get("applied_to"):
                for interface in acl["applied_to"]:
                    interface_id = f"{device_id}:{interface}"
                    if self.graph.has_node(interface_id):
                        self.graph.add_edge(
                            acl_id,
                            interface_id,
                            relation="applied_to",
                            direction=acl.get("direction", "inbound"),
                        )
    
    def add_routes(self, device_id: str, routes: list) -> None:
        """Add routing information to the graph"""
        for route in routes:
            route_id = f"{device_id}:route:{route['prefix']}"
            self.graph.add_node(
                route_id,
                node_type="route",
                device=device_id,
                prefix=route["prefix"],
                next_hop=route.get("next_hop"),
                protocol=route.get("protocol"),
                metric=route.get("metric"),
            )
            self.graph.add_edge(
                device_id,
                route_id,
                relation="has_route",
            )
    
    async def get_topology_context(self, devices: list[str]) -> dict:
        """Get topology context for specified devices"""
        context = {
            "devices": [],
            "interfaces": [],
            "connections": [],
            "acls": [],
            "routes": [],
        }
        
        for device in devices:
            matching = [n for n in self.graph.nodes() 
                       if device.lower() in n.lower() and 
                       self.graph.nodes[n].get("node_type") == "device"]
            
            for device_id in matching:
                node_data = self.graph.nodes[device_id]
                context["devices"].append({
                    "id": device_id,
                    **node_data,
                })
                
                for neighbor in self.graph.neighbors(device_id):
                    neighbor_data = self.graph.nodes[neighbor]
                    edge_data = self.graph.edges[device_id, neighbor]
                    
                    if neighbor_data.get("node_type") == "interface":
                        context["interfaces"].append({
                            "id": neighbor,
                            **neighbor_data,
                        })
                        
                        for next_neighbor in self.graph.neighbors(neighbor):
                            next_data = self.graph.nodes[next_neighbor]
                            if next_data.get("node_type") == "interface":
                                context["connections"].append({
                                    "source": neighbor,
                                    "target": next_neighbor,
                                    "link_type": self.graph.edges[neighbor, next_neighbor].get("link_type"),
                                })
                    
                    elif neighbor_data.get("node_type") == "acl":
                        context["acls"].append({
                            "id": neighbor,
                            **neighbor_data,
                        })
                    
                    elif neighbor_data.get("node_type") == "route":
                        context["routes"].append({
                            "id": neighbor,
                            **neighbor_data,
                        })
        
        return context
    
    async def find_path(self, source: str, target: str) -> list[dict]:
        """Find network path between two devices"""
        source_nodes = [n for n in self.graph.nodes() 
                       if source.lower() in n.lower() and 
                       self.graph.nodes[n].get("node_type") == "device"]
        target_nodes = [n for n in self.graph.nodes() 
                       if target.lower() in n.lower() and 
                       self.graph.nodes[n].get("node_type") == "device"]
        
        if not source_nodes or not target_nodes:
            return []
        
        try:
            path = nx.shortest_path(
                self.graph,
                source_nodes[0],
                target_nodes[0],
            )
            
            result = []
            for node in path:
                node_data = self.graph.nodes[node]
                result.append({
                    "node": node,
                    "type": node_data.get("node_type"),
                    "details": dict(node_data),
                })
            return result
            
        except nx.NetworkXNoPath:
            return []
    
    async def get_affected_devices(self, device_id: str, depth: int = 2) -> list[str]:
        """Get devices that might be affected by an issue on the given device"""
        affected = set()
        
        subgraph = nx.ego_graph(self.graph, device_id, radius=depth)
        
        for node in subgraph.nodes():
            if self.graph.nodes[node].get("node_type") == "device":
                affected.add(node)
        
        return list(affected)
    
    async def get_acl_chain(self, source: str, target: str) -> list[dict]:
        """Get all ACLs in the path between source and target"""
        path = await self.find_path(source, target)
        acl_chain = []
        
        for hop in path:
            if hop["type"] == "interface":
                interface_id = hop["node"]
                
                for predecessor in self.graph.predecessors(interface_id):
                    pred_data = self.graph.nodes[predecessor]
                    if pred_data.get("node_type") == "acl":
                        edge_data = self.graph.edges[predecessor, interface_id]
                        acl_chain.append({
                            "acl_id": predecessor,
                            "acl_name": pred_data.get("name"),
                            "device": pred_data.get("device"),
                            "direction": edge_data.get("direction"),
                            "rules": pred_data.get("rules", []),
                        })
        
        return acl_chain
    
    def query_cypher(self, query: str) -> list[dict]:
        """
        Execute a Cypher-like query (simplified for NetworkX).
        For production, use actual Neo4j Cypher.
        """
        results = []
        
        if "MATCH (d:device)" in query.lower():
            for node in self.graph.nodes():
                if self.graph.nodes[node].get("node_type") == "device":
                    results.append(dict(self.graph.nodes[node]))
        
        return results
    
    def get_graph_stats(self) -> dict:
        """Get statistics about the graph"""
        device_count = sum(1 for n in self.graph.nodes() 
                         if self.graph.nodes[n].get("node_type") == "device")
        interface_count = sum(1 for n in self.graph.nodes() 
                             if self.graph.nodes[n].get("node_type") == "interface")
        acl_count = sum(1 for n in self.graph.nodes() 
                       if self.graph.nodes[n].get("node_type") == "acl")
        
        return {
            "total_nodes": self.graph.number_of_nodes(),
            "total_edges": self.graph.number_of_edges(),
            "devices": device_count,
            "interfaces": interface_count,
            "acls": acl_count,
        }
