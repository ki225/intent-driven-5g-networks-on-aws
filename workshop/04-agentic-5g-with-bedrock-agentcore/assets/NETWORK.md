# Live network setup

You need this only for `--live`. Replay mode does not touch a cluster.

The lab sends two uplinks through the Workshop 2 core at the same time:

| Flow | UE release | Subscriber MSIN | Receiver port |
| --- | --- | --- | --- |
| Ambulance | `fru` | `0000000001` | 5201 |
| Festival | `festival` | `0000000002` | 5202 |

Each UE offers 6 Mbit/s for 30 seconds. A Linux policer on the receiver drops UDP above a shared 8 Mbit/s. The action under test caps the festival UE's `ueTun0` egress at 1.2 Mbit/s.

> This is a lab Linux shaper. It is not a 5G QoS flow, a UPF policy or radio scheduling. `shared_drops` counts receiver policer drops, not UPF metrics. `ran_ready` only reports that the gNB Pod is Ready.

## Before you start

Complete Workshop 2 through chapter 06 on the three-worker lab, with free5GC and the `fru` release in the `free5gc` namespace. You need the `$CHARTS` checkout from Workshop 2 chapter 03, Bash, `kubectl`, `helm` and Python 3.10 or later. Run the commands from the repository root in a separate shell. Export the same `KUBECONFIG` and `CHARTS` paths as in Workshop 2. Keep the original Workshop 2 terminal open so its receiver mapping and cleanup variables stay intact.

```bash
export KUBECONFIG="${KUBECONFIG:?use the Workshop 2 lab kubeconfig}"
export CHARTS="${CHARTS:?path to the pinned chart checkout}"
export CTX=$(kubectl config current-context)
echo "${CTX:?no current lab context}"
W2=workshop/02-5g-core-on-eks/assets
W4=workshop/04-agentic-5g-with-bedrock-agentcore/assets
k() { kubectl --context "$CTX" -n free5gc "$@"; }
echo "$CTX"
git -C "$CHARTS" submodule status     # free-ran-ue must start with 9f116c6
k get pods -o wide
```

Stop if this is not your dedicated lab cluster. The operator needs permission to install the chart, patch the festival Deployment, create the receiver and exec into lab Pods. The workers must support `sch_ingress`, `cls_u32`, `act_police` and `sch_tbf`. Check that the workshop namespace allows the simulated UE and the NET_ADMIN sidecar. Do not change cluster-wide admission policy for this lab.

## 1. Add the second subscriber

In the Webconsole (Workshop 2 chapter 05, step 2), create `208930000000002` using the test authentication material in the pinned UE configuration, S-NSSAI (SST `1`, SD `010203`), IPv4 and DNN `internet`. Stop if this subscriber already belongs to another lab. Check that both test subscriptions and active sessions allow more than 6 Mbit/s uplink each. If a lower rate was provisioned, record the old values before changing the test subscription and re-establish registration and the PDU Session as in Workshop 2. Recheck addresses and routes.

## 2. Install the receiver and the festival UE

```bash
# Stop on any error. Do not adopt an existing receiver or Helm release.
k create -f "$W4/receiver.yaml"
k rollout status deploy/w4-receiver --timeout=3m

helm --kube-context "$CTX" install festival "$CHARTS/charts/free-ran-ue" -n free5gc \
  -f "$W2/radio.yaml" --set gnb.enabled=false \
  --set ue.configmap.name=festival-ue-configmap --wait --timeout 5m
k patch deploy/festival-freeranue-ue --patch-file "$W4/festival-shaper.yaml"
k rollout status deploy/festival-freeranue-ue --timeout=3m
k exec deploy/festival-freeranue-ue -c shaper -- tc -V
```

The patch replaces the festival Pod, so apply it before you start that UE. After a Helm upgrade, verify that the sidecar is still present.

## 3. Start both UE sessions

Keep the ambulance UE from Workshop 2 running. If it stopped, start it as in chapter 05, step 3. In another terminal, export the same `KUBECONFIG` and `CTX` as the first shell and start the festival UE with a copy of its configuration that uses MSIN `0000000002`:

```bash
kubectl --context "${CTX:?}" -n free5gc exec -it deploy/festival-freeranue-ue -c ue -- sh -ec '
  sed "/msin/s/0000000001/0000000002/" ./config/ue.yaml > /tmp/festival.yaml
  grep msin /tmp/festival.yaml | grep -q 0000000002
  exec ./free-ran-ue ue -c /tmp/festival.yaml -n 1'
```

Check `UE Registration finished` and then `PDU session establishment complete` for each UE. Leave both UE terminals open for the whole lab.

## 4. Route both flows through the UPF

In the first terminal:

