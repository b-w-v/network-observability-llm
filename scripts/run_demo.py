#!/usr/bin/env python3
"""
Run the Network Observability Demo
Works in simulation mode - no real devices needed!
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.network.simulator import NetworkSimulator


DEMO_TOPOLOGY = {
    "devices": {
        "csr1000v-1": {
            "hostname": "csr1000v-1",
            "ip": "10.10.20.48",
            "platform": "cisco_ios_xe",
            "device_type": "router",
            "role": "core",
        },
        "cat8000v-1": {
            "hostname": "cat8000v-1",
            "ip": "10.10.20.49",
            "platform": "cisco_ios_xe",
            "device_type": "router",
            "role": "distribution",
        },
        "nexus9000v-1": {
            "hostname": "nexus9000v-1",
            "ip": "10.10.20.50",
            "platform": "cisco_nxos",
            "device_type": "switch",
            "role": "datacenter",
        },
    },
    "topology": {
        "links": [
            {
                "source": "csr1000v-1",
                "source_interface": "GigabitEthernet1",
                "target": "cat8000v-1",
                "target_interface": "GigabitEthernet1",
                "link_type": "routed",
            },
            {
                "source": "cat8000v-1",
                "source_interface": "GigabitEthernet2",
                "target": "nexus9000v-1",
                "target_interface": "Ethernet1/1",
                "link_type": "trunk",
            },
        ]
    }
}


async def run_demo():
    print("=" * 60)
    print("Network Observability LLM - Demo Mode")
    print("=" * 60)
    print()
    print("Running with simulated Cisco devices:")
    print("  - CSR1000v (IOS XE Router)")
    print("  - Catalyst 8000v (IOS XE Router)")
    print("  - Nexus 9000v (NX-OS Switch)")
    print()
    
    simulator = NetworkSimulator(DEMO_TOPOLOGY)
    
    print("Device Status:")
    print("-" * 40)
    
    for device_id in DEMO_TOPOLOGY["devices"]:
        status = await simulator.get_device_status(device_id)
        print(f"  {device_id}:")
        print(f"    Status: {status['status']}")
        print(f"    CPU: {status['cpu_usage']}%")
        print(f"    Memory: {status['memory_usage']}%")
        print(f"    Uptime: {status['uptime_human']}")
        print()
    
    print("Interfaces (csr1000v-1):")
    print("-" * 40)
    
    interfaces = await simulator.get_interfaces("csr1000v-1")
    for iface in interfaces:
        status_icon = "🟢" if iface["status"] == "up" else "🔴"
        print(f"  {status_icon} {iface['interface']}: {iface['status']} - {iface['ip_address']}")
    print()
    
    print("Routing Table (csr1000v-1):")
    print("-" * 40)
    
    routes = await simulator.get_routes("csr1000v-1")
    for route in routes:
        print(f"  {route['prefix']} via {route['next_hop']} [{route['protocol']}]")
    print()
    
    print("Simulating Fault Injection:")
    print("-" * 40)
    
    simulator.inject_fault("csr1000v-1", "interface_down")
    print("  Injected: Interface down on csr1000v-1")
    
    interfaces = await simulator.get_interfaces("csr1000v-1")
    down_interfaces = [i for i in interfaces if i["status"] == "down"]
    print(f"  Down interfaces: {[i['interface'] for i in down_interfaces]}")
    print()
    
    simulator.clear_faults("csr1000v-1")
    print("  Cleared faults on csr1000v-1")
    print()
    
    print("=" * 60)
    print("Demo Complete!")
    print()
    print("To run the full LLM-powered system:")
    print("  1. Set OPENAI_API_KEY in .env")
    print("  2. Run: python main.py")
    print()
    print("For real Cisco devices, reserve a sandbox at:")
    print("  https://devnetsandbox.cisco.com/")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_demo())
