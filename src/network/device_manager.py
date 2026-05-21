"""Device Manager - Manages connections to multiple devices"""
import asyncio
import logging
from pathlib import Path
from typing import Any, Optional

import yaml

from .device import DeviceConfig, DeviceCredentials, NetworkDevice


class DeviceManager:
    """Manages multiple network device connections"""
    
    def __init__(self, config_path: Optional[str] = None):
        self.logger = logging.getLogger("device_manager")
        self.devices: dict[str, NetworkDevice] = {}
        self.device_configs: dict[str, dict] = {}
        
        if config_path:
            self.load_config(config_path)
    
    def load_config(self, config_path: str) -> None:
        """Load device inventory from YAML file"""
        path = Path(config_path)
        if not path.exists():
            self.logger.warning(f"Config file not found: {config_path}")
            return
        
        with open(path) as f:
            config = yaml.safe_load(f)
        
        for device_id, device_info in config.get("devices", {}).items():
            self.device_configs[device_id] = device_info
        
        self.logger.info(f"Loaded {len(self.device_configs)} device configurations")
    
    def get_device(self, device_name: str) -> Optional[NetworkDevice]:
        """Get or create a device connection"""
        device_name = self._resolve_device_name(device_name)
        
        if device_name in self.devices:
            return self.devices[device_name]
        
        if device_name not in self.device_configs:
            self.logger.warning(f"Device not found in inventory: {device_name}")
            return None
        
        config = self.device_configs[device_name]
        creds = config.get("credentials", {})
        
        device_config = DeviceConfig(
            hostname=config.get("hostname", device_name),
            ip=config["ip"],
            platform=config["platform"],
            device_type=config.get("device_type", "router"),
            credentials=DeviceCredentials(
                username=creds.get("username", "admin"),
                password=creds.get("password", "admin"),
                enable_password=creds.get("enable_password"),
            ),
            port=config.get("ports", {}).get("ssh", 22),
        )
        
        device = NetworkDevice(device_config)
        self.devices[device_name] = device
        return device
    
    def _resolve_device_name(self, name: str) -> str:
        """Resolve partial device names to full names"""
        name_lower = name.lower()
        
        if name_lower in self.device_configs:
            return name_lower
        
        for device_id in self.device_configs:
            if name_lower in device_id.lower():
                return device_id
        
        return name_lower
    
    async def connect_all(self) -> dict[str, bool]:
        """Connect to all configured devices"""
        results = {}
        
        async def connect_device(device_id: str):
            device = self.get_device(device_id)
            if device:
                success = await device.connect()
                results[device_id] = success
            else:
                results[device_id] = False
        
        await asyncio.gather(
            *[connect_device(d) for d in self.device_configs.keys()]
        )
        
        return results
    
    async def disconnect_all(self) -> None:
        """Disconnect from all devices"""
        for device in self.devices.values():
            await device.disconnect()
        self.devices.clear()
    
    async def get_device_status(self, device_name: str) -> dict:
        """Get comprehensive device status"""
        device = self.get_device(device_name)
        if not device:
            return {"error": f"Device not found: {device_name}"}
        
        try:
            await device.connect()
            
            info = await device.get_device_info()
            interfaces = await device.get_interfaces()
            
            up_interfaces = sum(
                1 for i in interfaces
                if isinstance(i, dict) and i.get("status") == "up"
            )
            
            return {
                "device": device_name,
                "connected": True,
                "info": info,
                "interfaces": {
                    "total": len(interfaces),
                    "up": up_interfaces,
                    "down": len(interfaces) - up_interfaces,
                    "details": interfaces,
                },
            }
            
        except Exception as e:
            self.logger.error(f"Error getting status for {device_name}: {e}")
            return {
                "device": device_name,
                "connected": False,
                "error": str(e),
            }
    
    async def get_interface_status(
        self,
        device_name: str,
        interfaces: Optional[list[str]] = None,
    ) -> dict:
        """Get interface status for a device"""
        device = self.get_device(device_name)
        if not device:
            return {"error": f"Device not found: {device_name}"}
        
        try:
            await device.connect()
            all_interfaces = await device.get_interfaces()
            
            if interfaces:
                filtered = [
                    i for i in all_interfaces
                    if isinstance(i, dict) and
                    any(iface.lower() in i.get("interface", "").lower()
                        for iface in interfaces)
                ]
                return {"device": device_name, "interfaces": filtered}
            
            return {"device": device_name, "interfaces": all_interfaces}
            
        except Exception as e:
            return {"device": device_name, "error": str(e)}
    
    async def check_connectivity(
        self,
        source_device: str,
        destination: str,
    ) -> dict:
        """Check connectivity from a device to a destination"""
        device = self.get_device(source_device)
        if not device:
            return {"error": f"Device not found: {source_device}"}
        
        try:
            await device.connect()
            result = await device.ping(destination)
            return {
                "source": source_device,
                **result,
            }
        except Exception as e:
            return {"source": source_device, "error": str(e)}
    
    async def execute_on_multiple(
        self,
        device_names: list[str],
        command: str,
    ) -> dict[str, Any]:
        """Execute a command on multiple devices"""
        results = {}
        
        async def run_on_device(name: str):
            device = self.get_device(name)
            if device:
                try:
                    await device.connect()
                    output = await device.send_command(command)
                    results[name] = {"success": True, "output": output}
                except Exception as e:
                    results[name] = {"success": False, "error": str(e)}
            else:
                results[name] = {"success": False, "error": "Device not found"}
        
        await asyncio.gather(*[run_on_device(n) for n in device_names])
        return results
    
    def list_devices(self) -> list[dict]:
        """List all configured devices"""
        return [
            {
                "id": device_id,
                "hostname": config.get("hostname", device_id),
                "ip": config.get("ip"),
                "platform": config.get("platform"),
                "role": config.get("role"),
                "connected": device_id in self.devices and self.devices[device_id].is_connected,
            }
            for device_id, config in self.device_configs.items()
        ]
