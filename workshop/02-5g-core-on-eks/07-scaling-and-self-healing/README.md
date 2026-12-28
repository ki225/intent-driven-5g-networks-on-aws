[Workshop 2 home](../README.md) · 07 · 15 min

# Explore scaling and self-healing

The city plans to add cameras. Before changing a 5G network function, observe what Kubernetes restores when a Pod disappears. Use the lab's disposable receiver so you can experiment without disrupting active subscriber state.

## 1. Observe resource use

In terminal A, collect a baseline. For a sample under load, repeat the iperf3 command from chapter 06 while running `kubectl top` in a third shell with the lab kubeconfig and namespace. Record the sampling time. Metrics Server reports recent consumption over a window.

```bash
kubectl top nodes | tee "$RUN/nodes.txt"
kubectl -n "$NS" top pods --containers | tee "$RUN/containers.txt"
kubectl -n "$NS" get deployments
kubectl -n "$NS" get pods -l app=control-center -o wide
```

Compare UPF CPU and memory with the node totals. In the AWS console, open **CloudWatch → Log groups → /aws/eks/<cluster-name>/cluster** and inspect scheduler logs if available. The Terraform lab enables API and scheduler logs. For application logs, use `kubectl logs`.

## 2. Replace one receiver

Wait until the test ends. Confirm the current context, namespace, and one receiver replica. Save its UID and delete only that lab Pod. The Deployment's ReplicaSet should create a replacement.

```bash
kubectl config current-context
echo "$NS"
old=$(kubectl -n "$NS" get pod -l app=control-center -o jsonpath='{.items[0].metadata.name}')
kubectl -n "$NS" get pod "$old" -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP'
```

```bash
kubectl -n "$NS" delete pod "${old:?}"
kubectl -n "$NS" rollout status deploy/control-center --timeout=3m
kubectl -n "$NS" get pods -l app=control-center -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP,READY:.status.containerStatuses[0].ready'
kubectl -n "$NS" logs deploy/control-center
```

Identify a new UID and check that iperf3 is listening. A replacement may get another IP. Kubernetes restores the desired replica count. Any active iperf3 connection would still have ended.

## 3. Scale out and back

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

Wait for a single running receiver. Remove the earlier test mapping before reusing its old address.

```bash
upf iptables -t nat -D POSTROUTING "${rule[@]}"
ue ip route del "$RX/32" dev ueTun0
```

Repeat chapter 06 with a fresh `RX` to verify application recovery. Save the original results first or change `RUN` to a new private directory. Record the time from deletion to the first passing receiver test separately from Pod readiness.

## 4. Apply the lesson to the core

Would adding a second UPF replica automatically split the camera session?

<details><summary>Show answer</summary>

No. The SMF selects a UPF and programs per-session rules over N4. The gNB sends encapsulated packets to the selected endpoint. Additional replicas need explicit discovery, selection, and a session continuity strategy. AMF and SMF recovery also depends on signaling and state. Keep the lab's network function replica counts unchanged.

</details>

**Checkpoint** — Show the replacement UID, the two-replica observation, and a receiver result after recovery. Explain which evidence confirms the service works again.

[← Previous](../06-city-traffic/README.md) · [Next · Compare EC2 and EKS →](../08-deployment-comparison/README.md)
