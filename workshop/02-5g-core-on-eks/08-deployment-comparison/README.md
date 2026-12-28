[Workshop 2 home](../README.md) · 08 · 10 min

# Compare EC2 and EKS deployments

The city needs a recommendation for its next pilot. Use the same camera target for all deployments. Separate the effect of moving the UPF from the many changes involved in moving the entire lab from Compose to Kubernetes.

## 1. Record comparable evidence

Use the [single-host report](../../01-5g-core-on-ec2/04-city-traffic/README.md) and your files from chapter 06. Record the first complete run separately from any recovery test. Leave missing measurements blank.

| Measure | EC2 · single host | EKS · central UPF | EKS · edge-a UPF |
| --- | --- | --- | --- |
| Instance types, AZs, image IDs | | | |
| UE tunnel address and receiver peer | | | |
| Receiver Mbit/s over 30 s | | | |
| Lost / total UDP datagrams and jitter (ms) | | | |
| Mean ping RTT (ms) | | | |
| UPF CPU, memory, sample time | | | |
| Host or node utilization under load | | | |
| Recovery time to first passing test | | | |
| Pass, fail, or inconclusive | | | |

Keep the payload at 1,200 bytes and the offered load at 1.2 Mbit/s. Collect CPU and memory at the same point in the run. Record the units. For example, `250m` in Kubernetes represents one quarter of a CPU core. Compare like scopes and sampling windows. A Pod measurement excludes the other workloads on its node. Ping RTT includes the return path and differs from one-way camera delay.

## 2. Optional second run on the same cluster

Skip this section if you are following the reading path or already measured both profiles. Save Run A outside the cluster, including its placement and image IDs. This reset deletes the lab subscriber and active sessions. Verify the context and lab releases as in [chapter 09](../09-cleanup/README.md). Stop the UE in terminal B with **Ctrl+C**.

```bash
kubectl config current-context
helm list -n "$NS"
echo "Run A files in $RUN"
```

Only on your dedicated cluster, remove the application workloads. Keep the namespace, cluster, and chart checkout.

```bash
kubectl -n "$NS" delete -f "$LAB/assets/receiver.yaml" --wait
helm uninstall fru -n "$NS" --wait
helm uninstall free5gc-helm -n "$NS" --wait
kubectl -n "$NS" get pods
export UPF_SITE=edge-a
```

Wait until all lab Pods have gone. Resume at **[chapter 03, step 2](../03-deploy-5g-core/README.md)** to rebuild the Helm arguments and use a fresh results directory. Expect the UPF selector to read `edge-a`. Verify placement, recreate the subscriber, and repeat chapters 05–06. Return here with both reports. Check that the image IDs and other test conditions match before attributing a difference to placement.

## 3. Interpret an example

The following numbers are **fictional practice data**. They illustrate how to interpret a report.

| Layout | Receiver | UDP loss | Mean RTT | Decision |
| --- | ---: | ---: | ---: | --- |
| Single EC2 host | 1.19 Mbit/s | 0.8% | 2 ms | Pass |
| EKS, central UPF | 1.17 Mbit/s | 2.5% | 6 ms | Pass |
| EKS, edge-a UPF | 0.96 Mbit/s | 20% | 4 ms | Fail |

Which result would you investigate first?

<details><summary>Show answer</summary>

The edge placement misses the throughput target even with a shorter RTT. Check for CPU contention on the worker shared by the gNB, UE, and UPF. Compare loss, routes, image IDs, and repeat runs before assigning a cause. The single-host result cannot isolate the effect of Kubernetes because the topology and resources also changed.

</details>

## 4. Recommend a deployment

A single EC2 host gives the team a compact functional test. EKS adds managed Kubernetes control plane operations, independent scheduling, and replica reconciliation. It also adds cluster cost, worker image maintenance, and network configuration. Include cross-AZ transfer and idle worker capacity in a cost comparison.

**Checkpoint** — Write one recommendation supported by the receiver result and one unresolved question. Twenty simultaneous cameras would offer 24 Mbit/s before overhead. Test concurrent sessions and per-camera delivery before approving that rollout.

[← Previous](../07-scaling-and-self-healing/README.md) · [Next · Clean up resources →](../09-cleanup/README.md)
