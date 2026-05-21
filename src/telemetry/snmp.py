"""SNMP Trap Receiver for Network Devices"""
import asyncio
import logging
from datetime import datetime
from typing import Callable, Optional

from .collector import TelemetryEvent


COMMON_TRAP_OIDS = {
    "1.3.6.1.6.3.1.1.5.1": ("coldStart", "CRITICAL", "Device cold started"),
    "1.3.6.1.6.3.1.1.5.2": ("warmStart", "WARNING", "Device warm started"),
    "1.3.6.1.6.3.1.1.5.3": ("linkDown", "ERROR", "Interface link down"),
    "1.3.6.1.6.3.1.1.5.4": ("linkUp", "INFO", "Interface link up"),
    "1.3.6.1.6.3.1.1.5.5": ("authenticationFailure", "WARNING", "SNMP authentication failure"),
    "1.3.6.1.4.1.9.9.13.1.4.1.3": ("ciscoEnvMonTemperature", "WARNING", "Temperature threshold exceeded"),
    "1.3.6.1.4.1.9.9.13.1.2.1.3": ("ciscoEnvMonVoltage", "WARNING", "Voltage threshold exceeded"),
    "1.3.6.1.4.1.9.9.13.1.3.1.3": ("ciscoEnvMonFan", "WARNING", "Fan failure"),
    "1.3.6.1.4.1.9.9.13.1.5.1.3": ("ciscoEnvMonPowerSupply", "ERROR", "Power supply failure"),
}


class SNMPTrapReceiver:
    """
    SNMP Trap receiver for collecting alerts from network devices.
    Supports SNMPv1, v2c, and v3 traps.
    """
    
    def __init__(
        self,
        host: str = "0.0.0.0",
        port: int = 162,
        community: str = "public",
        config: dict = None,
    ):
        self.host = host
        self.port = port
        self.community = community
        self.config = config or {}
        self.logger = logging.getLogger("snmp_receiver")
        
        self._event_callback: Optional[Callable] = None
        self._running = False
        self._transport = None
        
    def set_event_callback(self, callback: Callable) -> None:
        """Set callback for received events"""
        self._event_callback = callback
    
    async def start(self) -> None:
        """Start the SNMP trap receiver"""
        loop = asyncio.get_event_loop()
        
        self._transport, _ = await loop.create_datagram_endpoint(
            lambda: SNMPTrapProtocol(self._handle_trap),
            local_addr=(self.host, self.port),
        )
        
        self._running = True
        self.logger.info(f"SNMP trap receiver started on {self.host}:{self.port}")
    
    async def stop(self) -> None:
        """Stop the SNMP trap receiver"""
        self._running = False
        if self._transport:
            self._transport.close()
        self.logger.info("SNMP trap receiver stopped")
    
    async def _handle_trap(self, data: bytes, addr: tuple) -> None:
        """Handle incoming SNMP trap"""
        try:
            trap_info = self._parse_trap(data)
            
            if trap_info:
                oid = trap_info.get("trap_oid", "unknown")
                trap_def = COMMON_TRAP_OIDS.get(oid, ("unknown", "INFO", "Unknown trap"))
                
                trap_name, severity, description = trap_def
                
                interface = None
                if trap_info.get("if_index"):
                    interface = f"Interface index {trap_info['if_index']}"
                
                event = TelemetryEvent(
                    source=addr[0],
                    source_type="snmp_trap",
                    timestamp=datetime.now(),
                    severity=severity,
                    message=f"{trap_name}: {description}",
                    device=trap_info.get("hostname"),
                    interface=interface,
                    raw_data={
                        "trap_oid": oid,
                        "trap_name": trap_name,
                        "source_ip": addr[0],
                        "varbinds": trap_info.get("varbinds", {}),
                    },
                )
                
                if self._event_callback:
                    if asyncio.iscoroutinefunction(self._event_callback):
                        await self._event_callback(event)
                    else:
                        self._event_callback(event)
                        
        except Exception as e:
            self.logger.error(f"Error handling SNMP trap: {e}")
    
    def _parse_trap(self, data: bytes) -> Optional[dict]:
        """
        Parse SNMP trap packet.
        This is a simplified parser - for production use pysnmp.
        """
        try:
            trap_info = {
                "version": "unknown",
                "trap_oid": "unknown",
                "varbinds": {},
            }
            
            if len(data) > 10:
                if data[6] == 0:
                    trap_info["version"] = "v1"
                elif data[6] == 1:
                    trap_info["version"] = "v2c"
                elif data[6] == 3:
                    trap_info["version"] = "v3"
            
            return trap_info
            
        except Exception as e:
            self.logger.warning(f"Failed to parse SNMP trap: {e}")
            return None


class SNMPTrapProtocol(asyncio.DatagramProtocol):
    """Asyncio protocol for handling SNMP trap UDP packets"""
    
    def __init__(self, trap_handler: Callable):
        self.trap_handler = trap_handler
        self.logger = logging.getLogger("snmp_protocol")
    
    def connection_made(self, transport):
        self.transport = transport
    
    def datagram_received(self, data: bytes, addr: tuple):
        asyncio.create_task(self.trap_handler(data, addr))
    
    def error_received(self, exc):
        self.logger.error(f"SNMP protocol error: {exc}")


class SimulatedSNMPTrapGenerator:
    """Generates simulated SNMP traps for testing"""
    
    def __init__(self, receiver_callback: Callable, topology: dict):
        self.callback = receiver_callback
        self.topology = topology
        self.logger = logging.getLogger("snmp_simulator")
        
    async def send_link_down(self, device: str, interface: str) -> None:
        """Simulate a linkDown trap"""
        event = TelemetryEvent(
            source="simulator",
            source_type="snmp_trap",
            timestamp=datetime.now(),
            severity="ERROR",
            message=f"linkDown: Interface {interface} went down",
            device=device,
            interface=interface,
            raw_data={
                "trap_oid": "1.3.6.1.6.3.1.1.5.3",
                "trap_name": "linkDown",
            },
        )
        await self.callback(event)
    
    async def send_link_up(self, device: str, interface: str) -> None:
        """Simulate a linkUp trap"""
        event = TelemetryEvent(
            source="simulator",
            source_type="snmp_trap",
            timestamp=datetime.now(),
            severity="INFO",
            message=f"linkUp: Interface {interface} came up",
            device=device,
            interface=interface,
            raw_data={
                "trap_oid": "1.3.6.1.6.3.1.1.5.4",
                "trap_name": "linkUp",
            },
        )
        await self.callback(event)
    
    async def send_cold_start(self, device: str) -> None:
        """Simulate a coldStart trap"""
        event = TelemetryEvent(
            source="simulator",
            source_type="snmp_trap",
            timestamp=datetime.now(),
            severity="CRITICAL",
            message="coldStart: Device rebooted",
            device=device,
            raw_data={
                "trap_oid": "1.3.6.1.6.3.1.1.5.1",
                "trap_name": "coldStart",
            },
        )
        await self.callback(event)
