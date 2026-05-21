"""Network Simulator for testing without real devices"""
import asyncio
import logging
import random
from datetime import datetime
from typing import Any, Optional


class NetworkSimulator:
    """
    Simulates network device responses for testing.
    Use this when real devices aren't available (e.g., before EVE-NG setup).
    """
    
    def __init__(self, topology_config: dict = None):
        self.logger = logging.getLogger("network_simulator")
        self.topology = topology_config or {}
        self.device_state = {}
        self._initialize_state()
    
    def _initialize_state(self) -> None:
        """Initialize simulated device state"""
        for device_id, device_info in self.topology.get("devices", {}).items():
            self.device_state[device_id] = {
                "hostname": device_info.get("hostname", device_id),
                "uptime": random.randint(1, 365) * 86400,
                "cpu_usage": random.randint(5, 40),
                "memory_usage": random.randint(30, 70),
                "interfaces": self._generate_interfaces(device_info),
                "routes": self._generate_routes(device_id),
                "acls": self._generate_acls(device_id),
            }
    
    def _generate_interfaces(self, device_info: dict) -> dict:
        """Generate simulated interface data"""
        interfaces = {}
        
        base_interfaces = [
            ("GigabitEthernet0/0", "10.0.0.1", "up", "up"),
            ("GigabitEthernet0/1", "10.0.1.1", "up", "up"),
            ("GigabitEthernet0/2", "unassigned", "down", "down"),
            ("Loopback0", device_info.get("ip", "192.168.1.1"), "up", "up"),
        ]
        
        for name, ip, status, protocol in base_interfaces:
            interfaces[name] = {
                "name": name,
                "ip_address": ip,
                "status": status,
                "protocol": protocol,
                "speed": "1000Mbps" if "Gigabit" in name else "N/A",
                "duplex": "full" if "Gigabit" in name else "N/A",
                "in_packets": random.randint(100000, 10000000),
                "out_packets": random.randint(100000, 10000000),
                "in_errors": random.randint(0, 10),
                "out_errors": random.randint(0, 5),
                "crc_errors": random.randint(0, 3),
            }
        
        return interfaces
    
    def _generate_routes(self, device_id: str) -> list:
        """Generate simulated routing table"""
        routes = [
            {"prefix": "0.0.0.0/0", "next_hop": "10.0.0.254", "protocol": "static", "metric": 1},
            {"prefix": "10.0.0.0/24", "next_hop": "directly connected", "protocol": "connected", "metric": 0},
            {"prefix": "10.0.1.0/24", "next_hop": "directly connected", "protocol": "connected", "metric": 0},
            {"prefix": "192.168.0.0/16", "next_hop": "10.0.0.2", "protocol": "ospf", "metric": 110},
            {"prefix": "172.16.0.0/12", "next_hop": "10.0.0.3", "protocol": "bgp", "metric": 20},
        ]
        return routes
    
    def _generate_acls(self, device_id: str) -> list:
        """Generate simulated ACLs"""
        acls = [
            {
                "name": "INBOUND_FILTER",
                "type": "extended",
                "rules": [
                    {"sequence": 10, "action": "permit", "protocol": "tcp", "source": "any", "dest": "10.0.0.0/24", "port": "22"},
                    {"sequence": 20, "action": "permit", "protocol": "tcp", "source": "any", "dest": "10.0.0.0/24", "port": "443"},
                    {"sequence": 30, "action": "deny", "protocol": "ip", "source": "any", "dest": "any"},
                ],
                "applied_to": ["GigabitEthernet0/0"],
                "direction": "inbound",
            },
            {
                "name": "OUTBOUND_FILTER",
                "type": "extended",
                "rules": [
                    {"sequence": 10, "action": "permit", "protocol": "ip", "source": "10.0.0.0/24", "dest": "any"},
                    {"sequence": 20, "action": "deny", "protocol": "ip", "source": "any", "dest": "any"},
                ],
                "applied_to": ["GigabitEthernet0/1"],
                "direction": "outbound",
            },
        ]
        return acls
    
    async def get_device_status(self, device_name: str) -> dict:
        """Get simulated device status"""
        await asyncio.sleep(0.1)
        
        device_id = self._resolve_device(device_name)
        if not device_id:
            return {"error": f"Device not found: {device_name}"}
        
        state = self.device_state.get(device_id, {})
        
        return {
            "device": device_id,
            "hostname": state.get("hostname", device_id),
            "status": "online",
            "uptime_seconds": state.get("uptime", 0),
            "uptime_human": self._format_uptime(state.get("uptime", 0)),
            "cpu_usage": state.get("cpu_usage", 0),
            "memory_usage": state.get("memory_usage", 0),
            "platform": self.topology.get("devices", {}).get(device_id, {}).get("platform", "cisco_ios"),
            "timestamp": datetime.now().isoformat(),
        }
    
    async def get_interfaces(self, device_name: str) -> list[dict]:
        """Get simulated interface status"""
        await asyncio.sleep(0.1)
        
        device_id = self._resolve_device(device_name)
        if not device_id:
            return []
        
        state = self.device_state.get(device_id, {})
        interfaces = state.get("interfaces", {})
        
        return [
            {
                "interface": name,
                "ip_address": info["ip_address"],
                "status": info["status"],
                "protocol": info["protocol"],
                "speed": info.get("speed"),
                "in_packets": info.get("in_packets"),
                "out_packets": info.get("out_packets"),
                "errors": info.get("in_errors", 0) + info.get("out_errors", 0),
            }
            for name, info in interfaces.items()
        ]
    
    async def get_routes(self, device_name: str) -> list[dict]:
        """Get simulated routing table"""
        await asyncio.sleep(0.1)
        
        device_id = self._resolve_device(device_name)
        if not device_id:
            return []
        
        return self.device_state.get(device_id, {}).get("routes", [])
    
    async def get_acls(self, device_name: str) -> list[dict]:
        """Get simulated ACLs"""
        await asyncio.sleep(0.1)
        
        device_id = self._resolve_device(device_name)
        if not device_id:
            return []
        
        return self.device_state.get(device_id, {}).get("acls", [])
    
    async def check_acl_match(
        self,
        device_name: str,
        source_ip: str,
        dest_ip: str,
        protocol: str = "ip",
        port: Optional[int] = None,
    ) -> dict:
        """Simulate ACL match check"""
        await asyncio.sleep(0.1)
        
        device_id = self._resolve_device(device_name)
        if not device_id:
            return {"error": f"Device not found: {device_name}"}
        
        acls = self.device_state.get(device_id, {}).get("acls", [])
        
        for acl in acls:
            for rule in acl.get("rules", []):
                if self._matches_rule(rule, source_ip, dest_ip, protocol, port):
                    return {
                        "matched": True,
                        "acl_name": acl["name"],
                        "rule": rule,
                        "action": rule["action"],
                    }
        
        return {"matched": False, "action": "implicit_deny"}
    
    async def ping(self, source: str, destination: str) -> dict:
        """Simulate ping between devices"""
        await asyncio.sleep(0.2)
        
        source_device = self._resolve_device(source)
        dest_device = self._resolve_device(destination)
        
        connected = self._check_simulated_connectivity(source_device, dest_device)
        
        success_rate = 100 if connected else 0
        
        if connected and random.random() < 0.05:
            success_rate = random.choice([80, 60, 40])
        
        return {
            "source": source,
            "destination": destination,
            "packets_sent": 5,
            "packets_received": int(5 * success_rate / 100),
            "success_rate": success_rate,
            "min_rtt": random.uniform(1, 5) if success_rate > 0 else 0,
            "avg_rtt": random.uniform(5, 20) if success_rate > 0 else 0,
            "max_rtt": random.uniform(20, 50) if success_rate > 0 else 0,
        }
    
    async def traceroute(self, source: str, destination: str) -> dict:
        """Simulate traceroute"""
        await asyncio.sleep(0.3)
        
        hops = [
            {"hop": 1, "address": "10.0.0.1", "rtt": random.uniform(1, 5)},
            {"hop": 2, "address": "10.0.1.1", "rtt": random.uniform(5, 10)},
            {"hop": 3, "address": destination, "rtt": random.uniform(10, 20)},
        ]
        
        return {
            "source": source,
            "destination": destination,
            "hops": hops,
            "completed": True,
        }
    
    async def get_logs(
        self,
        device_name: str,
        severity: str = "all",
        minutes: int = 60,
    ) -> list[dict]:
        """Get simulated log entries"""
        await asyncio.sleep(0.1)
        
        log_templates = [
            ("INFO", "LINK-3-UPDOWN", "Interface GigabitEthernet0/1, changed state to up"),
            ("WARNING", "OSPF-5-ADJCHG", "Process 1, Nbr 10.0.0.2 on GigabitEthernet0/0 from LOADING to FULL"),
            ("ERROR", "SNMP-3-AUTHFAIL", "Authentication failure for SNMP req from host 10.0.0.100"),
            ("INFO", "SYS-5-CONFIG_I", "Configured from console by admin on vty0"),
            ("WARNING", "BGP-5-ADJCHANGE", "neighbor 10.0.0.3 Up"),
        ]
        
        logs = []
        for i, (sev, facility, message) in enumerate(log_templates):
            if severity == "all" or severity.lower() == sev.lower():
                logs.append({
                    "timestamp": datetime.now().isoformat(),
                    "severity": sev,
                    "facility": facility,
                    "message": message,
                    "device": device_name,
                })
        
        return logs
    
    def inject_fault(self, device_name: str, fault_type: str) -> bool:
        """Inject a fault for testing"""
        device_id = self._resolve_device(device_name)
        if not device_id:
            return False
        
        state = self.device_state.get(device_id, {})
        
        if fault_type == "interface_down":
            if state.get("interfaces"):
                first_if = list(state["interfaces"].keys())[0]
                state["interfaces"][first_if]["status"] = "down"
                state["interfaces"][first_if]["protocol"] = "down"
        
        elif fault_type == "high_cpu":
            state["cpu_usage"] = random.randint(85, 99)
        
        elif fault_type == "high_memory":
            state["memory_usage"] = random.randint(90, 99)
        
        elif fault_type == "interface_errors":
            if state.get("interfaces"):
                first_if = list(state["interfaces"].keys())[0]
                state["interfaces"][first_if]["crc_errors"] = random.randint(100, 1000)
        
        self.logger.info(f"Injected fault '{fault_type}' on {device_name}")
        return True
    
    def clear_faults(self, device_name: str) -> None:
        """Clear all injected faults"""
        device_id = self._resolve_device(device_name)
        if device_id and device_id in self.device_state:
            device_info = self.topology.get("devices", {}).get(device_id, {})
            self.device_state[device_id] = {
                "hostname": device_info.get("hostname", device_id),
                "uptime": random.randint(1, 365) * 86400,
                "cpu_usage": random.randint(5, 40),
                "memory_usage": random.randint(30, 70),
                "interfaces": self._generate_interfaces(device_info),
                "routes": self._generate_routes(device_id),
                "acls": self._generate_acls(device_id),
            }
    
    def _resolve_device(self, name: str) -> Optional[str]:
        """Resolve device name to ID"""
        name_lower = name.lower()
        
        for device_id in self.device_state:
            if name_lower == device_id.lower():
                return device_id
            if name_lower in device_id.lower():
                return device_id
        
        return None
    
    def _check_simulated_connectivity(self, source: str, dest: str) -> bool:
        """Check if two devices are connected in simulation"""
        if not source or not dest:
            return False
        return True
    
    def _matches_rule(
        self,
        rule: dict,
        source_ip: str,
        dest_ip: str,
        protocol: str,
        port: Optional[int],
    ) -> bool:
        """Check if traffic matches an ACL rule"""
        if rule.get("source") != "any" and rule.get("source") != source_ip:
            return False
        if rule.get("dest") != "any" and not dest_ip.startswith(rule.get("dest", "").split("/")[0][:8]):
            return False
        return True
    
    def _format_uptime(self, seconds: int) -> str:
        """Format uptime in human-readable form"""
        days = seconds // 86400
        hours = (seconds % 86400) // 3600
        minutes = (seconds % 3600) // 60
        return f"{days} days, {hours} hours, {minutes} minutes"
