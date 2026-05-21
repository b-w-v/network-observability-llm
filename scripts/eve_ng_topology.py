#!/usr/bin/env python3
"""
EVE-NG Topology Generator and Exporter
Creates a topology file that can be imported into EVE-NG
"""
import json
import os
from typing import Any


def generate_eve_ng_topology() -> dict:
    """
    Generate EVE-NG compatible topology configuration.
    This creates a simple enterprise network topology for testing.
    """
    topology = {
        "name": "LLM_Network_Observability_Lab",
        "description": "Network topology for LLM-powered observability testing",
        "version": "1",
        "author": "Network Observability Project",
        "nodes": {},
        "networks": {},
        "configs": {},
    }
    
    node_id = 1
    
    for i in range(1, 3):
        topology["nodes"][str(node_id)] = {
            "name": f"core-rtr-0{i}",
            "type": "qemu",
            "template": "vios",
            "image": "vios-adventerprisek9-m.vmdk.SPA.157-3.M3",
            "cpu": 1,
            "ram": 512,
            "ethernet": 4,
            "console": f"telnet://0.0.0.0:{5000 + node_id}",
            "left": 400 + (i - 1) * 200,
            "top": 100,
            "config": f"core-rtr-0{i}",
        }
        node_id += 1
    
    for i in range(1, 3):
        topology["nodes"][str(node_id)] = {
            "name": f"dist-sw-0{i}",
            "type": "qemu",
            "template": "viosl2",
            "image": "vios_l2-adventerprisek9-m.vmdk.SSA.152-4.0.55.E",
            "cpu": 1,
            "ram": 512,
            "ethernet": 8,
            "console": f"telnet://0.0.0.0:{5000 + node_id}",
            "left": 300 + (i - 1) * 300,
            "top": 250,
            "config": f"dist-sw-0{i}",
        }
        node_id += 1
    
    for i in range(1, 3):
        topology["nodes"][str(node_id)] = {
            "name": f"access-sw-0{i}",
            "type": "qemu",
            "template": "viosl2",
            "image": "vios_l2-adventerprisek9-m.vmdk.SSA.152-4.0.55.E",
            "cpu": 1,
            "ram": 512,
            "ethernet": 8,
            "console": f"telnet://0.0.0.0:{5000 + node_id}",
            "left": 300 + (i - 1) * 300,
            "top": 400,
            "config": f"access-sw-0{i}",
        }
        node_id += 1
    
    topology["nodes"][str(node_id)] = {
        "name": "fw-01",
        "type": "qemu",
        "template": "asav",
        "image": "asav981.qcow2",
        "cpu": 1,
        "ram": 2048,
        "ethernet": 4,
        "console": f"telnet://0.0.0.0:{5000 + node_id}",
        "left": 600,
        "top": 100,
        "config": "fw-01",
    }
    node_id += 1
    
    topology["nodes"][str(node_id)] = {
        "name": "management-server",
        "type": "qemu",
        "template": "linux",
        "image": "linux-ubuntu-22.04.qcow2",
        "cpu": 2,
        "ram": 4096,
        "ethernet": 1,
        "console": f"telnet://0.0.0.0:{5000 + node_id}",
        "left": 100,
        "top": 250,
        "config": "mgmt-server",
    }
    
    topology["networks"] = {
        "1": {
            "name": "Core-Interconnect",
            "type": "bridge",
            "connections": [
                {"node": "1", "interface": 0},
                {"node": "2", "interface": 0},
            ],
        },
        "2": {
            "name": "Core1-to-Dist1",
            "type": "bridge",
            "connections": [
                {"node": "1", "interface": 1},
                {"node": "3", "interface": 0},
            ],
        },
        "3": {
            "name": "Core2-to-Dist2",
            "type": "bridge",
            "connections": [
                {"node": "2", "interface": 1},
                {"node": "4", "interface": 0},
            ],
        },
        "4": {
            "name": "Dist1-to-Access1",
            "type": "bridge",
            "connections": [
                {"node": "3", "interface": 1},
                {"node": "5", "interface": 0},
            ],
        },
        "5": {
            "name": "Dist2-to-Access2",
            "type": "bridge",
            "connections": [
                {"node": "4", "interface": 1},
                {"node": "6", "interface": 0},
            ],
        },
        "6": {
            "name": "Management",
            "type": "bridge",
            "connections": [
                {"node": "1", "interface": 3},
                {"node": "2", "interface": 3},
                {"node": "3", "interface": 7},
                {"node": "4", "interface": 7},
                {"node": "5", "interface": 7},
                {"node": "6", "interface": 7},
                {"node": "7", "interface": 3},
                {"node": "8", "interface": 0},
            ],
        },
    }
    
    topology["configs"] = {
        "core-rtr-01": generate_router_config("core-rtr-01", "192.168.100.1", is_core=True),
        "core-rtr-02": generate_router_config("core-rtr-02", "192.168.100.2", is_core=True),
        "dist-sw-01": generate_switch_config("dist-sw-01", "192.168.100.10"),
        "dist-sw-02": generate_switch_config("dist-sw-02", "192.168.100.11"),
        "access-sw-01": generate_switch_config("access-sw-01", "192.168.100.20"),
        "access-sw-02": generate_switch_config("access-sw-02", "192.168.100.21"),
        "fw-01": generate_fw_config("fw-01", "192.168.100.5"),
    }
    
    return topology


