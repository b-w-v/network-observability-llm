# Runbook: High CPU Utilization

## Problem Description
Network device CPU utilization is abnormally high, potentially causing performance issues.

## Symptoms
- Slow CLI response
- Packet drops
- Protocol timeouts (BGP, OSPF, HSRP)
- Increased latency
- SNMP: CPU threshold traps

## Quick Checks
1. Check current CPU:
   ```
   show processes cpu sorted
   show processes cpu history
   ```

2. Identify top processes:
   ```
   show processes cpu | include [0-9]+ [0-9]+\.[0-9]+%
   ```

3. Check for spikes vs sustained:
   ```
   show processes cpu history
   ```

## Root Cause Categories
1. **Control Plane**: Routing protocol issues, excessive updates
2. **Data Plane**: Traffic punted to CPU (ACL logging, broadcast storm)
3. **Management Plane**: SNMP polling, logging, NTP
4. **Software Bug**: Known bugs causing high CPU
5. **Attack**: DDoS, control plane attack

## Resolution Steps

### If routing protocol related:
```
! Check for route instability
show ip route summary
show ip bgp summary
show ip ospf neighbor

! Consider dampening
router bgp <as>
bgp dampening
```

### If ACL logging related:
```
! Identify ACLs with logging
show access-lists | include log

! Remove unnecessary logging
ip access-list extended <acl>
no <sequence> permit ... log
<sequence> permit ... ! without log
```

### If SNMP related:
```
! Check SNMP polling
show snmp

! Rate limit SNMP
snmp-server queue-length 100
```

### If broadcast storm:
```
! Enable storm control
interface <interface>
storm-control broadcast level 10
storm-control action shutdown
```

## Emergency Actions
If device is unresponsive:
1. Access via console
2. Consider reload if critical

## Verification
```
show processes cpu sorted
show processes cpu history
show interfaces counters errors
```

## Prevention
- Enable CPU threshold alerts
- Configure Control Plane Policing (CoPP)
- Regular software upgrades
- Monitor with trending tools
