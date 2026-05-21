# Runbook: ACL Blocked Traffic

## Problem Description
Traffic is being denied by Access Control Lists (ACLs) on network devices.

## Symptoms
- Application connectivity failures
- Intermittent or complete packet drops
- Users reporting "cannot connect" to services
- ACL hit counters showing denies

## Quick Checks
1. Identify applied ACLs:
   ```
   show access-lists
   show ip interface <interface>
   ```

2. Check ACL hit counters:
   ```
   show access-lists <acl_name>
   ```

3. Verify traffic flow:
   - Source IP
   - Destination IP
   - Protocol and ports

## Root Cause Categories
1. **Missing Permit**: Required traffic not explicitly allowed
2. **Order Issue**: Deny rule before permit rule
3. **Wrong ACL Applied**: ACL on wrong interface or direction
4. **Implicit Deny**: Traffic caught by implicit deny at end

## Resolution Steps

### Identify the blocking rule:
```
show access-lists <acl_name>
! Look for deny entries with hit counts
```

### Add permit rule (if missing):
```
configure terminal
ip access-list extended <acl_name>
<sequence_number> permit <protocol> <source> <dest> [eq <port>]
end
```

### Fix rule order:
```
configure terminal
ip access-list extended <acl_name>
no <old_sequence>
<new_sequence> permit <protocol> <source> <dest>
end
```

### Verify ACL application:
```
show running-config interface <interface>
! Check:
! ip access-group <acl> in/out
```

## ACL Best Practices
1. Always put most specific rules first
2. Add remarks for documentation
3. Use sequence numbers with gaps (10, 20, 30)
4. Test changes in maintenance window

## Verification
```
show access-lists <acl_name>
! Verify hit counters on new permit rules

ping <destination>
traceroute <destination>
```

## Example - Allow HTTPS traffic:
```
ip access-list extended INBOUND_FILTER
 15 permit tcp any host 10.0.0.100 eq 443
```

## Prevention
- Document all ACL changes
- Use network management tools for ACL planning
- Regular ACL audits
- Test in lab before production
