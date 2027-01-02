[Workshop 2 home](../README.md) · 06 · 15 min

# Generate smart city scenario traffic

The traffic camera at intersection A sends a steady UDP stream to the control center. Repeat [the EC2 traffic test](../../01-5g-core-on-ec2/04-city-traffic/README.md) with the receiver on `edge-b`. The city requires at least **1.0 Mbit/s at the receiver** over 30 seconds.

## 1. Start the control center

Leave the free-ran-ue UE running in terminal B. In terminal A, record each worker's site, Availability Zone, and instance type for the [comparison](../08-deployment-comparison/README.md). Deploy the [iperf3 receiver](../assets/receiver.yaml). Use one Pod IP so you can identify the exact destination of both the TCP control connection and UDP stream.

```bash
kubectl get nodes -L lab-site,topology.kubernetes.io/zone,node.kubernetes.io/instance-type | tee "${RUN:?}/nodes.txt"
kubectl -n "$NS" apply -f "$LAB/assets/receiver.yaml"
kubectl -n "$NS" rollout status deploy/control-center --timeout=3m
kubectl -n "$NS" get pods -l app=control-center -o wide
kubectl -n "$NS" logs deploy/control-center
receiver_ip() { kubectl -n "$NS" get pod -l app=control-center -o jsonpath='{.items[0].status.podIP}'; }
RX=$(receiver_ip)
ue() { kubectl -n "$NS" exec deploy/fru-freeranue-ue -c ue -- "$@"; }
upf() { kubectl -n "$NS" exec deploy/free5gc-helm-free5gc-upf-upf -c upf -- "$@"; }
camera_ip() { ue ip -o -4 addr show dev ueTun0 | awk '{split($4,a,"/"); print a[1]}'; }
UE_IP=$(camera_ip)
echo "Camera $UE_IP -> receiver $RX"
```

Check for a listening server on port 5201, a single receiver on `edge-b`, and the UE address from chapter 05. Stop if either address is missing.

## 2. Route only the test flow

A Pod can contact the receiver directly over the VPC. Force this destination through the UE tunnel. Check the UPF's forwarding setting and the return route to the UE.

```bash
upf cat /proc/sys/net/ipv4/ip_forward
upf ip link show upfgtp
upf ip route get "$UE_IP"
upf ip route get "$RX"
upf iptables -t nat -L POSTROUTING -n -v
```

Expect forwarding value `1`, `upfgtp` for the return path, and `eth0` toward the receiver. If the UPF has created `upfgtp` but lacks a UE route, run `upf ip route replace "$UE_IP/32" dev upfgtp` and repeat the lookup. If the interface or iptables tool is missing, check the UPF logs and image before continuing.

The VPC has no route to the UE pool. Use the `upf` function to translate only this UE and receiver pair inside the lab UPF Pod. The following functions add a host route in the UE Pod and put a tagged rule before any broader MASQUERADE rules. Keep the same terminal for chapter 07. Never run the iptables commands on a worker.

```bash
tag="camera-${RUN##*/}"
bind_receiver() {
  BOUND_RX=${RX:?}
  rule=(-s "${UE_IP:?}/32" -d "${RX:?}/32" -o eth0 -m comment --comment "$tag" -j MASQUERADE)
  ue ip route replace "$RX/32" dev ueTun0 src "$UE_IP" || return 1
  ue ip route get "$RX" from "$UE_IP" || return 1
  if upf iptables -t nat -C POSTROUTING "${rule[@]}" 2>/dev/null; then
    upf iptables -t nat -D POSTROUTING "${rule[@]}" || return 1
  fi
  upf iptables -t nat -I POSTROUTING 1 "${rule[@]}" || return 1
  upf iptables -t nat -nvxL POSTROUTING --line-numbers
}
unbind_receiver() {
  local rules route
  [[ -n "${BOUND_RX:-}" ]] || return 0
  rules=$(upf iptables -t nat -S POSTROUTING) || return 1
  if [[ "$rules" == *"$tag"* ]]; then
    upf iptables -t nat -D POSTROUTING "${rule[@]}" || return 1
  fi
  route=$(ue ip -4 route show exact "$BOUND_RX/32") || return 1
  if [[ " $route " == *" dev ueTun0 "* ]]; then
    ue ip route del "$BOUND_RX/32" dev ueTun0 || return 1
  fi
  unset BOUND_RX
}
bind_receiver
```

Confirm the UE route uses `ueTun0` and rule 1 has the lab tag and both addresses. Stop on errors. Never flush the chain. Call `unbind_receiver` before changing either address. It uses the saved mapping and skips a missing rule or route. If a command fails, stop and check connectivity and permissions before retrying.

## 3. Send the camera stream

Define the test once. Every call creates a separate directory under the placement's `RUN` folder from chapter 03. The test saves the completion timestamp immediately after iperf3 returns, before gathering logs. A successful command still needs a receiver verdict.

