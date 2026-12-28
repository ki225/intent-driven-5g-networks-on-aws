[Workshop 2 home](../README.md) · 07 · 15 min

# Explore scaling and self-healing

The city plans to add cameras. Before changing a 5G network function, observe what Kubernetes restores when a Pod disappears. Use the lab's disposable receiver so you can experiment without disrupting active subscriber state.

## 1. Observe resource use

Keep terminal A open from chapter 06. Collect a separate idle snapshot. For a sample under load, run `measure_camera load` in terminal A and run the metrics block below in a third shell during the stream. Use the lab kubeconfig, namespace, and the same `RUN` path there. Each sample gets its own directory. Metrics Server reports recent consumption over a window.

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
old=$(kubectl -n "$NS" get pod -l app=control-center -o jsonpath='{.items[0].metadata.name}')
kubectl -n "$NS" get pod "$old" -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP'
```

Run the following block once. It starts the clock just before requesting deletion. It waits for a new Ready Pod, removes the old mapping using the saved `RX`, then runs the same 30-second camera test against the replacement. Keep the UE and UPF running. A failure here warrants investigation before any scaling exercise.

```bash
check_recovery() {
  RECOVERY=$(mktemp -d "${RUN:?}/replacement.XXXXXX") || return 1
  local uid new_uid
  uid=$(kubectl -n "$NS" get pod "${old:?}" -o jsonpath='{.metadata.uid}') || return 1
  echo "$uid $RX" > "$RECOVERY/old.txt"
  started=$(date +%s)
  echo "$started" > "$RECOVERY/start.txt"
  kubectl -n "$NS" delete pod "$old" --wait=false || return 1
  kubectl -n "$NS" wait --for=delete "pod/$old" --timeout=3m || return 1
  kubectl -n "$NS" rollout status deploy/control-center --timeout=3m || return 1
  kubectl -n "$NS" wait --for=condition=Ready pod -l app=control-center --timeout=3m || return 1
  ready=$(date +%s)
  new_uid=$(kubectl -n "$NS" get pod -l app=control-center -o jsonpath='{.items[0].metadata.uid}') || return 1
  [[ -n "$new_uid" && "$new_uid" != "$uid" ]] || return 1
  unbind_receiver || return 1
  RX=$(receiver_ip) || return 1
  [[ -n "$RX" ]] || return 1
  echo "$new_uid $RX" > "$RECOVERY/new.txt"
  echo "Observed Ready after $((ready - started)) s" | tee "$RECOVERY/ready.txt"
  bind_receiver || return 1
  measure_camera recovery
}
check_recovery
```

Compare `old.txt` and `new.txt` in `$RECOVERY`. The UID must change even if the IP stays the same. If the test fails after the new mapping is verified, rerun only `measure_camera recovery`. Keep the original start time. Each attempt has a separate directory. If setup failed, correct it before starting a new trial.

## 3. Record the first passing test

Check the new peer, tunnel path, and full 30-second receiver average as in chapter 06. **Only after a verified result of at least 1.0 Mbit/s**, record the completion time for that attempt.

```bash
finished=$(cat "$SAMPLE/end.txt")
echo "First passing test completed after $((finished - started)) s" | tee "$RECOVERY/pass.txt"
echo "$SAMPLE" > "$RECOVERY/passing-sample.txt"
```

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