def generate_router_config(hostname: str, mgmt_ip: str, is_core: bool = False) -> str:
    """Generate Cisco IOS router configuration"""
    config = f"""!
hostname {hostname}
!
enable secret admin
!
username admin privilege 15 secret admin
!
ip domain-name lab.local
crypto key generate rsa modulus 2048
!
interface GigabitEthernet0/0
 description Core Interconnect
 ip address 10.0.0.{'1' if '01' in hostname else '2'} 255.255.255.0
 no shutdown
!
interface GigabitEthernet0/1
 description To Distribution Layer
 ip address 10.0.{'1' if '01' in hostname else '2'}.1 255.255.255.0
 no shutdown
!
interface GigabitEthernet0/3
 description Management Interface
 ip address {mgmt_ip} 255.255.255.0
 no shutdown
!
router ospf 1
 network 10.0.0.0 0.0.255.255 area 0
!
ip access-list extended INBOUND_FILTER
 permit tcp any any eq 22
 permit tcp any any eq 443
 permit icmp any any
 deny ip any any log
!
line vty 0 4
 login local
 transport input ssh
!
snmp-server community public RO
snmp-server enable traps
snmp-server host {mgmt_ip.rsplit('.', 1)[0]}.100 public
!
logging host {mgmt_ip.rsplit('.', 1)[0]}.100
logging trap informational
!
end
"""
    return config


def generate_switch_config(hostname: str, mgmt_ip: str) -> str:
    """Generate Cisco IOS switch configuration"""
    config = f"""!
hostname {hostname}
!
enable secret admin
!
username admin privilege 15 secret admin
!
ip domain-name lab.local
crypto key generate rsa modulus 2048
!
vlan 10
 name Users
vlan 20
 name Servers
vlan 100
 name Management
!
interface Vlan100
 ip address {mgmt_ip} 255.255.255.0
 no shutdown
!
interface GigabitEthernet0/0
 description Uplink
 switchport trunk encapsulation dot1q
 switchport mode trunk
 no shutdown
!
interface GigabitEthernet0/1
 description Downlink
 switchport trunk encapsulation dot1q
 switchport mode trunk
 no shutdown
!
interface range GigabitEthernet0/2-6
 description Access Ports
 switchport mode access
 switchport access vlan 10
 spanning-tree portfast
 no shutdown
!
interface GigabitEthernet0/7
 description Management
 switchport mode access
 switchport access vlan 100
 no shutdown
!
ip default-gateway 192.168.100.1
!
line vty 0 4
 login local
 transport input ssh
!
snmp-server community public RO
snmp-server enable traps
!
logging host 192.168.100.100
!
end
"""
    return config


