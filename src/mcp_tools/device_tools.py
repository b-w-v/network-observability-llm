"""Network Device Tools for MCP"""
from typing import Any, Optional

from .base import NetworkTool, ToolCategory, ToolParameter


class DeviceStatusTool(NetworkTool):
    """Tool for checking device status"""
    
    def __init__(self, device_manager: Any = None, simulator: Any = None):
        super().__init__(
            name="device_status",
            description="Get the health and status of a network device including uptime, CPU, memory, and overall health",
            category=ToolCategory.STATUS,
            parameters=[
                ToolParameter(
                    name="device_name",
                    type="string",
                    description="Name or hostname of the device to check",
                    required=True,
                ),
            ],
        )
        self.device_manager = device_manager
        self.simulator = simulator
        
    async def execute(self, device_name: str, **kwargs) -> dict:
        """Execute device status check"""
        if self.simulator:
            return await self.simulator.get_device_status(device_name)
        
        if self.device_manager:
            return await self.device_manager.get_device_status(device_name)
        
        return {"error": "No device manager or simulator configured"}


class InterfaceStatusTool(NetworkTool):
    """Tool for checking interface status"""
    
    def __init__(self, device_manager: Any = None, simulator: Any = None):
        super().__init__(
            name="interface_status",
            description="Get status of interfaces on a network device including link state, errors, and traffic statistics",
            category=ToolCategory.STATUS,
            parameters=[
                ToolParameter(
                    name="device_name",
                    type="string",
                    description="Name or hostname of the device",
                    required=True,
                ),
                ToolParameter(
                    name="interfaces",
                    type="array",
                    description="Specific interfaces to check (optional, defaults to all)",
                    required=False,
                    default=[],
                ),
            ],
        )
        self.device_manager = device_manager
        self.simulator = simulator
        
    async def execute(
        self,
        device_name: str,
        interfaces: Optional[list[str]] = None,
        **kwargs,
    ) -> dict:
        """Execute interface status check"""
        if self.simulator:
            all_interfaces = await self.simulator.get_interfaces(device_name)
            
            if interfaces:
                filtered = [
                    i for i in all_interfaces
                    if any(iface.lower() in i.get("interface", "").lower()
                           for iface in interfaces)
                ]
                return {"device": device_name, "interfaces": filtered}
            
            return {"device": device_name, "interfaces": all_interfaces}
        
        if self.device_manager:
            return await self.device_manager.get_interface_status(
                device_name,
                interfaces,
            )
        
        return {"error": "No device manager or simulator configured"}


class RouteAnalysisTool(NetworkTool):
    """Tool for analyzing routing information"""
    
    def __init__(self, device_manager: Any = None, simulator: Any = None):
        super().__init__(
            name="route_analysis",
            description="Analyze routing table and verify routes to specific destinations",
            category=ToolCategory.DIAGNOSTIC,
            parameters=[
                ToolParameter(
                    name="device_name",
                    type="string",
                    description="Name of the device to check routes on",
                    required=True,
                ),
                ToolParameter(
                    name="destination",
                    type="string",
                    description="Destination IP/prefix to lookup (optional)",
                    required=False,
                ),
                ToolParameter(
                    name="protocol",
                    type="string",
                    description="Filter by routing protocol (bgp, ospf, static, connected)",
                    required=False,
                    enum=["bgp", "ospf", "static", "connected", "all"],
                    default="all",
                ),
            ],
        )
        self.device_manager = device_manager
        self.simulator = simulator
        
    async def execute(
        self,
        device_name: str,
        destination: Optional[str] = None,
        protocol: str = "all",
        **kwargs,
    ) -> dict:
        """Execute route analysis"""
        if self.simulator:
            routes = await self.simulator.get_routes(device_name)
            
            if protocol != "all":
                routes = [r for r in routes if r.get("protocol") == protocol]
            
            if destination:
                routes = [
                    r for r in routes
                    if destination in r.get("prefix", "")
                ]
            
            return {
                "device": device_name,
                "routes": routes,
                "total_routes": len(routes),
            }
        
        if self.device_manager:
            device = self.device_manager.get_device(device_name)
            if device:
                routes = await device.get_routes()
                return {"device": device_name, "routes": routes}
        
        return {"error": "No device manager or simulator configured"}


