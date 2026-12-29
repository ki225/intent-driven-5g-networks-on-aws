[Workshop 1 home](../README.md) · 04 · 15 min

# Send traffic for the city camera scenario

The camera at intersection A has a UE address. Now send 30 seconds of simulated video traffic and decide whether the control center receives enough data to accept the service.

**Test conditions** — Send UDP traffic upstream at a target rate of 1.2 Mbit/s. The receiver must average at least 1.0 Mbit/s over the full run. You'll use [iperf3](https://software.es.net/iperf/invoking.html) to generate a steady stream of packets, so you can complete the test without a camera or video file.

```text
Terminal A                                                     Terminal B
Camera → UE tunnel → Simulated gNB → UPF → Host bridge → Control center
         10.60.x.x                         docker-sbi    UDP 5201
```

## 1. Start the receiver at the control center

In **EC2 terminal B**, find the IPv4 address of the UPF's `docker-sbi` bridge. The receiver will listen only on that address.

```bash
ip -4 addr show dev docker-sbi
DN_IP=$(ip -o -4 addr show dev docker-sbi | awk 'NR==1 {split($4,a,"/"); print a[1]}')
echo "$DN_IP"
```

The default address is usually `10.0.10.1`. If no address appears, check the Compose network from chapter 02. Record the actual address, then start the server.

```bash
SERVER_LOG=$(mktemp "$HOME/camera-server.XXXXXX")
echo "Receiver log: $SERVER_LOG"
iperf3 -s -B "${DN_IP:?Missing bridge address}" -p 5201 --forceflush 2>&1 | tee "${SERVER_LOG:?}"
```

Leave terminal B open when you see `Server listening on 5201`. The iperf3 control connection uses TCP and the test stream uses UDP. Both protocols must be able to reach the receiver from the lab network.

## 2. Bind the sender to the camera's tunnel

In **EC2 terminal A**, paste the whole block including the braces. At the prompts, enter the interface name and UE address from chapter 03, then the receiver address from step 1. Omit the `/32` or `/24` prefix length.

```bash
{
  cd "$HOME/fru-compose"
  read -rp 'UE interface (e.g. ueTun0): ' UE_IF
  read -rp 'UE IPv4 (10.60.x.x): ' UE_IP
  read -rp 'Receiver IPv4 (e.g. 10.0.10.1): ' DN_IP
  UE_PID=$(docker inspect -f '{{.State.Pid}}' "$(docker compose ps -q ue)")
  sudo nsenter -t "${UE_PID:?UE container missing}" -n ip -4 addr show dev "$UE_IF"
  sudo nsenter -t "$UE_PID" -n ip route replace "$DN_IP/32" dev "$UE_IF" src "$UE_IP"
  sudo nsenter -t "$UE_PID" -n ip route get "$DN_IP" from "$UE_IP" oif "$UE_IF"
}
```

The `nsenter -n` command lets tools on the host use the free-ran-ue UE container's network namespace. The host route sends only the receiver address through the tunnel and disappears with the UE container. Check that the first output shows the UE address you entered and the route's `dev` field matches `$UE_IF`. If the route is unreachable or the interface differs, see the troubleshooting table below before continuing.

## 3. Send one uplink stream

Paste the entire block including the braces once in **terminal A**. Switch to **terminal B** to watch the amount of data arriving each second. Repeat the entire block for each attempt. Each run gets a private directory on the host. The iperf3 client requests a copy of the server output so the two reports stay together.

