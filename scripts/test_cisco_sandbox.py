#!/usr/bin/env python3
"""
Test script for Cisco DevNet Sandbox connectivity.
Run this to verify you can connect to the always-on sandbox devices.

Sandbox Info:
- Free, no reservation needed
- IOS XE on CSR1000v: sandbox-iosxe-latest-1.cisco.com
- Credentials: developer / C1sco12345
"""
import asyncio
import sys
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

sys.path.insert(0, '.')

from src.network.cisco_sandbox import CiscoSandboxManager, CiscoSandboxClient


async def main():
    print("=" * 60)
    print("Cisco DevNet Sandbox Connection Test")
    print("=" * 60)
    print()
    print("Testing connectivity to always-on sandbox devices...")
    print("These are FREE and don't require reservation!")
    print()
    
    manager = CiscoSandboxManager()
    
    print("1. Testing basic connectivity...")
    print("-" * 40)
    
    results = await manager.test_all_connections()
    
    all_ok = True
    for device, status in results.items():
        restconf_status = "✓" if status.get('restconf') else "✗"
        ssh_status = "✓" if status.get('ssh') else "✗"
        
        print(f"  {device}:")
        print(f"    Host: {status['host']}")
        print(f"    RESTCONF: {restconf_status}")
        print(f"    SSH: {ssh_status}")
        
        if status.get('hostname'):
            print(f"    Hostname: {status['hostname']}")
        
        if not status.get('restconf'):
            all_ok = False
        print()
    
    if not all_ok:
        print("⚠ Some connections failed. This might be due to:")
        print("  - Sandbox maintenance")
        print("  - Network connectivity issues")
        print("  - Missing dependencies (httpx, netmiko)")
        print()
        print("Install dependencies with: pip install httpx netmiko")
        return
    
    print("2. Fetching device information...")
    print("-" * 40)
    
    client = manager.get_client("csr1000v")
    
    info = await client.get_device_info()
    print(f"  Device: {info.get('hostname', 'unknown')}")
    print(f"  Status: {info.get('status', 'unknown')}")
    print()
    
    print("3. Fetching interfaces...")
    print("-" * 40)
    
    interfaces = await client.get_interfaces()
    
    if interfaces and "error" not in interfaces[0]:
        print(f"  Found {len(interfaces)} interfaces:")
        for iface in interfaces[:8]:
            status_icon = "🟢" if iface.get('status') == 'up' else "🔴"
            print(f"    {status_icon} {iface['name']}: {iface.get('status', 'unknown')}")
    else:
        print(f"  Error: {interfaces}")
    print()
    
    print("4. Sending show command via SSH...")
    print("-" * 40)
    
    output = await client.send_command("show ip interface brief")
    print("  show ip interface brief:")
    for line in output.split('\n')[:10]:
        print(f"    {line}")
    print()
    
    print("5. Getting CPU/Memory stats...")
    print("-" * 40)
    
    stats = await client.get_cpu_memory()
    if "error" not in stats:
        print(f"  CPU data available: {'cpu' in stats}")
        print(f"  Memory data available: {'memory' in stats}")
    else:
        print(f"  Stats retrieval: {stats.get('error', 'unknown error')}")
    print()
    
    print("=" * 60)
    print("Test Complete!")
    print("=" * 60)
    print()
    print("The Cisco Sandbox is ready for testing the LLM system.")
    print("Run 'python main.py' with your OpenAI API key to start.")
    print()
    print("Sandbox URLs:")
    print("  - https://devnetsandbox.cisco.com/")
    print("  - https://developer.cisco.com/docs/sandbox/")


if __name__ == "__main__":
    asyncio.run(main())