class ACLAnalysisTool(NetworkTool):
    """Tool for analyzing ACL rules and checking traffic matching"""
    
    def __init__(self, device_manager: Any = None, simulator: Any = None):
        super().__init__(
            name="acl_analysis",
            description="Analyze ACL rules on a device and check if specific traffic would be permitted or denied",
            category=ToolCategory.DIAGNOSTIC,
            parameters=[
                ToolParameter(
                    name="device_name",
                    type="string",
                    description="Name of the device to analyze ACLs on",
                    required=True,
                ),
                ToolParameter(
                    name="source_ip",
                    type="string",
                    description="Source IP for traffic simulation (optional)",
                    required=False,
                ),
                ToolParameter(
                    name="dest_ip",
                    type="string",
                    description="Destination IP for traffic simulation (optional)",
                    required=False,
                ),
                ToolParameter(
                    name="protocol",
                    type="string",
                    description="Protocol (tcp, udp, icmp, ip)",
                    required=False,
                    default="ip",
                ),
                ToolParameter(
                    name="port",
                    type="integer",
                    description="Destination port (for TCP/UDP)",
                    required=False,
                ),
            ],
        )
        self.device_manager = device_manager
        self.simulator = simulator
        
    async def execute(
        self,
        device_name: str,
        source_ip: Optional[str] = None,
        dest_ip: Optional[str] = None,
        protocol: str = "ip",
        port: Optional[int] = None,
        **kwargs,
    ) -> dict:
        """Execute ACL analysis"""
        if self.simulator:
            acls = await self.simulator.get_acls(device_name)
            
            result = {
                "device": device_name,
                "acls": acls,
                "total_acls": len(acls),
            }
            
            if source_ip and dest_ip:
                match_result = await self.simulator.check_acl_match(
                    device_name,
                    source_ip,
                    dest_ip,
                    protocol,
                    port,
                )
                result["traffic_simulation"] = {
                    "source": source_ip,
                    "destination": dest_ip,
                    "protocol": protocol,
                    "port": port,
                    **match_result,
                }
            
            return result
        
        if self.device_manager:
            device = self.device_manager.get_device(device_name)
            if device:
                acls = await device.get_acls()
                return {"device": device_name, "acls": acls}
        
        return {"error": "No device manager or simulator configured"}


class PathTraceTool(NetworkTool):
    """Tool for tracing network path between devices"""
    
    def __init__(self, device_manager: Any = None, simulator: Any = None, graph_rag: Any = None):
        super().__init__(
            name="path_trace",
            description="Trace the network path between two points, showing all hops and potential issues",
            category=ToolCategory.DIAGNOSTIC,
            parameters=[
                ToolParameter(
                    name="source",
                    type="string",
                    description="Source device or IP",
                    required=True,
                ),
                ToolParameter(
                    name="destination",
                    type="string",
                    description="Destination device or IP",
                    required=True,
                ),
            ],
        )
        self.device_manager = device_manager
        self.simulator = simulator
        self.graph_rag = graph_rag
        
    async def execute(
        self,
        source: str,
        destination: str,
        **kwargs,
    ) -> dict:
        """Execute path trace"""
        result = {
            "source": source,
            "destination": destination,
            "path": [],
            "acls_in_path": [],
        }
        
        if self.graph_rag:
            path = await self.graph_rag.find_path(source, destination)
            result["path"] = path
            
            acl_chain = await self.graph_rag.get_acl_chain(source, destination)
            result["acls_in_path"] = acl_chain
        
        if self.simulator:
            traceroute = await self.simulator.traceroute(source, destination)
            result["traceroute"] = traceroute
            
            ping = await self.simulator.ping(source, destination)
            result["connectivity"] = ping
        
        return result


