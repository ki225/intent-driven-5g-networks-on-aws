[Workshop 2 home](../README.md) · 06 · 15 min

# Generate smart city scenario traffic

The traffic camera at intersection A sends a steady UDP stream to the control center. Repeat [the EC2 traffic test](../../01-5g-core-on-ec2/04-city-traffic/README.md) with the receiver on `edge-b`. The city requires at least **1.0 Mbit/s at the receiver** over 30 seconds.

## 1. Start the control center

Leave the free-ran-ue UE running in terminal B. In terminal A, deploy the [iperf3 receiver](../assets/receiver.yaml). Use one Pod IP so you can identify the exact destination of both the TCP control connection and UDP stream.

```bash
kubectl -n "$NS" apply -f "$LAB/assets/receiver.yaml"
kubectl -n "$NS" rollout status deploy/control-center --timeout=3m
kubectl -n "$NS" get pods -l app=control-center -o wide
kubectl -n "$NS" logs deploy/control-center
RX=$(kubectl -n "$NS" get pod -l app=control-center -o jsonpath='{.items[0].status.podIP}')
ue() { kubectl -n "$NS" exec deploy/fru-freeranue-ue -c ue -- "$@"; }
upf() { kubectl -n "$NS" exec deploy/free5gc-helm-free5gc-upf-upf -c upf -- "$@"; }
UE_IP=$(ue ip -o -4 addr show dev ueTun0 | awk '{split($4,a,"/"); print a[1]}')
echo "Camera $UE_IP -> receiver $RX"
```

Check for a listening server on port 5201, a single receiver on `edge-b`, and the UE address from chapter 05. Stop if either address is missing.

## 2. Route only the test flow

A Pod can contact the receiver directly over the VPC. Force this destination through the UE tunnel. Check the UPF's forwarding setting and the return route to the UE.

```bash
ue ip route replace "${RX:?}/32" dev ueTun0 src "${UE_IP:?}"
ue ip route get "$RX" from "$UE_IP"
upf cat /proc/sys/net/ipv4/ip_forward
upf ip link show upfgtp
upf ip route get "$UE_IP"
upf ip route get "$RX"
upf iptables -t nat -L POSTROUTING -n -v
```

Expect `ueTun0` for the camera, forwarding value `1`, `upfgtp` for the return path, and `eth0` toward the receiver. If the UPF has created `upfgtp` but lacks a UE route, run `upf ip route replace "$UE_IP/32" dev upfgtp` and repeat the lookup. If the interface or iptables tool is missing, check the UPF logs and image before continuing.

The VPC has no route to the UE pool. Translate this UE's source address to the UPF Pod address for this receiver only. Run the following **inside the lab UPF Pod** through the `upf` function. Never apply the rule on a worker.

```bash
rule=(-s "$UE_IP/32" -d "$RX/32" -o eth0 -j MASQUERADE)
upf iptables -t nat -C POSTROUTING "${rule[@]}" 2>/dev/null ||
  upf iptables -t nat -A POSTROUTING "${rule[@]}"
ue ping -I ueTun0 -c 5 "$RX" | tee "$RUN/ping.txt"
```

Record the average round-trip time (RTT). If there are no replies, check the session in terminal B, both route lookups, and the ICMP policy. Keep the tunnel binding in place.

## 3. Send the camera stream

```bash
ue iperf3 -c "$RX" -p 5201 -B "$UE_IP" --bind-dev ueTun0 \
  -u -b 1200K -l 1200 -t 30 -i 1 --get-server-output | tee "$RUN/camera.txt"
kubectl -n "$NS" logs deploy/control-center --tail=45 | tee "$RUN/receiver.txt"
upf iptables -t nat -L POSTROUTING -n -v
kubectl -n "$NS" get pods -o wide | tee "$RUN/placement.txt"
kubectl -n "$NS" get pods -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[*].imageID}{"\n"}{end}' > "$RUN/images.txt"
```

The offered load is 1.2 Mbit/s with 1,200-byte datagrams. Look for the UPF Pod's address as the receiver's peer and an increased NAT rule counter for new connections. If the peer is the UE Pod's VPC address, discard that run. If the TCP control connection works but UDP fails, check UDP 5201 and GTP-U on N3.

## 4. Decide whether the stream passes

Copy the full-run **receiver** bitrate, jitter, and lost/total datagrams to the [worksheet](../08-deployment-comparison/README.md). A receiver result of 980 Kbit/s is 0.98 Mbit/s and fails, even when the sender reports 1.20 Mbit/s. Missing receiver data leaves the test inconclusive.

**Checkpoint** — Save the evidence before replacing any Pods. The temporary routes and NAT rule live in the UE and UPF Pod network namespaces. If a Pod changes IP, repeat the path checks with fresh addresses.

[← Previous](../05-ran-connectivity/README.md) · [Next · Explore scaling and self-healing →](../07-scaling-and-self-healing/README.md)
