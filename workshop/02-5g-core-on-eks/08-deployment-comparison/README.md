[Workshop 2 home](../README.md) · 08 · 10 min

# Compare EC2 and EKS deployments

The city needs a recommendation for its next pilot. Use the same camera target for all deployments. Separate the effect of moving the UPF from the many changes involved in moving the entire lab from Compose to Kubernetes.

## 1. Record comparable evidence

Use the [single-host report](../../01-5g-core-on-ec2/04-city-traffic/README.md) and your files from chapter 06. Match the node names in each baseline's `placement.txt` to that run's `nodes.txt` for the instance types and Availability Zones. Read the container image IDs from `images.txt`. Record the first complete run separately from any recovery test. Leave missing measurements blank.

| Measure | EC2 · single host | EKS · central UPF | EKS · edge-a UPF |
| --- | --- | --- | --- |
| Instance types, AZs, image IDs | | | |
| UPF node and other workloads that changed nodes | N/A | | |
| UE tunnel address and receiver peer | | | |
| Receiver Mbit/s over 30 s | | | |
| Lost / total UDP datagrams and jitter (ms) | | | |
| Mean ping RTT (ms) | | | |
| UPF CPU, memory, sample time | | | |
| Host or node utilization under load | | | |
| Observed time to replacement Pod Ready (s) | N/A | | |
| Time to first verified 30-second test completion (s) | N/A | | |
| Pass, fail, or inconclusive | | | |

Keep the payload at 1,200 bytes and the offered load at 1.2 Mbit/s. Collect CPU and memory at the same point in the run. Record the units. For example, `250m` in Kubernetes represents one quarter of a CPU core. Compare like scopes and sampling windows. A Pod measurement excludes the other workloads on its node. Ping RTT includes the return path and differs from one-way camera delay.

**If you completed both placements**, compare the `NODE` column in the two baseline `placement.txt` files from chapter 06. Match workloads by function because Pod names can change. Confirm that the UPF moved from the central worker to the gNB's worker. Record any other services that moved, including those without site selectors. A single pair of measurements cannot establish that the UPF move caused a change in RTT or throughput. Repeat the test under comparable conditions before drawing that conclusion.

## 2. Reset the lab for another run

**To compare placement, complete both Run A (`central`) and Run B (`edge-a`).** If you have only the central baseline, use the reset below for Run B. If you stop after one run, report that placement's service result and leave the effect of moving the UPF unresolved. Once you have both runs or choose to stop, skip to step 3.

**Resetting after a UPF replacement in chapter 06?** Skip the Run A check and go to [Reset the workloads](#reset-the-workloads) at the current site.

Before starting Run B, keep a reference to Run A in terminal A. Chapter 03 will assign a new directory to `RUN`. Check the files for the completed baseline and keep any recovery measurements with them.

```bash
RUN_A=${RUN:?}
printf 'Run A evidence: %s\n' "$RUN_A"
ls "$RUN_A/nodes.txt" "$RUN_A"/baseline.*/{stream-complete,camera.txt,receiver.txt,placement.txt,images.txt}
```

Use the baseline directory with a `stream-complete` marker and all four reports. The reference lasts only for this shell session. Save the worksheet and the measurements you need outside temporary storage. Avoid copying the whole run directory because rendered manifests may contain Secrets.

### Reset the workloads

This reset deletes the lab subscriber and active sessions. Verify the context and lab releases as in [chapter 09](../09-cleanup/README.md). Stop the UE in terminal B with **Ctrl+C**.

```bash
kubectl config current-context
helm list -n "$NS"
echo "Current site: $UPF_SITE. Files: $RUN"
```

Only on your dedicated cluster, remove the application workloads. Keep the namespace, cluster, and chart checkout.

```bash
kubectl -n "$NS" delete -f "$LAB/assets/receiver.yaml" --wait
helm uninstall fru -n "$NS" --wait
helm uninstall free5gc-helm -n "$NS" --wait
kubectl -n "$NS" get pods
```

Wait until all lab Pods have gone. Choose the next placement.

- **Run B after a central baseline.** Run `export UPF_SITE=edge-a`.
- **Recovery after UPF replacement.** Leave `UPF_SITE` at the original site. Treat this as a fresh run and exclude the reset from receiver recovery timing.

Resume at **[chapter 03, step 2](../03-deploy-5g-core/README.md#2-inspect-the-release)** to rebuild the Helm arguments and use a fresh results directory. Expect the UPF selector to match `$UPF_SITE`. Verify placement, recreate the subscriber, and repeat chapters 05–06. For comparable recovery results, repeat **chapter 07, steps 1–3** on Run B before scaling. Leave unmeasured recovery rows blank. Return here with both reports. Check that the image IDs and other test conditions match before attributing a difference to placement.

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