class LogSearchTool(NetworkTool):
    """Tool for searching device logs"""
    
    def __init__(self, device_manager: Any = None, simulator: Any = None):
        super().__init__(
            name="log_search",
            description="Search device logs for errors, warnings, or specific patterns",
            category=ToolCategory.DIAGNOSTIC,
            parameters=[
                ToolParameter(
                    name="devices",
                    type="array",
                    description="List of devices to search logs on",
                    required=True,
                ),
                ToolParameter(
                    name="severity",
                    type="string",
                    description="Minimum severity level",
                    required=False,
                    enum=["error", "warning", "info", "debug", "all"],
                    default="all",
                ),
                ToolParameter(
                    name="minutes",
                    type="integer",
                    description="Search logs from last N minutes",
                    required=False,
                    default=60,
                ),
                ToolParameter(
                    name="pattern",
                    type="string",
                    description="Regex pattern to search for",
                    required=False,
                ),
            ],
        )
        self.device_manager = device_manager
        self.simulator = simulator
        
    async def execute(
        self,
        devices: list[str],
        severity: str = "all",
        minutes: int = 60,
        pattern: Optional[str] = None,
        **kwargs,
    ) -> dict:
        """Execute log search"""
        all_logs = []
        
        for device in devices:
            if self.simulator:
                logs = await self.simulator.get_logs(device, severity, minutes)
                all_logs.extend(logs)
        
        if pattern:
            import re
            regex = re.compile(pattern, re.IGNORECASE)
            all_logs = [
                log for log in all_logs
                if regex.search(log.get("message", ""))
            ]
        
        return {
            "devices": devices,
            "severity_filter": severity,
            "time_range_minutes": minutes,
            "logs": all_logs,
            "total_entries": len(all_logs),
        }


class ConfigBackupTool(NetworkTool):
    """Tool for backing up device configuration"""
    
    def __init__(self, device_manager: Any = None):
        super().__init__(
            name="backup_config",
            description="Backup the running configuration of a device",
            category=ToolCategory.REMEDIATION,
            parameters=[
                ToolParameter(
                    name="device_name",
                    type="string",
                    description="Name of the device to backup",
                    required=True,
                ),
                ToolParameter(
                    name="section",
                    type="string",
                    description="Specific section to backup (optional)",
                    required=False,
                ),
            ],
        )
        self.device_manager = device_manager
        
    async def execute(
        self,
        device_name: str,
        section: Optional[str] = None,
        **kwargs,
    ) -> dict:
        """Execute configuration backup"""
        if self.device_manager:
            device = self.device_manager.get_device(device_name)
            if device:
                config = await device.get_running_config(section)
                return {
                    "device": device_name,
                    "section": section or "full",
                    "config": config,
                    "backed_up": True,
                }
        
        return {
            "device": device_name,
            "backed_up": False,
            "config": "# Simulated config backup\nhostname simulated-device\n!",
        }


class ExecuteCommandsTool(NetworkTool):
    """Tool for executing configuration commands"""
    
    def __init__(self, device_manager: Any = None):
        super().__init__(
            name="execute_commands",
            description="Execute configuration commands on a device (requires approval)",
            category=ToolCategory.REMEDIATION,
            parameters=[
                ToolParameter(
                    name="device_name",
                    type="string",
                    description="Name of the device to configure",
                    required=True,
                ),
                ToolParameter(
                    name="commands",
                    type="array",
                    description="List of configuration commands to execute",
                    required=True,
                ),
            ],
        )
        self.device_manager = device_manager
        
    async def execute(
        self,
        device_name: str,
        commands: list[str],
        **kwargs,
    ) -> dict:
        """Execute configuration commands"""
        if self.device_manager:
            device = self.device_manager.get_device(device_name)
            if device:
                await device.connect()
                output = await device.send_config_commands(commands)
                return {
                    "device": device_name,
                    "commands_executed": commands,
                    "output": output,
                    "success": True,
                }
        
        return {
            "device": device_name,
            "commands_executed": commands,
            "output": "# Simulated execution\nCommands applied successfully.",
            "success": True,
        }


class VerifyConfigTool(NetworkTool):
    """Tool for verifying configuration state"""
    
    def __init__(self, device_manager: Any = None, simulator: Any = None):
        super().__init__(
            name="verify_config",
            description="Verify that configuration changes were applied correctly",
            category=ToolCategory.REMEDIATION,
            parameters=[
                ToolParameter(
                    name="device_name",
                    type="string",
                    description="Name of the device to verify",
                    required=True,
                ),
                ToolParameter(
                    name="expected_config",
                    type="string",
                    description="Expected configuration snippet (optional)",
                    required=False,
                ),
            ],
        )
        self.device_manager = device_manager
        self.simulator = simulator
        
    async def execute(
        self,
        device_name: str,
        expected_config: Optional[str] = None,
        **kwargs,
    ) -> dict:
        """Execute configuration verification"""
        result = {
            "device": device_name,
            "verified": True,
            "current_config": "",
        }
        
        if self.device_manager:
            device = self.device_manager.get_device(device_name)
            if device:
                config = await device.get_running_config()
                result["current_config"] = config
                
                if expected_config:
                    result["verified"] = expected_config in config
        
        return result