```bash
upf() { k exec deploy/free5gc-helm-free5gc-upf-upf -c upf -- "$@"; }
RX=$(k get pod -l app=w4-receiver -o jsonpath='{.items[0].status.podIP}')
ue_ip() { k exec "deploy/$1-freeranue-ue" -c ue -- ip -o -4 addr show dev ueTun0 | awk '{split($4,a,"/"); print a[1]}'; }
nat_rule() { rule=(-s "${1:?}/32" -d "${RX:?}/32" -o eth0 -m comment --comment w4-lab -j MASQUERADE); }
bind_ue() {
  local ip; ip=$(ue_ip "$1"); echo "$1 ${ip:?} -> ${RX:?}"
  upf ip route get "$ip" | grep -w upfgtp || return 1
  k exec "deploy/$1-freeranue-ue" -c ue -- ip route add "$RX/32" dev ueTun0 src "$ip" || return 1
  nat_rule "$ip"
  upf iptables -t nat -C POSTROUTING "${rule[@]}" 2>/dev/null || upf iptables -t nat -I POSTROUTING 1 "${rule[@]}"
}
bind_ue fru && bind_ue festival
upf iptables -t nat -S POSTROUTING
```

Each `upf ip route get` must show `upfgtp`. If it does not, check the PDU Session and repeat the Workshop 2 routing checks before re-running `bind_ue`. Do not proceed with a failed binding. You should see two `w4-lab` rules above any broader MASQUERADE rule. Never flush the chain, and never run these commands on a worker.

## 5. Preflight

```bash
k get pods -l app=w4-receiver
k exec deploy/w4-receiver -c ambulance -- tc -s filter show dev eth0 ingress   # police rate 8Mbit
for r in fru festival; do
  k exec "deploy/$r-freeranue-ue" -c ue -- ip route get "$RX"                  # dev ueTun0
  k exec "deploy/$r-freeranue-ue" -c ue -- ping -I ueTun0 -c 3 "$RX"
done
k exec deploy/festival-freeranue-ue -c shaper -- tc qdisc show dev ueTun0      # no tbf yet
```

Then take one measurement. It clears a leftover Workshop 4 cap and sends test traffic for 30 seconds. Use an exclusive lab with no other controller running.

```bash
(cd "$W4" && python3 -B -c 'import sys, live
with live.Network(sys.argv[1]) as net: print(net.measure())' "$CTX")
```

Check that the UE clocks agree. The two 30-second UDP tests must start within two seconds of each other. Expect shared drops. Policing does not guarantee a fair split. If the ambulance already meets its target, keep that observation and use the accident replay to study the cap. `live.py` stops if a Pod is missing or duplicated, a route left `ueTun0`, the receiver did not see the UPF address, or the policer or cap changed.

| Symptom | What to check |
| --- | --- |
| `Receiver did not see the UPF` | Repeat step 4. |
| iperf3 connects but UDP gets nothing | UDP 5201 and 5202 from the UPF to the receiver, and GTP-U on N3. |
| `Topology changed` | A Pod or UE address changed. Repeat steps 3–5 as needed. |
| `Foreign qdisc on ueTun0` | Something else configured the tunnel. The lab leaves it in place; find its owner first. |

## Run and restore

Each run starts and ends with the festival uplink uncapped.

```bash
(cd "$W4" && python3 -B lab.py run --live --context "$CTX")
(cd "$W4" && python3 -B lab.py restore --live --context "$CTX")   # after an interrupted run
```

## Manual cleanup

Check the qdisc after restore. If restore failed, delete only the matching lab cap.

```bash
shaper() { k exec deploy/festival-freeranue-ue -c shaper -- tc qdisc "$@" ; }
if shaper show dev ueTun0 | grep -E '^qdisc tbf 4a: .*rate 1200Kbit '; then
  shaper del dev ueTun0 root handle 4a:
fi
shaper show dev ueTun0
```

Then remove the routes and NAT rules while the Pods still exist, using the terminal from step 4:

```bash
for r in fru festival; do
  nat_rule "$(ue_ip $r)"
  if upf iptables -t nat -C POSTROUTING "${rule[@]}"; then
    k exec "deploy/$r-freeranue-ue" -c ue -- ip route del "$RX/32" dev ueTun0
    upf iptables -t nat -D POSTROUTING "${rule[@]}"
  fi
done
upf iptables -t nat -S POSTROUTING | grep w4-lab
```

The last command should print nothing. If setup stopped after adding a host route but before tagging its NAT rule, inspect the exact destination with `ip route show exact "$RX/32"` inside that UE and remove only the route you added. If an address changed, a rule with the old address remains: copy its line, replace `-A` with `-D`, and run it with `upf iptables -t nat`.

Stop the festival UE with **Ctrl+C**. The ambulance UE belongs to Workshop 2; stop it too if you are finished. Then remove only the Workshop 4 resources. Deleting the receiver also removes the shared policer:

```bash
helm --kube-context "$CTX" uninstall festival -n free5gc
k delete -f "$W4/receiver.yaml"
```

Delete the second subscriber only if you created it. Restore any first-subscriber settings you changed. Remove the festival release before you rerun Workshop 3, which expects exactly one UE Pod.
