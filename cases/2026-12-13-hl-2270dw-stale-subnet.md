# CASE: Brother HL-2270DW unreachable (stale 192.168.1.x)

- Date: 2026-12-13
- Hosts / gear: Brother HL-2270DW (`BRN30055C01D620`, MAC `30:05:5c:01:d6:20`); UniFi controller on `gmk` (Docker); live LAN site `61 dane` / UXG-Max
- Status: remediated

## 1. Symptoms

macOS CUPS queue `Brother_HL_2270DW_series` reports cannot connect / print fails. Printer still appears in Bonjour/IPP browse.

## 2. Evidences

- Live LAN is `192.168.88.0/24` (this Mac `192.168.88.44`, DNS/gateway `192.168.88.1`).
- `dns-sd` resolves `Brother HL-2270DW series._ipp._tcp` to `BRN30055C01D620.local.:631` with address **`192.168.1.41`**.
- ICMP/HTTP to `192.168.1.41` and `192.168.88.41` fail; Brother OUI never appears in local ARP on `.88`.
- UniFi mongo on `gmk` (`ace.user` / guest / rogue / device): **no** document for MAC `30:05:5c:01:d6:20`.
- Active site `k9uvz3yy` ("61 dane") corporate Default is `192.168.88.1/24`, DHCP `192.168.88.10`-`.254`.
- Orphan site `default` still has corporate Default `192.168.1.1/24` DHCP; Flex Mini `USMINI` still reports `192.168.1.253` (another stale `.1` host).

**Anti-evidence:** Not a dead printer radio -- mDNS/IPP service is actively advertised. Not a CUPS-only misconfig -- IP family mismatch makes unicast to the advertised address unroutable from `.88` clients. Not "missing from UniFi because offline" in the simple sense -- L2 multicast works while the station is absent from the controller client DB (not associated / not leased on the live site).

## 3. Analysis

After the LAN moved from `192.168.1.0/24` to `192.168.88.0/24`, the HL-2270DW kept (or re-bound) **`192.168.1.41`**. Bonjour still works on the shared L2 segment, so the Mac finds the queue name, but CUPS then opens TCP to an address outside the Mac's subnet. The gateway cannot deliver that unicast back to a same-L2 host that is not in `192.168.88.0/24`, so the job fails as "cannot connect."

## 4. Remediation

Power-cycle alone does nothing while Boot Method is STATIC. Reach the stuck host on same L2 with a temporary Mac alias (`ifconfig en0 alias 192.168.1.2 netmask 255.255.255.0`), open the print-server UI (`admin` / `access`), set wireless Boot Method to **AUTO** (or DHCP), submit, then restart the print server. **Why:** AUTO/DHCP makes the printer ask UniFi for an address on `192.168.88.0/24`, so Bonjour and CUPS match the live LAN.

Done 2026-12-13: wireless set to AUTO; lease became `192.168.88.169` (MAC `00:80:92:a7:96:c6`, hostname `BRW008092A796C6`). Remove the alias afterward. Optional: clean up orphan site `default` `192.168.1.1/24` and `USMINI` at `.1.253`.

## Discussion

Cousin failure: any sticky IoT/printer with a hard-coded or unreleased `192.168.1.x` after the UniFi cutover. mDNS "found" does not mean reachable.
