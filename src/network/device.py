"""Network Device Interface"""
import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Optional

from netmiko import ConnectHandler
from netmiko.exceptions import NetmikoAuthenticationException, NetmikoTimeoutException


@dataclass
class DeviceCredentials:
    username: str
    password: str
    enable_password: Optional[str] = None


@dataclass
class DeviceConfig:
    hostname: str
    ip: str
    platform: str
    device_type: str
    credentials: DeviceCredentials
    port: int = 22


class NetworkDevice:
    """Interface for interacting with network devices via SSH/Netconf"""
    
    PLATFORM_MAP = {
        "cisco_ios": "cisco_ios",
        "cisco_nxos": "cisco_nxos",
        "cisco_asa": "cisco_asa",
        "arista_eos": "arista_eos",
        "juniper_junos": "juniper_junos",
    }
    
    def __init__(self, config: DeviceConfig):
        self.config = config
        self.logger = logging.getLogger(f"device.{config.hostname}")
        self.connection = None
        self._connected = False
        
    async def connect(self) -> bool:
        """Establish SSH connection to device"""
        device_type = self.PLATFORM_MAP.get(
            self.config.platform,
            self.config.platform,
        )
        
        device_params = {
            "device_type": device_type,
            "host": self.config.ip,
            "username": self.config.credentials.username,
            "password": self.config.credentials.password,
            "port": self.config.port,
            "timeout": 30,
        }
        
        if self.config.credentials.enable_password:
            device_params["secret"] = self.config.credentials.enable_password
        
        try:
            self.connection = await asyncio.to_thread(
                ConnectHandler,
                **device_params,
            )
            self._connected = True
            self.logger.info(f"Connected to {self.config.hostname}")
            return True
            
        except NetmikoAuthenticationException as e:
            self.logger.error(f"Authentication failed for {self.config.hostname}: {e}")
            return False
            
        except NetmikoTimeoutException as e:
            self.logger.error(f"Timeout connecting to {self.config.hostname}: {e}")
            return False
            
        except Exception as e:
            self.logger.error(f"Failed to connect to {self.config.hostname}: {e}")
            return False
    
    async def disconnect(self) -> None:
        """Close SSH connection"""
        if self.connection:
            try:
                await asyncio.to_thread(self.connection.disconnect)
            except Exception:
                pass
            finally:
                self._connected = False
                self.connection = None
    
    async def send_command(
        self,
        command: str,
        expect_string: Optional[str] = None,
        use_textfsm: bool = True,
    ) -> Any:
        """Send a show command and return output"""
        if not self._connected:
            await self.connect()
        
        try:
            output = await asyncio.to_thread(
                self.connection.send_command,
                command,
                expect_string=expect_string,
                use_textfsm=use_textfsm,
            )
            return output
            
        except Exception as e:
            self.logger.error(f"Command failed on {self.config.hostname}: {e}")
            raise
    
    async def send_config_commands(
        self,
        commands: list[str],
        exit_config_mode: bool = True,
    ) -> str:
        """Send configuration commands"""
        if not self._connected:
            await self.connect()
        
        try:
            output = await asyncio.to_thread(
                self.connection.send_config_set,
                commands,
                exit_config_mode=exit_config_mode,
            )
            return output
            
        except Exception as e:
            self.logger.error(f"Config failed on {self.config.hostname}: {e}")
            raise
    
    async def get_interfaces(self) -> list[dict]:
        """Get interface status"""
        output = await self.send_command("show ip interface brief")
        
        if isinstance(output, list):
            return output
        
        interfaces = []
        for line in output.split("\n")[1:]:
            parts = line.split()
            if len(parts) >= 6:
                interfaces.append({
                    "interface": parts[0],
                    "ip_address": parts[1],
                    "status": parts[4],
                    "protocol": parts[5],
                })
        return interfaces
    
    async def get_interface_detail(self, interface: str) -> dict:
        """Get detailed interface information"""
        output = await self.send_command(f"show interface {interface}")
        return {"interface": interface, "output": output}
    
    async def get_routes(self) -> list[dict]:
        """Get routing table"""
        output = await self.send_command("show ip route")
        
        if isinstance(output, list):
            return output
        
        return [{"raw_output": output}]
    
    async def get_bgp_neighbors(self) -> list[dict]:
        """Get BGP neighbor status"""
        output = await self.send_command("show ip bgp summary")
        
        if isinstance(output, list):
            return output
        
        return [{"raw_output": output}]
    
    async def get_acls(self) -> list[dict]:
        """Get access control lists"""
        output = await self.send_command("show access-lists")
        
        if isinstance(output, list):
            return output
        
        return [{"raw_output": output}]
    
    async def get_running_config(self, section: Optional[str] = None) -> str:
        """Get running configuration"""
        command = "show running-config"
        if section:
            command += f" | section {section}"
        
        return await self.send_command(command, use_textfsm=False)
    
    async def get_device_info(self) -> dict:
        """Get device information (version, serial, etc.)"""
        output = await self.send_command("show version")
        
        if isinstance(output, list) and output:
            return output[0]
        
        return {"raw_output": output}
    
    async def ping(self, destination: str, count: int = 5) -> dict:
        """Ping from this device"""
        output = await self.send_command(
            f"ping {destination} repeat {count}",
            use_textfsm=False,
        )
        
        success_rate = 0
        if "Success rate is" in output:
            import re
            match = re.search(r"Success rate is (\d+) percent", output)
            if match:
                success_rate = int(match.group(1))
        
        return {
            "destination": destination,
            "success_rate": success_rate,
            "output": output,
        }
    
    async def traceroute(self, destination: str) -> dict:
        """Traceroute from this device"""
        output = await self.send_command(
            f"traceroute {destination}",
            use_textfsm=False,
        )
        return {"destination": destination, "output": output}
    
    @property
    def is_connected(self) -> bool:
        return self._connected
