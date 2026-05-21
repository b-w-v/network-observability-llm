"""Cisco DevNet Sandbox Integration"""
import asyncio
import logging
import ssl
from typing import Any, Optional
import json

import httpx
from ncclient import manager as netconf_manager


SANDBOX_DEVICES = {
    "csr1000v": {
        "host": "sandbox-iosxe-latest-1.cisco.com",
        "username": "developer",
        "password": "C1sco12345",
        "ssh_port": 22,
        "netconf_port": 830,
        "restconf_port": 443,
    },
    "cat8000v": {
        "host": "sandbox-iosxe-recomm-1.cisco.com",
        "username": "developer",
        "password": "C1sco12345",
        "ssh_port": 22,
        "netconf_port": 830,
        "restconf_port": 443,
    },
}


class CiscoSandboxClient:
    """
    Client for interacting with Cisco DevNet Sandbox devices.
    Supports SSH, NETCONF, and RESTCONF.
    """
    
    def __init__(self, device_name: str = "csr1000v"):
        self.logger = logging.getLogger(f"cisco_sandbox.{device_name}")
        
        if device_name not in SANDBOX_DEVICES:
            raise ValueError(f"Unknown device: {device_name}. Available: {list(SANDBOX_DEVICES.keys())}")
        
        self.device = SANDBOX_DEVICES[device_name]
        self.device_name = device_name
        self.host = self.device["host"]
        self.username = self.device["username"]
        self.password = self.device["password"]
        
        self.restconf_base = f"https://{self.host}/restconf"
        self.restconf_headers = {
            "Accept": "application/yang-data+json",
            "Content-Type": "application/yang-data+json",
        }
        
    async def test_connection(self) -> dict:
        """Test connectivity to the sandbox device"""
        results = {
            "device": self.device_name,
            "host": self.host,
            "restconf": False,
            "ssh": False,
        }
        
        try:
            async with httpx.AsyncClient(verify=False, timeout=10) as client:
                response = await client.get(
                    f"{self.restconf_base}/data/Cisco-IOS-XE-native:native/hostname",
                    auth=(self.username, self.password),
                    headers=self.restconf_headers,
                )
                results["restconf"] = response.status_code == 200
                if results["restconf"]:
                    data = response.json()
                    results["hostname"] = data.get("Cisco-IOS-XE-native:hostname", "unknown")
        except Exception as e:
            self.logger.warning(f"RESTCONF test failed: {e}")
        
        try:
            from netmiko import ConnectHandler
            device_params = {
                "device_type": "cisco_ios",
                "host": self.host,
                "username": self.username,
                "password": self.password,
                "port": self.device["ssh_port"],
                "timeout": 10,
            }
            conn = await asyncio.to_thread(ConnectHandler, **device_params)
            await asyncio.to_thread(conn.disconnect)
            results["ssh"] = True
        except Exception as e:
            self.logger.warning(f"SSH test failed: {e}")
        
        return results
    
    async def get_device_info(self) -> dict:
        """Get device information via RESTCONF"""
        try:
            async with httpx.AsyncClient(verify=False, timeout=30) as client:
                response = await client.get(
                    f"{self.restconf_base}/data/Cisco-IOS-XE-native:native/version",
                    auth=(self.username, self.password),
                    headers=self.restconf_headers,
                )
                version_data = response.json() if response.status_code == 200 else {}
                
                response = await client.get(
                    f"{self.restconf_base}/data/Cisco-IOS-XE-native:native/hostname",
                    auth=(self.username, self.password),
                    headers=self.restconf_headers,
                )
                hostname_data = response.json() if response.status_code == 200 else {}
                
                return {
                    "device": self.device_name,
                    "hostname": hostname_data.get("Cisco-IOS-XE-native:hostname", "unknown"),
                    "version": version_data,
                    "status": "online",
                }
        except Exception as e:
            self.logger.error(f"Failed to get device info: {e}")
            return {"device": self.device_name, "error": str(e)}
    
    async def get_interfaces(self) -> list[dict]:
        """Get interface information via RESTCONF"""
        try:
            async with httpx.AsyncClient(verify=False, timeout=30) as client:
                response = await client.get(
                    f"{self.restconf_base}/data/ietf-interfaces:interfaces",
                    auth=(self.username, self.password),
                    headers=self.restconf_headers,
                )
                
                if response.status_code != 200:
                    return [{"error": f"HTTP {response.status_code}"}]
                
                data = response.json()
                interfaces = []
                
                for iface in data.get("ietf-interfaces:interfaces", {}).get("interface", []):
                    interfaces.append({
                        "name": iface.get("name"),
                        "type": iface.get("type", "").split(":")[-1],
                        "enabled": iface.get("enabled", False),
                        "description": iface.get("description", ""),
                        "status": "up" if iface.get("enabled") else "down",
                    })
                
                return interfaces
                
        except Exception as e:
            self.logger.error(f"Failed to get interfaces: {e}")
            return [{"error": str(e)}]
    
    async def get_interface_stats(self, interface_name: str) -> dict:
        """Get interface statistics"""
        try:
            encoded_name = interface_name.replace("/", "%2F")
            async with httpx.AsyncClient(verify=False, timeout=30) as client:
                response = await client.get(
                    f"{self.restconf_base}/data/ietf-interfaces:interfaces/interface={encoded_name}",
                    auth=(self.username, self.password),
                    headers=self.restconf_headers,
                )
                
                if response.status_code == 200:
                    return response.json()
                return {"error": f"HTTP {response.status_code}"}
                
        except Exception as e:
            return {"error": str(e)}
    
    async def get_routes(self) -> list[dict]:
        """Get routing table via RESTCONF"""
        try:
            async with httpx.AsyncClient(verify=False, timeout=30) as client:
                response = await client.get(
                    f"{self.restconf_base}/data/ietf-routing:routing",
                    auth=(self.username, self.password),
                    headers=self.restconf_headers,
                )
                
                if response.status_code != 200:
                    response = await client.get(
                        f"{self.restconf_base}/data/Cisco-IOS-XE-native:native/ip/route",
                        auth=(self.username, self.password),
                        headers=self.restconf_headers,
                    )
                
                if response.status_code == 200:
                    return response.json()
                return [{"error": f"HTTP {response.status_code}"}]
                
        except Exception as e:
            return [{"error": str(e)}]
    
    async def get_acls(self) -> list[dict]:
        """Get ACL configuration via RESTCONF"""
        try:
            async with httpx.AsyncClient(verify=False, timeout=30) as client:
                response = await client.get(
                    f"{self.restconf_base}/data/Cisco-IOS-XE-native:native/ip/access-list",
                    auth=(self.username, self.password),
                    headers=self.restconf_headers,
                )
                
                if response.status_code == 200:
                    return response.json()
                return [{"info": "No ACLs configured or unable to retrieve"}]
                
        except Exception as e:
            return [{"error": str(e)}]
    
    async def get_running_config(self, section: str = None) -> str:
        """Get running configuration via SSH"""
        try:
            from netmiko import ConnectHandler
            
            device_params = {
                "device_type": "cisco_ios",
                "host": self.host,
                "username": self.username,
                "password": self.password,
                "port": self.device["ssh_port"],
                "timeout": 30,
            }
            
            conn = await asyncio.to_thread(ConnectHandler, **device_params)
            
            if section:
                command = f"show running-config | section {section}"
            else:
                command = "show running-config"
            
            output = await asyncio.to_thread(conn.send_command, command)
            await asyncio.to_thread(conn.disconnect)
            
            return output
            
        except Exception as e:
            return f"Error: {e}"
    
    async def send_command(self, command: str) -> str:
        """Send a show command via SSH"""
        try:
            from netmiko import ConnectHandler
            
            device_params = {
                "device_type": "cisco_ios",
                "host": self.host,
                "username": self.username,
                "password": self.password,
                "port": self.device["ssh_port"],
                "timeout": 30,
            }
            
            conn = await asyncio.to_thread(ConnectHandler, **device_params)
            output = await asyncio.to_thread(conn.send_command, command)
            await asyncio.to_thread(conn.disconnect)
            
            return output
            
        except Exception as e:
            return f"Error: {e}"
    
    async def get_cpu_memory(self) -> dict:
        """Get CPU and memory utilization"""
        try:
            async with httpx.AsyncClient(verify=False, timeout=30) as client:
                response = await client.get(
                    f"{self.restconf_base}/data/Cisco-IOS-XE-process-cpu-oper:cpu-usage/cpu-utilization/five-seconds",
                    auth=(self.username, self.password),
                    headers=self.restconf_headers,
                )
                
                cpu_data = {}
                if response.status_code == 200:
                    cpu_data = response.json()
                
                response = await client.get(
                    f"{self.restconf_base}/data/Cisco-IOS-XE-memory-oper:memory-statistics",
                    auth=(self.username, self.password),
                    headers=self.restconf_headers,
                )
                
                memory_data = {}
                if response.status_code == 200:
                    memory_data = response.json()
                
                return {
                    "cpu": cpu_data,
                    "memory": memory_data,
                }
                
        except Exception as e:
            return {"error": str(e)}


