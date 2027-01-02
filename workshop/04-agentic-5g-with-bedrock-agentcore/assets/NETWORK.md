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

Complete [Workshop 2 through chapter 06](../../02-5g-core-on-eks/06-city-traffic/README.md) on the three-worker lab. If continuing from Workshop 3, finish any measurements and keep the cluster. If you removed it, recreate the Workshop 2 environment first.

If you lost the chart checkout or its `CHARTS` variable, repeat only the first block of [Get the charts](../../02-5g-core-on-eks/03-deploy-5g-core/README.md#1-get-the-charts) in Workshop 2 terminal A. Expect the existing `free5gc` namespace. Keep the running releases and namespace in place.

Use Bash on the same Linux or WSL host, with `kubectl`, Helm 3 and Python 3.10+. Keep the original terminal A, the first UE in B, and any private API relay running. In **Workshop 2 terminal A**, print these settings for the new terminals.

```bash
printf 'export KUBECONFIG=%q CHARTS=%q AWS_REGION=%q CTX=%q\n' \
  "${KUBECONFIG:?}" "${CHARTS:?}" "${REGION:?}" "${CLUSTER:?}"
if [[ -n ${AWS_PROFILE:-} ]]; then
  printf 'export AWS_PROFILE=%q\n' "$AWS_PROFILE"
else
  echo 'unset AWS_PROFILE'
fi
```

Save the printed lines privately for reconnection. Paste them in the **network**, **festival UE**, and **controller** terminals. If you use a role, use the same lab identity for Kubernetes. Leave the controller in Workshop 4's `assets` directory. Start the separate **network terminal** at the repository root. Keep it open through cleanup.

```bash
W2="$PWD/workshop/02-5g-core-on-eks/assets"
W4="$PWD/workshop/04-agentic-5g-with-bedrock-agentcore/assets"
k() { kubectl --context "$CTX" -n free5gc "$@"; }
aws sts get-caller-identity
kubectl config current-context
echo "${CTX:?expected Workshop 2 context}"
git -C "$CHARTS" submodule status     # free-ran-ue must start with 9f116c6
k get pods -o wide
```

Stop if this is not your dedicated lab cluster. The operator needs permission to install the chart, patch the festival Deployment, create the receiver and exec into lab Pods. The workers must support `sch_ingress`, `cls_u32`, `act_police` and `sch_tbf`. Check that the workshop namespace allows the simulated UE and the NET_ADMIN sidecar. Do not change cluster-wide admission policy for this lab.

## 1. Add the second subscriber

In the [Webconsole](../../02-5g-core-on-eks/05-ran-connectivity/README.md#2-add-the-camera-subscriber), create `208930000000002` using the test authentication material in the pinned UE configuration. Keep only SST `1`, SD `010203` and DNN `internet`. Leave static IPv4 disabled. Stop if this subscriber already belongs to another lab.

Check the `internet` DNN uplink AMBR on **both** test subscribers. Leave values of at least **6 Mbit/s** unchanged. If the first subscriber's limit is lower, record the original value. Follow [Workshop 3's subscriber recovery steps](../../03-intent-driven-5g-with-bedrock/01-environment-setup/README.md#3-check-the-live-network-aws-only) to remove the old mapping, change the limit and establish a fresh PDU session. Sign out and stop Webconsole forwarding when finished.

## 2. Install the receiver and the festival UE

```bash
k get deploy w4-receiver festival-freeranue-ue --ignore-not-found
helm --kube-context "$CTX" list -n free5gc --all --filter '^festival$'
```

Expect no matching Deployment or release. Stop on a lookup error or an existing resource. In the **network terminal**, create the receiver and wait for it to become ready.

```bash
k create -f "$W4/receiver.yaml"
k rollout status deploy/w4-receiver --timeout=3m
```

Continue only after the receiver is ready. Install the festival UE and add its traffic shaper. The patch runs only if Helm installs a new release successfully.

```bash
helm --kube-context "$CTX" install festival "$CHARTS/charts/free-ran-ue" -n free5gc \
  -f "$W2/radio.yaml" --set gnb.enabled=false \
  --set ue.configmap.name=festival-ue-configmap --wait --timeout 5m &&
  k patch deploy/festival-freeranue-ue --patch-file "$W4/festival-shaper.yaml" &&
  k rollout status deploy/festival-freeranue-ue --timeout=3m &&
  k exec deploy/festival-freeranue-ue -c shaper -- tc -V
```

Expect the `tc` version. Stop on any error and inspect the new release and Pod before retrying. The patch replaces the festival Pod, so apply it before you start that UE. After a Helm upgrade, verify that the sidecar is still present.

## 3. Start both UE sessions

Keep the ambulance UE from Workshop 2 running. If it stopped, start it as in chapter 05, step 3. In the **festival UE terminal**, confirm `kubectl config current-context` matches `$CTX`. Start the second UE with a copy of its configuration that uses MSIN `0000000002`.

```bash
kubectl --context "${CTX:?}" -n free5gc exec -it deploy/festival-freeranue-ue -c ue -- sh -ec '
  sed "/msin/s/0000000001/0000000002/" ./config/ue.yaml > /tmp/festival.yaml
  grep msin /tmp/festival.yaml | grep -q 0000000002
  exec ./free-ran-ue ue -c /tmp/festival.yaml -n 1'
```

Check `UE Registration finished` and then `PDU session establishment complete` for each UE. Leave both UE terminals open for the whole lab.

## 4. Route both flows through the UPF

### Define the route helpers

In the **network terminal**, define these functions. This block only sets up the shell. The helpers use a Bash array to track which routes belong to this lab.

```bash
upf() { k exec deploy/free5gc-helm-free5gc-upf-upf -c upf -- "$@"; }
ue_ip() { k exec "deploy/$1-freeranue-ue" -c ue -- ip -o -4 addr show dev ueTun0 | awk '{split($4,a,"/"); print a[1]}'; }
nat_rule() { rule=(-s "${1:?}/32" -d "${RX:?}/32" -o eth0 -m comment --comment w4-lab -j MASQUERADE); }
owns_route() {
  [[ ${owned_routes[$1]:-} == "$RX:$2" && " $3 " == *" dev ueTun0 "* && " $3 " == *" src $2 "* ]]
}
bind_ue() {
  local ip route
  ip=$(ue_ip "$1") || return 1
  echo "$1 ${ip:?} -> ${RX:?}"
  upf ip route get "$ip" | grep -w upfgtp || return 1
  route=$(k exec "deploy/$1-freeranue-ue" -c ue -- ip route show exact "$RX/32") || return 1
  if [[ -z $route ]]; then
    k exec "deploy/$1-freeranue-ue" -c ue -- ip route add "$RX/32" dev ueTun0 src "$ip" || return 1
    owned_routes[$1]="$RX:$ip"
  elif ! owns_route "$1" "$ip" "$route"; then
    echo "Unexpected route left untouched: $route" >&2
    return 1
  fi
  nat_rule "$ip"
  upf iptables -t nat -C POSTROUTING "${rule[@]}" 2>/dev/null || upf iptables -t nat -I POSTROUTING 1 "${rule[@]}"
}
```

### Bind the two UEs

Run this block during setup only. If you reopened the terminal for cleanup, [restore the original bindings](#reopen-the-network-terminal) instead.

```bash
declare -A owned_routes
RX=$(k get pod -l app=w4-receiver -o jsonpath='{.items[0].status.podIP}')
echo "Receiver: ${RX:?Expected the Workshop 4 receiver IP}"
bind_ue fru
bind_ue festival
upf iptables -t nat -S POSTROUTING
declare -p RX owned_routes
```

Check each result separately. Each `upf ip route get` must show `upfgtp`. If one fails, check the PDU session and repeat the Workshop 2 routing checks for that UE. Retry `bind_ue fru` or `bind_ue festival` in the same shell. Stop if you find an unfamiliar route. Confirm two `w4-lab` rules above any broader MASQUERADE rule. Never flush the chain or run these commands on a worker.

Save the two printed `declare` lines privately. Each entry in `owned_routes` records the receiver IP and the UE tunnel IP for one release. You will check these addresses before cleanup.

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

**[Next · Deploy the role agents in section 9](../README.md#9-deploy-the-role-agents-25-min)**. Run the live controller only after the cloud smoke test.

## Reopen the network terminal

If the network terminal closed, restore its settings before removing the cap or cleaning up.

1. Start Bash at the repository root. Paste the saved settings from [Before you start](#before-you-start). Repeat the network terminal block beginning with `W2=` to restore `W4` and `k`. Confirm the original AWS identity, Kubernetes context, and lab Pods.
2. Run only [Define the route helpers](#define-the-route-helpers). Skip the setup block that calls `bind_ue`.
3. Paste the two original `declare` lines saved in step 4 into the Bash prompt. These restore the original receiver address and the two recorded bindings without changing the network. If the records are unavailable, stop before deleting any routes or rules and verify ownership against the original lab records.

## Restore after an interrupted run

Return to the [network terminal](#reopen-the-network-terminal). Run this while the festival UE and shaper are still available.

```bash
(cd "$W4" && python3 -B lab.py restore --live --context "$CTX")
```

## Manual cleanup

Use the original [network terminal](#reopen-the-network-terminal) or restore its settings first. Check the qdisc after restore. If restore failed, delete only the matching lab cap.

```bash
shaper() { k exec deploy/festival-freeranue-ue -c shaper -- tc qdisc "$@" ; }
if shaper show dev ueTun0 | grep -E '^qdisc tbf 4a: .*rate 1200Kbit '; then
  shaper del dev ueTun0 root handle 4a:
fi
shaper show dev ueTun0
```

Then use the network terminal from step 4. Compare the current receiver and both UE tunnel addresses with your saved bindings. If they changed, stop and inspect the original routes and rules before proceeding.

```bash
k get pod -l app=w4-receiver -o wide
ue_ip fru
ue_ip festival
declare -p RX owned_routes
```

Remove the routes and NAT rules only for matching bindings while the Pods still exist.

```bash
unbind_ue() {
  local ip route
  ip=$(ue_ip "$1") || return 1
  [[ ${owned_routes[$1]:-} == "${RX:?}:${ip:?}" ]] || { echo "Check the original binding for $1"; return 1; }
  nat_rule "${ip:?}"
  route=$(k exec "deploy/$1-freeranue-ue" -c ue -- ip route show exact "${RX:?}/32") || return 1
  if [[ -n $route ]]; then
    owns_route "$1" "$ip" "$route" || { echo "Unexpected route left untouched: $route"; return 1; }
    k exec "deploy/$1-freeranue-ue" -c ue -- ip route del "$RX/32" dev ueTun0 src "$ip" || return 1
  fi
  if upf iptables -t nat -C POSTROUTING "${rule[@]}"; then
    upf iptables -t nat -D POSTROUTING "${rule[@]}" || return 1
  fi
  k exec "deploy/$1-freeranue-ue" -c ue -- ip route show exact "$RX/32"
}
unbind_ue fru
unbind_ue festival
upf iptables -t nat -S POSTROUTING
```

Each route check must succeed with no output. The final command must return the chain successfully with no `w4-lab` rules. A failed lookup leaves cleanup unverified. If an address changed or you lost the network shell, check the original addresses against the route and rule listings. Remove only entries you can identify as yours. For a stale NAT rule, copy its exact line, replace `-A` with `-D`, and run it with `upf iptables -t nat`.

Stop the festival UE with **Ctrl+C**. The ambulance UE belongs to Workshop 2; stop it too if you are finished. Then remove only the Workshop 4 resources. Deleting the receiver also removes the shared policer:

```bash
helm --kube-context "$CTX" uninstall festival -n free5gc --wait
k delete -f "$W4/receiver.yaml" --wait
helm --kube-context "$CTX" list -n free5gc --all
k get deploy,pods -o wide
```

Verify that `festival`, its UE Pod, and `w4-receiver` are gone. The festival UE Pod may briefly show `Terminating` even after Helm returns. Repeat `k get deploy,pods -o wide` until the Pod disappears before continuing. Workshop 3 expects exactly one UE Pod.

Return to the [Webconsole](../../02-5g-core-on-eks/05-ran-connectivity/README.md#2-add-the-camera-subscriber). Delete the second subscriber only if you created it. Restore any first-subscriber settings you changed. Verify both entries against your initial records, then sign out and stop Webconsole forwarding. Keep the API relay open until Workshop 2 workload cleanup. Continue with [cloud cleanup](CLOUD.md#tear-down).