def generate_fw_config(hostname: str, mgmt_ip: str) -> str:
    """Generate Cisco ASA configuration"""
    config = f"""!
hostname {hostname}
!
enable password admin
!
interface GigabitEthernet0/0
 nameif outside
 security-level 0
 ip address 10.0.0.5 255.255.255.0
 no shutdown
!
interface GigabitEthernet0/1
 nameif inside
 security-level 100
 ip address 10.0.10.1 255.255.255.0
 no shutdown
!
interface GigabitEthernet0/3
 nameif management
 security-level 100
 ip address {mgmt_ip} 255.255.255.0
 no shutdown
!
access-list OUTSIDE_IN permit tcp any host 10.0.10.100 eq 443
access-list OUTSIDE_IN deny ip any any log
!
access-group OUTSIDE_IN in interface outside
!
route outside 0.0.0.0 0.0.0.0 10.0.0.1
!
username admin password admin privilege 15
!
ssh 192.168.100.0 255.255.255.0 management
!
logging enable
logging host management 192.168.100.100
logging trap informational
!
snmp-server host management 192.168.100.100 community public
!
end
"""
    return config


def export_topology(output_dir: str = "eve_ng_export") -> None:
    """Export topology files for EVE-NG import"""
    os.makedirs(output_dir, exist_ok=True)
    
    topology = generate_eve_ng_topology()
    
    with open(f"{output_dir}/topology.json", "w") as f:
        json.dump(topology, f, indent=2)
    
    configs_dir = f"{output_dir}/configs"
    os.makedirs(configs_dir, exist_ok=True)
    
    for name, config in topology["configs"].items():
        with open(f"{configs_dir}/{name}.txt", "w") as f:
            f.write(config)
    
    readme = """# EVE-NG Lab Import Instructions

## Prerequisites
1. EVE-NG installed and running
2. Cisco IOSv and IOSvL2 images uploaded to EVE-NG
3. (Optional) ASAv image for firewall

## Import Steps

### Option 1: Manual Setup
1. Create a new lab in EVE-NG
2. Add nodes according to topology.json
3. Connect nodes as specified in the networks section
4. Apply configurations from the configs/ folder

### Option 2: API Import
```bash
# Using EVE-NG API
curl -X POST "http://<eve-ng-ip>/api/labs" \\
  -H "Content-Type: application/json" \\
  -d @topology.json
```

## Network Topology

```
                    [Internet]
                        |
                    [fw-01]
                        |
    [core-rtr-01]----[Core]----[core-rtr-02]
         |                          |
    [dist-sw-01]              [dist-sw-02]
         |                          |
    [access-sw-01]            [access-sw-02]
         |                          |
      [Users]                    [Users]
```

## Management Network
All devices have a management interface on 192.168.100.x:
- core-rtr-01: 192.168.100.1
- core-rtr-02: 192.168.100.2
- dist-sw-01: 192.168.100.10
- dist-sw-02: 192.168.100.11
- access-sw-01: 192.168.100.20
- access-sw-02: 192.168.100.21
- fw-01: 192.168.100.5
- Management Server: 192.168.100.100

## Credentials
- Username: admin
- Password: admin
- Enable: admin

## Testing the LLM System
1. Start the lab in EVE-NG
2. Wait for all devices to boot (check console)
3. Update config/devices.yaml with actual IPs if different
4. Run: python main.py
5. Open http://localhost:8000
"""
    
    with open(f"{output_dir}/README.md", "w") as f:
        f.write(readme)
    
    print(f"Topology exported to {output_dir}/")
    print(f"  - topology.json: Lab definition")
    print(f"  - configs/: Device configurations")
    print(f"  - README.md: Import instructions")


if __name__ == "__main__":
    export_topology()