class CiscoSandboxManager:
    """Manager for multiple Cisco Sandbox devices"""
    
    def __init__(self):
        self.logger = logging.getLogger("cisco_sandbox_manager")
        self.clients = {}
        
        for device_name in SANDBOX_DEVICES:
            self.clients[device_name] = CiscoSandboxClient(device_name)
    
    async def test_all_connections(self) -> dict:
        """Test connectivity to all sandbox devices"""
        results = {}
        for name, client in self.clients.items():
            results[name] = await client.test_connection()
        return results
    
    def get_client(self, device_name: str) -> Optional[CiscoSandboxClient]:
        """Get client for a specific device"""
        for name in self.clients:
            if device_name.lower() in name.lower():
                return self.clients[name]
        return None
    
    async def get_all_device_status(self) -> list[dict]:
        """Get status of all sandbox devices"""
        statuses = []
        for name, client in self.clients.items():
            info = await client.get_device_info()
            statuses.append(info)
        return statuses


async def test_sandbox():
    """Test the Cisco Sandbox connection"""
    print("Testing Cisco DevNet Sandbox connectivity...\n")
    
    manager = CiscoSandboxManager()
    results = await manager.test_all_connections()
    
    for device, status in results.items():
        print(f"Device: {device}")
        print(f"  Host: {status['host']}")
        print(f"  RESTCONF: {'OK' if status['restconf'] else 'FAILED'}")
        print(f"  SSH: {'OK' if status['ssh'] else 'FAILED'}")
        if status.get('hostname'):
            print(f"  Hostname: {status['hostname']}")
        print()
    
    print("Getting interfaces from CSR1000v...")
    client = manager.get_client("csr1000v")
    interfaces = await client.get_interfaces()
    
    for iface in interfaces[:5]:
        if "error" not in iface:
            print(f"  - {iface['name']}: {iface['status']}")
    
    return results


if __name__ == "__main__":
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    
    asyncio.run(test_sandbox())
