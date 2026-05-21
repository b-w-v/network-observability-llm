"""Tests for Network Simulator"""
import pytest
import asyncio

from src.network import NetworkSimulator


@pytest.fixture
def simulator():
    topology = {
        "devices": {
            "router1": {
                "hostname": "router1",
                "ip": "10.0.0.1",
                "platform": "cisco_ios",
            },
            "switch1": {
                "hostname": "switch1",
                "ip": "10.0.0.10",
                "platform": "cisco_ios",
            },
        }
    }
    return NetworkSimulator(topology)


class TestNetworkSimulator:
    @pytest.mark.asyncio
    async def test_get_device_status(self, simulator):
        status = await simulator.get_device_status("router1")
        
        assert status["device"] == "router1"
        assert status["status"] == "online"
        assert "cpu_usage" in status
        assert "memory_usage" in status
    
    @pytest.mark.asyncio
    async def test_get_interfaces(self, simulator):
        interfaces = await simulator.get_interfaces("router1")
        
        assert len(interfaces) > 0
        assert "interface" in interfaces[0]
        assert "status" in interfaces[0]
    
    @pytest.mark.asyncio
    async def test_get_routes(self, simulator):
        routes = await simulator.get_routes("router1")
        
        assert len(routes) > 0
        assert "prefix" in routes[0]
        assert "next_hop" in routes[0]
    
    @pytest.mark.asyncio
    async def test_ping(self, simulator):
        result = await simulator.ping("router1", "10.0.0.10")
        
        assert "success_rate" in result
        assert result["source"] == "router1"
        assert result["destination"] == "10.0.0.10"
    
    @pytest.mark.asyncio
    async def test_traceroute(self, simulator):
        result = await simulator.traceroute("router1", "10.0.0.10")
        
        assert "hops" in result
        assert result["completed"] is True
    
    def test_inject_fault(self, simulator):
        success = simulator.inject_fault("router1", "high_cpu")
        
        assert success is True
        assert simulator.device_state["router1"]["cpu_usage"] >= 85
    
    def test_inject_interface_down(self, simulator):
        success = simulator.inject_fault("router1", "interface_down")
        
        assert success is True
        state = simulator.device_state["router1"]
        first_interface = list(state["interfaces"].keys())[0]
        assert state["interfaces"][first_interface]["status"] == "down"
    
    def test_clear_faults(self, simulator):
        simulator.inject_fault("router1", "high_cpu")
        simulator.clear_faults("router1")
        
        assert simulator.device_state["router1"]["cpu_usage"] < 85


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
