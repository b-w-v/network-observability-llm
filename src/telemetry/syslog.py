"""Syslog Receiver for Network Devices"""
import asyncio
import logging
import re
from datetime import datetime
from typing import Callable, Optional

from .collector import TelemetryEvent


class SyslogReceiver:
    """
    UDP Syslog receiver for collecting logs from network devices.
    Parses standard syslog format and extracts structured data.
    """
    
    SEVERITY_MAP = {
        0: "EMERGENCY",
        1: "ALERT",
        2: "CRITICAL",
        3: "ERROR",
        4: "WARNING",
        5: "NOTICE",
        6: "INFO",
        7: "DEBUG",
    }
    
    CISCO_LOG_PATTERN = re.compile(
        r"(?:(?P<timestamp>\w+ \d+ \d+:\d+:\d+(?:\.\d+)?)\s+)?"
        r"(?:(?P<hostname>[\w\-\.]+)\s+)?"
        r"(?:%(?P<facility>\w+)-(?P<severity>\d)-(?P<mnemonic>\w+):\s*)?"
        r"(?P<message>.*)"
    )
    
    def __init__(
        self,
        host: str = "0.0.0.0",
        port: int = 514,
        config: dict = None,
    ):
        self.host = host
        self.port = port
        self.config = config or {}
        self.logger = logging.getLogger("syslog_receiver")
        
        self._event_callback: Optional[Callable] = None
        self._transport = None
        self._protocol = None
        
    def set_event_callback(self, callback: Callable) -> None:
        """Set callback for received events"""
        self._event_callback = callback
    
    async def start(self) -> None:
        """Start the syslog receiver"""
        loop = asyncio.get_event_loop()
        
        self._transport, self._protocol = await loop.create_datagram_endpoint(
            lambda: SyslogProtocol(self._handle_message),
            local_addr=(self.host, self.port),
        )
        
        self.logger.info(f"Syslog receiver started on {self.host}:{self.port}")
    
    async def stop(self) -> None:
        """Stop the syslog receiver"""
        if self._transport:
            self._transport.close()
            self.logger.info("Syslog receiver stopped")
    
    async def _handle_message(self, data: bytes, addr: tuple) -> None:
        """Handle incoming syslog message"""
        try:
            message = data.decode("utf-8", errors="replace").strip()
            
            event = self._parse_message(message, addr)
            
            if event and self._event_callback:
                if asyncio.iscoroutinefunction(self._event_callback):
                    await self._event_callback(event)
                else:
                    self._event_callback(event)
                    
        except Exception as e:
            self.logger.error(f"Error handling syslog message: {e}")
    
    def _parse_message(self, message: str, addr: tuple) -> Optional[TelemetryEvent]:
        """Parse syslog message into TelemetryEvent"""
        pri_match = re.match(r"<(\d+)>(.+)", message)
        if pri_match:
            pri = int(pri_match.group(1))
            severity_num = pri % 8
            severity = self.SEVERITY_MAP.get(severity_num, "INFO")
            message = pri_match.group(2)
        else:
            severity = "INFO"
        
        cisco_match = self.CISCO_LOG_PATTERN.match(message)
        
        if cisco_match:
            groups = cisco_match.groupdict()
            
            if groups.get("severity"):
                severity_num = int(groups["severity"])
                severity = self.SEVERITY_MAP.get(severity_num, severity)
            
            return TelemetryEvent(
                source=addr[0],
                source_type="syslog",
                timestamp=datetime.now(),
                severity=severity,
                message=message,
                device=groups.get("hostname"),
                raw_data={
                    "facility": groups.get("facility"),
                    "mnemonic": groups.get("mnemonic"),
                    "original_message": groups.get("message"),
                    "source_ip": addr[0],
                    "source_port": addr[1],
                },
            )
        
        return TelemetryEvent(
            source=addr[0],
            source_type="syslog",
            timestamp=datetime.now(),
            severity=severity,
            message=message,
            raw_data={
                "source_ip": addr[0],
                "source_port": addr[1],
            },
        )


class SyslogProtocol(asyncio.DatagramProtocol):
    """Asyncio protocol for handling syslog UDP packets"""
    
    def __init__(self, message_handler: Callable):
        self.message_handler = message_handler
        self.logger = logging.getLogger("syslog_protocol")
    
    def connection_made(self, transport):
        self.transport = transport
    
    def datagram_received(self, data: bytes, addr: tuple):
        asyncio.create_task(self.message_handler(data, addr))
    
    def error_received(self, exc):
        self.logger.error(f"Syslog protocol error: {exc}")
