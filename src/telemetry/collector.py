"""Telemetry Collector - Aggregates data from multiple sources"""
import asyncio
import logging
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Optional


@dataclass
class TelemetryEvent:
    """Represents a telemetry event from any source"""
    source: str
    source_type: str
    timestamp: datetime
    severity: str
    message: str
    device: Optional[str] = None
    interface: Optional[str] = None
    raw_data: Optional[dict] = field(default_factory=dict)


class TelemetryCollector:
    """
    Central telemetry collector that aggregates events from:
    - Syslog
    - SNMP Traps
    - gNMI streams
    - Custom sources
    """
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.logger = logging.getLogger("telemetry_collector")
        
        self.event_buffer: deque[TelemetryEvent] = deque(
            maxlen=self.config.get("buffer_size", 10000)
        )
        
        self.event_handlers: list[Callable[[TelemetryEvent], None]] = []
        
        self.alert_rules: list[dict] = []
        
        self._running = False
        self._receivers = []
        
    def add_event_handler(self, handler: Callable[[TelemetryEvent], None]) -> None:
        """Add a handler for incoming events"""
        self.event_handlers.append(handler)
    
    def add_alert_rule(
        self,
        name: str,
        condition: Callable[[TelemetryEvent], bool],
        action: Callable[[TelemetryEvent], None],
    ) -> None:
        """Add an alerting rule"""
        self.alert_rules.append({
            "name": name,
            "condition": condition,
            "action": action,
        })
    
    async def process_event(self, event: TelemetryEvent) -> None:
        """Process an incoming telemetry event"""
        self.event_buffer.append(event)
        
        for handler in self.event_handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(event)
                else:
                    handler(event)
            except Exception as e:
                self.logger.error(f"Event handler failed: {e}")
        
        for rule in self.alert_rules:
            try:
                if rule["condition"](event):
                    self.logger.info(f"Alert triggered: {rule['name']}")
                    if asyncio.iscoroutinefunction(rule["action"]):
                        await rule["action"](event)
                    else:
                        rule["action"](event)
            except Exception as e:
                self.logger.error(f"Alert rule '{rule['name']}' failed: {e}")
    
    def get_recent_events(
        self,
        count: int = 100,
        device: Optional[str] = None,
        severity: Optional[str] = None,
        source_type: Optional[str] = None,
    ) -> list[TelemetryEvent]:
        """Get recent events with optional filtering"""
        events = list(self.event_buffer)
        
        if device:
            events = [e for e in events if e.device and device.lower() in e.device.lower()]
        
        if severity:
            events = [e for e in events if e.severity.lower() == severity.lower()]
        
        if source_type:
            events = [e for e in events if e.source_type == source_type]
        
        events.sort(key=lambda x: x.timestamp, reverse=True)
        return events[:count]
    
    def get_event_summary(self, minutes: int = 60) -> dict:
        """Get summary of recent events"""
        cutoff = datetime.now().timestamp() - (minutes * 60)
        recent = [
            e for e in self.event_buffer
            if e.timestamp.timestamp() > cutoff
        ]
        
        by_severity = {}
        by_device = {}
        by_source = {}
        
        for event in recent:
            by_severity[event.severity] = by_severity.get(event.severity, 0) + 1
            if event.device:
                by_device[event.device] = by_device.get(event.device, 0) + 1
            by_source[event.source_type] = by_source.get(event.source_type, 0) + 1
        
        return {
            "total_events": len(recent),
            "time_range_minutes": minutes,
            "by_severity": by_severity,
            "by_device": by_device,
            "by_source": by_source,
        }
    
    async def start(self) -> None:
        """Start the telemetry collector"""
        self._running = True
        self.logger.info("Telemetry collector started")
    
    async def stop(self) -> None:
        """Stop the telemetry collector"""
        self._running = False
        
        for receiver in self._receivers:
            await receiver.stop()
        
        self.logger.info("Telemetry collector stopped")
    
    def register_receiver(self, receiver: Any) -> None:
        """Register a telemetry receiver"""
        self._receivers.append(receiver)
        receiver.set_event_callback(self.process_event)


class SimulatedTelemetryGenerator:
    """Generates simulated telemetry events for testing"""
    
    def __init__(self, collector: TelemetryCollector, topology: dict):
        self.collector = collector
        self.topology = topology
        self.logger = logging.getLogger("telemetry_simulator")
        self._running = False
        
    async def start(self) -> None:
        """Start generating simulated events"""
        self._running = True
        self.logger.info("Simulated telemetry generator started")
        
        asyncio.create_task(self._generate_events())
    
    async def stop(self) -> None:
        """Stop generating events"""
        self._running = False
    
    async def _generate_events(self) -> None:
        """Generate random telemetry events"""
        import random
        
        event_templates = [
            ("INFO", "LINK-3-UPDOWN", "Interface {interface}, changed state to up"),
            ("WARNING", "OSPF-5-ADJCHG", "Neighbor {neighbor} changed state to FULL"),
            ("ERROR", "SNMP-3-AUTHFAIL", "Authentication failure from {source}"),
            ("INFO", "SYS-5-CONFIG_I", "Configured from console by admin"),
            ("WARNING", "BGP-5-ADJCHANGE", "neighbor {neighbor} Up"),
            ("ERROR", "LINK-3-UPDOWN", "Interface {interface}, changed state to down"),
            ("CRITICAL", "CPU-4-THRESHOLD", "CPU utilization exceeded 90%"),
        ]
        
        devices = list(self.topology.get("devices", {}).keys())
        interfaces = ["GigabitEthernet0/0", "GigabitEthernet0/1", "GigabitEthernet0/2"]
        
        while self._running:
            await asyncio.sleep(random.uniform(2, 10))
            
            if not self._running:
                break
            
            device = random.choice(devices) if devices else "unknown-device"
            severity, facility, template = random.choice(event_templates)
            
            message = template.format(
                interface=random.choice(interfaces),
                neighbor=f"10.0.0.{random.randint(1, 254)}",
                source=f"10.0.0.{random.randint(1, 254)}",
            )
            
            event = TelemetryEvent(
                source="simulator",
                source_type="syslog",
                timestamp=datetime.now(),
                severity=severity,
                message=f"{facility}: {message}",
                device=device,
            )
            
            await self.collector.process_event(event)
    
    async def inject_incident(self, incident_type: str, device: str) -> None:
        """Inject a simulated incident for testing"""
        incidents = {
            "interface_flap": [
                ("WARNING", "Interface GigabitEthernet0/1, changed state to down"),
                ("WARNING", "Interface GigabitEthernet0/1, changed state to up"),
                ("WARNING", "Interface GigabitEthernet0/1, changed state to down"),
                ("ERROR", "Interface GigabitEthernet0/1 flapping detected"),
            ],
            "bgp_down": [
                ("WARNING", "BGP neighbor 10.0.0.2 state changed to IDLE"),
                ("ERROR", "BGP session with 10.0.0.2 reset, hold timer expired"),
                ("CRITICAL", "Lost BGP adjacency with peer 10.0.0.2"),
            ],
            "high_cpu": [
                ("WARNING", "CPU utilization is 85%"),
                ("WARNING", "CPU utilization is 92%"),
                ("CRITICAL", "CPU utilization exceeded threshold: 95%"),
            ],
        }
        
        events = incidents.get(incident_type, [])
        
        for severity, message in events:
            event = TelemetryEvent(
                source="simulator",
                source_type="syslog",
                timestamp=datetime.now(),
                severity=severity,
                message=message,
                device=device,
            )
            await self.collector.process_event(event)
            await asyncio.sleep(0.5)