```bash
measure_camera() {
  unset SAMPLE
  local parent="${2:-${RUN:?}}"
  SAMPLE=$(mktemp -d "$parent/${1:?}.XXXXXX") || return 1
  echo "Evidence: $SAMPLE"
  upf iptables -t nat -nvxL POSTROUTING --line-numbers > "$SAMPLE/nat-before.txt" || return 1
  ue iperf3 -c "$RX" -p 5201 -B "$UE_IP" --bind-dev ueTun0 \
    -u -b 1200K -l 1200 -t 30 -i 1 --get-server-output 2>&1 | tee "$SAMPLE/camera.txt"
  local status="${PIPESTATUS[*]}"
  date +%s > "$SAMPLE/end.txt" || return 1
  kubectl -n "$NS" logs deploy/control-center --tail=45 | tee "$SAMPLE/receiver.txt"
  [[ "${PIPESTATUS[*]}" == "0 0" && -s "$SAMPLE/receiver.txt" ]] || return 1
  upf iptables -t nat -nvxL POSTROUTING --line-numbers > "$SAMPLE/nat-after.txt" || return 1
  kubectl -n "$NS" get pods -o wide | tee "$SAMPLE/placement.txt"
  [[ "${PIPESTATUS[*]}" == "0 0" && -s "$SAMPLE/placement.txt" ]] || return 1
  kubectl -n "$NS" get pods -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[*].imageID}{"\n"}{end}' > "$SAMPLE/images.txt" || return 1
  [[ -s "$SAMPLE/images.txt" && "$status" == "0 0" ]] || return 1
  grep -F "$tag" "$SAMPLE/nat-before.txt" || return 1
  grep -F "$tag" "$SAMPLE/nat-after.txt" || return 1
  touch "$SAMPLE/stream-complete"
}
```

Run the path check and record the average round-trip time (RTT).

```bash
PING_LOG=$(mktemp "$RUN/ping.XXXXXX")
ue ping -I ueTun0 -c 5 "$RX" | tee "${PING_LOG:?}"
```

If there are no replies, check the session in terminal B, both route lookups, and the ICMP policy. Keep the tunnel binding in place.

```bash
measure_camera baseline && echo "Baseline saved in $SAMPLE"
```

The offered load is 1.2 Mbit/s with 1,200-byte datagrams. The last 45 lines in `receiver.txt` can include an earlier result and a listening message for the next test. Match the current sample before recording a result.

1. In `$SAMPLE/camera.txt`, find `Server output:`. Note the peer IP and port after `connected to` on the UDP line. The port in `Accepted connection` belongs to the TCP control connection.
2. Find the same UDP peer IP and port in `$SAMPLE/receiver.txt` for that receiver Pod. Compare the two server views because NAT can change the client's address and port. Check the peer against the UPF Pod IP in `placement.txt`. Discard a run that shows the UE Pod's VPC address.
3. Match the full 30-second `receiver` summary in both files. If both show a test number, check it too. The first server report can omit the number. If the server output is missing or the match is uncertain, mark the test inconclusive.

Compare the tagged rule's counters for new connections. NAT counts connection setup, so these counters cannot measure the stream's packet count or bitrate. If they stay flat, inspect rule order, addresses, and the peer, then retry with a fresh connection. Keep the verdict inconclusive if you cannot verify the path.

If the TCP control connection works but UDP fails, check UDP 5201 and GTP-U on N3.

## 4. Decide whether the stream passes

Copy the full-run **receiver** bitrate, jitter, and lost/total datagrams to the [worksheet](../08-deployment-comparison/README.md). A receiver result of 980 Kbit/s is 0.98 Mbit/s and fails, even when the sender reports 1.20 Mbit/s. Missing receiver data leaves the test inconclusive.

## 5. Handle address changes

### Only the UE restarts

Stop any active traffic. If the UE died during a timed recovery trial, discard that trial. Verify the gNB is still connected. In terminal B, confirm the previous process has exited before starting **one** UE with [chapter 05, steps 3–4](../05-ran-connectivity/README.md). Wait for a new registration and PDU session and match the assigned address to `ueTun0`. Restarting the process can remove the route even if the address stays the same.

In the original terminal A, remove the saved mapping before replacing the addresses. Wait for a single Ready receiver. Run each line in order and stop on failure.

```bash
unbind_receiver
UE_IP=$(camera_ip)
RX=$(receiver_ip)
echo "Current UE ${UE_IP:?} and receiver ${RX:?}"
upf ip route get "$UE_IP"
```

Check the return route as in step 2, including the `upfgtp` route if needed. Run `bind_receiver` again, confirm the tunnel route and tagged NAT rule, then repeat the ping and `measure_camera baseline` checks in step 3. Start a new timed trial only after verifying the path.

### Other replacements

- **Receiver only.** Use the replacement sequence in [chapter 07](../07-scaling-and-self-healing/README.md). The PDU session can stay up.
- **UPF replacement or IP change.** Stop the test and the UE process in terminal B. Record the old endpoint. A new UPF loses the forwarding rules, and the SMF and gNB can still hold the old IP. On the dedicated lab, use [chapter 08, step 2](../08-deployment-comparison/README.md) to reset the releases **at the current site**. Keep `UPF_SITE` unchanged. This clears the test subscriber. Verify that the restarted SMF and gNB both resolve the current headless Service endpoint and check PFCP association and N2 setup again. Recreate the subscriber, register one UE, and establish a fresh PDU session. Recheck `ueTun0` and repeat this chapter from step 1 to rebuild the routes and NAT rule.

**Checkpoint** — Keep the baseline directory and the active receiver mapping for chapter 07.

[← Previous](../05-ran-connectivity/README.md) · [Next · Explore scaling and self-healing →](../07-scaling-and-self-healing/README.md)