The [Compose startup script](https://github.com/free-ran-ue/fru-compose/blob/603040bc8f9fada6c0c2110f788f019e63909bdc/script/upf-iptables.sh) already translates traffic leaving the UPF. Read the `src` address and device from its route to the bridge. Inspect the existing rules in order. Leave those rules in place.

```bash
{
  RUN=$(mktemp -d "$HOME/camera-run.XXXXXX")
  echo "Evidence: ${RUN:?}"
  date -u | tee "$RUN/start.txt"
  docker compose images > "$RUN/images.txt"
  docker compose exec -T upf ip -4 route get "$DN_IP" | tee "$RUN/upf-route.txt"
  docker compose exec -T upf iptables -t nat -nvxL POSTROUTING --line-numbers | tee "$RUN/nat-before.txt"
  sudo nsenter -t "$UE_PID" -n iperf3 -c "$DN_IP" -p 5201 \
    -B "$UE_IP" --bind-dev "$UE_IF" \
    -u -b 1200K -l 1200 -t 30 -i 1 --get-server-output 2>&1 | tee "$RUN/camera.txt"
  date -u | tee "$RUN/end.txt"
  docker compose exec -T upf iptables -t nat -nvxL POSTROUTING --line-numbers | tee "$RUN/nat-after.txt"
}
```

| Option | Purpose |
| --- | --- |
| `-B` and `--bind-dev` | Bind to the UE address and tunnel interface to avoid the direct container network path. |
| `-u -b 1200K` | Send UDP traffic at a target rate of 1,200,000 bit/s. |
| `-l 1200` | Use 1,200 bytes per UDP datagram. |
| `-t 30 -i 1` | Run for 30 seconds and report every second. |
| `--get-server-output` | Return the receiver's output to terminal A after the test. |

## 4. Evaluate the service

Verify that the local source address in terminal A matches the UE address. Then read the full 30-second summary in terminal B. Match the reports by time and port. The receiver's peer should match the UPF route's `src` on the bridge network. If it differs, mark the path unverified and investigate before scoring the run.

Compare the first matching MASQUERADE rule in both snapshots. A broader rule can match first. NAT counters reflect new connections and can include other flows, so they cannot establish throughput or prove the camera path alone.

The following example shows a simplified summary. Your measurements will vary.

```text
Interval          Bitrate         Jitter      Lost/Total Datagrams
0.00-30.00 sec    1.20 Mbits/sec  0.000 ms      0/3750 (0%)      sender
0.00-30.00 sec    1.19 Mbits/sec  0.340 ms     30/3750 (0.8%)    receiver
```

**The sample passes.** The receiver averaged 1.19 Mbit/s, above the 1.0 Mbit/s target. Only throughput determines the verdict in this lab. Keep loss and jitter for later analysis. A single peak reading or the sender's rate cannot establish the result for the full run.

Record your run below. If iperf3 reports Kbit/s, use 1,000 Kbit/s = 1 Mbit/s.

| Time (UTC) | UE address / interface | Sender rate | Receiver rate | Loss | Verdict and reason | Next step |
| --- | --- | ---: | ---: | ---: | --- | --- |
| Your run | | | | | | |

## Check your understanding

Three cameras each attempt to send 1.2 Mbit/s. Which installations can the control center accept under the same criteria?

| Intersection | Sender | Receiver | Evidence |
| --- | ---: | ---: | --- |
| A | 1.20 Mbit/s | 1.00 Mbit/s | Full 30 seconds |
| B | 1.20 Mbit/s | 950 Kbit/s | Full 30 seconds |
| C | 1.20 Mbit/s | No summary | Sender log only |

<details>
<summary>Show answer</summary>

A passes exactly at the threshold. Leave its configuration in place. B fails because 950 Kbit/s is 0.95 Mbit/s. Keep that baseline and investigate where the stream lost throughput. C is inconclusive. Repeat the test and capture the receiver report before changing the network. A missing measurement is different from a measured rate of zero.

</details>

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Session Manager disconnected | Reconnect to the same host and account as in [chapter 01](../01-environment-setup/README.md). In B, check `ss -ltnp 'sport = :5201'` before starting another listener. If the original receiver stopped, repeat step 1. In A, repeat step 2 to restore the shell variables. Keep any partial logs and start a fresh 30-second test. |
| The UPF restarted or changed address | Stop the test and save the logs. On this dedicated lab, run `docker compose stop ue gnb`. Verify the UPF still has the N3 address `10.0.1.5` expected by the SMF and gNB. Once it is ready, run `docker compose restart smf` and verify PFCP association in the SMF logs. Reconnect the gNB in [chapter 02](../02-deploy-5g-core/README.md), start one UE and confirm a fresh PDU session in [chapter 03](../03-5g-connectivity/README.md), then refresh the PID, addresses, and route before retesting. |
| Missing interface, source address, or PID | After a UE container restart, repeat [chapter 03, steps 3–4](../03-5g-connectivity/README.md). Check `docker compose top ue` first. Start the simulator only if absent. Verify registration and the PDU session, then repeat step 2 here with the current PID, UE address, and tunnel to restore the host route before sending again. |
| Only `eth0` appears or the route lookup fails | Confirm the PDU session is active and inspect the free-ran-ue tunnel and routes. Keep the sender bound to the UE tunnel. |
| Connection refused or timed out | Check the listening address and port in B and the forwarding state of the UPF. Confirm that the TCP control connection succeeds. |
| Sender statistics appear without a receiver summary | Wait for the run to end. Check the time and UDP statistics in B. Verify that the UPF and host firewall allow the lab traffic. |

**Checkpoint** — You sent traffic through the UE tunnel and can explain the outcome using receiver measurements. A failed acceptance test is a valid result. Keep the original logs.

Press `Ctrl+C` in terminal B to stop the receiver. Save both summaries and leave the Compose services running for chapter 05. If you're leaving early, [clean up your resources](../06-cleanup/README.md).

[← Previous](../03-5g-connectivity/README.md) · [Next · Explore single-host deployment limits →](../05-deployment-limitations/README.md)
