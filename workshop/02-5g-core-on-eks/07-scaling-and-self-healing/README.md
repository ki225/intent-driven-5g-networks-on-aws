[Workshop 2 home](../README.md) · 07 · 15 min

# Explore scaling and self-healing

The city plans to add cameras. Before changing a 5G network function, observe what Kubernetes restores when a Pod disappears. Use the lab's disposable receiver so you can experiment without disrupting active subscriber state.

## 1. Observe resource use

Keep terminal A open from chapter 06 and the UE running in B. Open **terminal C** on the same host for metrics. If you use the self-paced stack, leave the API relay running in its own terminal.

Follow [Prepare terminal B](../03-deploy-5g-core/README.md#prepare-terminal-b) using **terminal C** as the new shell. Stop after checking the context and nodes. In **terminal A**, print the current run directory setting.

```bash
printf 'export RUN=%q\n' "${RUN:?}"
```

Paste the printed line into **terminal C**. Confirm that `test -d "$RUN" && echo "Run directory found"` succeeds. Repeat this setup for Run B because it uses a fresh directory.

Run the metrics block below in C once while idle. Start `measure_camera load` in terminal A, then repeat the block in C during the stream. Each sample gets its own directory. Metrics Server reports recent consumption over a window.

```bash
METRICS=$(mktemp -d "${RUN:?}/metrics.XXXXXX")
date -u | tee "${METRICS:?}/time.txt"
kubectl top nodes | tee "$METRICS/nodes.txt"
kubectl -n "$NS" top pods --containers | tee "$METRICS/containers.txt"
kubectl -n "$NS" get deployments
kubectl -n "$NS" get pods -l app=control-center -o wide
```

Compare UPF CPU and memory with the node totals. In the AWS console, open **CloudWatch → Log groups → /aws/eks/<cluster-name>/cluster** and inspect scheduler logs if available. The Terraform lab enables API and scheduler logs. For application logs, use `kubectl logs`.

## 2. Replace one receiver

Return to terminal A and wait until the test ends. Confirm the current context, namespace, and one receiver replica. Save its UID and delete only that lab Pod. The Deployment's ReplicaSet should create a replacement.

```bash
kubectl config current-context
echo "$NS"
kubectl -n "$NS" get pods -l app=control-center -o wide
```

Each trial selects the current receiver and verifies there is exactly one running, ready container. It restores the mapping before starting the clock. After replacement it records the new UID, updates the route and NAT rule, and starts the camera test. Keep the UE and UPF running.

```bash
current_receiver() {
  local row
  row=$(kubectl -n "$NS" get pods -l app=control-center --no-headers \
    -o 'custom-columns=NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP,READY:.status.containerStatuses[0].ready,DELETING:.metadata.deletionTimestamp') || return 1
  [[ -n "$row" && "$row" != *$'\n'* ]] || return 1
  read -r name uid ip ready deleting <<< "$row"
  [[ "$ready" == true && "$deleting" == '<none>' && "$ip" != '<none>' ]]
}

check_recovery() {
  unset SAMPLE RECOVERY
  local name uid ip ready deleting old_uid started observed
  RECOVERY=$(mktemp -d "${RUN:?}/replacement.XXXXXX") || return 1
  current_receiver || return 1
  old_uid=$uid
  unbind_receiver || return 1
  RX=$ip
  bind_receiver || return 1
  echo "$uid $RX" > "$RECOVERY/old.txt" || return 1
  started=$(date +%s)
  echo "$started" > "$RECOVERY/start.txt" || return 1
  kubectl -n "$NS" delete pod "${name:?}" --wait=false || return 1
  kubectl -n "$NS" wait --for=delete "pod/$name" --timeout=3m || return 1
  kubectl -n "$NS" rollout status deploy/control-center --timeout=3m || return 1
  kubectl -n "$NS" wait --for=condition=Ready pod -l app=control-center --timeout=3m || return 1
  observed=$(date +%s)
  current_receiver && [[ "$uid" != "$old_uid" ]] || return 1
  echo "$uid $ip" > "$RECOVERY/new.txt" || return 1
  echo "Observed Ready after $((observed - started)) s" | tee "$RECOVERY/ready.txt"
  unbind_receiver || return 1
  RX=$ip
  bind_receiver || return 1
  measure_camera recovery "$RECOVERY"
}
check_recovery
```

Compare `old.txt` and `new.txt` in `$RECOVERY`. The UID must change even if the IP stays the same.

| Where the trial stopped | How to retry |
| --- | --- |
| The API relay disconnected | Keep the incomplete logs. Restart the [chapter 01 relay](../01-eks-cluster/README.md#4-verify-the-cluster), verify `kubectl get nodes`, and check that the UE in B and the UPF are still running. Restore the [chapter 06 baseline](../06-city-traffic/README.md) and repeat the interrupted measurement. For a timed trial, start a fresh `check_recovery`. A lost management connection leaves the service outcome inconclusive. |
| Deletion, readiness, or mapping failed | Stop this trial. Wait for one Ready receiver with no terminating Pod. Check the UE and UPF as in [chapter 06](../06-city-traffic/README.md). Run `check_recovery` again to look up the current Pod, clear any saved mapping, and bind its IP before timing a **new** deletion. |
| Only the stream failed or missed its target | If the new UID and mapping are still valid, run `measure_camera recovery "$RECOVERY"`. This creates a fresh sample under the same trial and preserves its start time. |
| UE or UPF changed | Follow the corresponding recovery procedure in chapter 06. Verify a fresh baseline before starting another trial. |

## 3. Record the first passing test

Define this function first. It checks the current trial, the evidence marker, the time interval, and the receiver rate you enter.

```bash
record_pass() {
  local started finished rate unit divisor
  [[ -n "${RECOVERY:-}" && "${SAMPLE:-}" == "$RECOVERY"/recovery.* ]] || return 1
  [[ -f "$SAMPLE/stream-complete" && -s "$RECOVERY/new.txt" && ! -e "$RECOVERY/pass.txt" ]] || return 1
  started=$(cat "$RECOVERY/start.txt") || return 1
  finished=$(cat "$SAMPLE/end.txt") || return 1
  [[ "$started" =~ ^[0-9]+$ && "$finished" =~ ^[0-9]+$ ]] || return 1
  (( finished >= started )) || return 1
  read -rp 'Receiver rate with units, e.g. 1.17 Mbits/sec (blank to skip): ' rate unit || return 1
  [[ "$rate" =~ ^[0-9]+([.][0-9]+)?$ ]] || return 1
  case "$unit" in
    Mbits/sec|Mbit/s) divisor=1 ;;
    Kbits/sec|Kbit/s) divisor=1000 ;;
    *) return 1 ;;
  esac
  rate=$(LC_ALL=C awk -v r="$rate" -v d="$divisor" 'BEGIN {
    if (r / d < 1.0) exit 1
    print r / d
  }') || return 1
  echo "$SAMPLE" > "$RECOVERY/passing-sample.txt" || return 1
  echo "First passing test completed after $((finished - started)) s at $rate Mbit/s" > "$RECOVERY/pass.txt" || return 1
  cat "$RECOVERY/pass.txt"
}
```

Follow [chapter 06, step 3](../06-city-traffic/README.md#3-send-the-camera-stream) to verify the tunnel path and match the UDP peer IP, port, and receiver summary in both files for the replacement Pod. Test numbers can restart with a new Pod.

Copy the full 30-second **receiver** rate with its unit, such as `1.17 Mbits/sec`. The function converts `980 Kbits/sec` to 0.98 Mbit/s and rejects it because the target is at least 1.0 Mbit/s. It also rejects a number without a unit. Leave the prompt blank if the evidence is inconclusive.

```bash
record_pass || echo "No new pass recorded. Check the trial, evidence, timestamps, and rate."
```

The `stream-complete` file confirms the client and evidence capture commands succeeded. You still verify the path and read the receiver result. The guard rejects a stale sample, an incomplete client run, an invalid interval, or a second verdict for the same trial.

This interval includes detection, route updates, retries, and the full measurement window. It is an upper bound on time to a verified result. It cannot tell you the exact outage duration. If no attempt passes, record **no passing test**. Keep the readiness observation separate. Close the measurement before scaling.

## 4. Scale out and back

Remove the test mapping while `RX` still identifies the measured Pod. Scaling down could remove that Pod.

```bash
unbind_receiver
```

```bash
kubectl -n "$NS" scale deploy/control-center --replicas=2
kubectl -n "$NS" rollout status deploy/control-center --timeout=3m
kubectl -n "$NS" get pods -l app=control-center -o wide
```

Both receivers should use `edge-b`. The node group still has one worker. Each server has its own IP, and your single flow targets just one IP. To test aggregate capacity you would need independent flows and a way to assign them to receivers.

```bash
kubectl -n "$NS" scale deploy/control-center --replicas=1
kubectl -n "$NS" rollout status deploy/control-center --timeout=3m
kubectl -n "$NS" get pods -l app=control-center -o wide
```

Wait for a single running receiver. If you want another traffic sample, refresh `RX` with `RX=$(receiver_ip)`, run `bind_receiver`, and use `measure_camera after-scale`. Keep that sample outside the recovery interval.

## 5. Apply the lesson to the core

Would adding a second UPF replica automatically split the camera session?

<details><summary>Show answer</summary>

No. The SMF selects a UPF and programs per-session rules over N4. The gNB sends encapsulated packets to the selected endpoint. Additional replicas need explicit discovery, selection, and a session continuity strategy. AMF and SMF recovery also depends on signaling and state. Keep the lab's network function replica counts unchanged.

</details>

**Checkpoint** — Show the replacement UID, the two-replica observation, and a receiver result after recovery. Explain which evidence confirms the service works again.

[← Previous](../06-city-traffic/README.md) · [Next · Compare EC2 and EKS →](../08-deployment-comparison/README.md)
