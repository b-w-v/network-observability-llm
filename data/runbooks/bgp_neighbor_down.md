# Runbook: BGP Neighbor Down

## Problem Description
BGP session with a neighbor has gone down, potentially causing routing issues.

## Symptoms
- BGP neighbor state is not "Established"
- Routes learned from peer are withdrawn
- Traffic blackholing or sub-optimal routing
- Syslog: BGP-5-ADJCHANGE messages

## Quick Checks
1. Verify neighbor state:
   ```
   show ip bgp summary
   show ip bgp neighbors <neighbor_ip>
   ```

2. Check physical connectivity:
   ```
   ping <neighbor_ip>
   traceroute <neighbor_ip>
   ```

3. Verify TCP session:
   ```
   show ip bgp neighbors <neighbor_ip> | include BGP state
   ```

## Root Cause Categories
1. **Connectivity**: Physical link or intermediate network issue
2. **Configuration**: Incorrect peer IP, AS number, or update-source
3. **Authentication**: MD5 password mismatch
4. **Hold Timer**: Session timeout due to CPU/memory issues
5. **Policy**: Route filters blocking all prefixes

## Resolution Steps

### Connectivity Issue:
1. Verify physical path is up
2. Check intermediate devices
3. Confirm update-source is reachable

### Configuration Mismatch:
```
show running-config | section router bgp
! Verify:
! - Correct neighbor IP
! - Correct remote-as
! - update-source is correct
```

### Authentication Failure:
```
configure terminal
router bgp <as_number>
neighbor <ip> password <correct_password>
end
clear ip bgp <neighbor_ip> soft
```

### Hold Timer Expiry:
1. Check device CPU: `show processes cpu`
2. Check device memory: `show memory summary`
3. Consider adjusting timers:
```
router bgp <as_number>
neighbor <ip> timers 30 90
```

## Verification
```
show ip bgp summary
show ip bgp neighbors <neighbor_ip>
show ip route bgp
```

## Prevention
- Configure BFD for fast failure detection
- Enable BGP neighbor logging
- Monitor CPU/memory utilization
- Use route policy to prevent flapping
