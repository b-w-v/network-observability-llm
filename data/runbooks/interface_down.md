# Runbook: Interface Down Troubleshooting

## Problem Description
Network interface is in down state, causing connectivity loss.

## Symptoms
- Interface shows "down/down" or "administratively down"
- Traffic loss on the affected segment
- SNMP traps: linkDown
- Syslog: LINK-3-UPDOWN messages

## Quick Checks
1. Physical layer:
   - Check cable connection
   - Verify SFP/transceiver is properly seated
   - Check for LED status on ports

2. Administrative status:
   - `show interface <interface>`
   - Check if interface is shutdown

3. Protocol status:
   - `show interface status`
   - Verify speed/duplex settings

## Root Cause Categories
1. **Physical**: Cable fault, transceiver failure, port damage
2. **Administrative**: Interface manually shut down
3. **Configuration**: Speed/duplex mismatch, VLAN mismatch
4. **Remote side**: Peer device issue

## Resolution Steps

### If administratively down:
```
configure terminal
interface <interface>
no shutdown
end
write memory
```

### If speed/duplex mismatch:
```
configure terminal
interface <interface>
speed auto
duplex auto
end
```

### If physical issue:
1. Replace cable
2. Test with known-good transceiver
3. Try different port

## Verification
```
show interface <interface>
show interface status
ping <peer_ip>
```

## Prevention
- Enable interface monitoring
- Configure SNMP traps for link changes
- Regular hardware health checks
