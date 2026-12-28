[Workshop 1 home](../README.md) · 05 · 10 min

# Explore single-host deployment limits

The city wants to connect 20 cameras. Your team has one result from intersection A. Can you approve the rollout?

In this module, you'll inspect where the network runs, calculate the load from 20 cameras, and identify what a second experiment needs to measure. Keep the deployment running until chapter 06. If you're following the reading path, use the sample result from [chapter 04](../04-city-traffic/README.md).

## 1. Locate the workloads

In **terminal A**, check the host and the running services.

```bash
cd "$HOME/fru-compose"
hostname
docker compose ps
docker compose stats --no-stream
```

Find `gnb`, `ue`, `amf`, `smf`, and `upf`. The [Compose statistics](https://docs.docker.com/reference/cli/docker/compose/stats/) report CPU and memory usage by container. The iperf3 receiver ran directly on the EC2 host, so it has no container row.

```text
One EC2 instance
├── free-ran-ue containers   Camera UE and gNB
├── free5GC containers       AMF, SMF, UPF, and other core functions
└── Host process             Control center receiver during the test
```

All three parts share the same host. A busy traffic generator can compete with the UPF for CPU. If the instance fails, the sender, core, and receiver all go offline together.

> [!TIP]
> The receiver stopped at the end of chapter 04. A snapshot taken now describes the idle system. To observe the system under load, repeat [the traffic test](../04-city-traffic/README.md) in terminals A and B while running `docker compose stats` from the same project directory in a third session. Press `Ctrl+C` to stop watching. Save the receiver summary alongside your observations.

## 2. Estimate the load from 20 cameras

Assume every camera uses the same profile and sends at the same time. Calculate the application traffic before adding protocol overhead.

| Quantity | One camera | 20 cameras |
| --- | ---: | ---: |
| Target send rate | 1.2 Mbit/s | 24 Mbit/s |
| Minimum receive rate | 1.0 Mbit/s | 20 Mbit/s in total, with every camera at or above 1.0 Mbit/s |
| Test duration | 30 seconds | The same 30 seconds for all cameras |

The 24 Mbit/s figure is a load estimate. To approve the rollout, you need a receiver record for each simultaneous stream. Keep the UE identity, test interval, throughput, and loss together so that an aggregate result cannot hide an underserved camera.

## 3. Plan a comparison across hosts

Save the instance type, image versions, and chapter 04 report as your baseline. Then choose one question to investigate.

| Question | What this lab established | What to measure next |
| --- | --- | --- |
| Can all cameras share the available capacity? | One UE sent traffic through one UPF. | Increase concurrent UEs in steps. Compare each stream's throughput and loss with CPU and memory usage. |
| Would moving the UPF change the path? | The gNB, UPF, and receiver shared a host. | Hold the load constant, place the UPF on a separate host, verify the path, and measure round-trip time and throughput in both layouts. |
| What happens if a host fails? | Every component depends on the same instance. | For a separate recovery test, start timing at the interruption and immediately retest when the service returns. Record the first passing 30-second test completion separately from host readiness. Keep load changes outside this interval. |

### Where Amazon EKS can help

[Amazon EKS manages the Kubernetes control plane](https://docs.aws.amazon.com/eks/latest/best-practices/control-plane.html). With multiple worker nodes, you can use [Kubernetes node labels and placement rules](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) to place a UPF and the simulated radio workload on different hosts. This gives you a repeatable way to change placement while keeping the camera's traffic profile fixed.

You still need to configure the 5G data path and measure its behavior. A running replacement Pod alone cannot tell you whether a camera's session survived. No EKS cluster is required for this workshop.

## Check your understanding

The receiver reports 20.8 Mbit/s across 20 cameras. One camera averaged 0.8 Mbit/s. Can the city accept the service?

<details>
<summary>Show answer</summary>

No. The target applies to each camera. The total exceeds 20 Mbit/s, but one camera missed the 1.0 Mbit/s minimum. Identify that UE and compare its path and measurements with the other streams before choosing a remedy.

</details>

**Checkpoint** — You can explain the difference between estimated load and measured capacity, identify the shared host, and specify one follow-up experiment.

[← Previous](../04-city-traffic/README.md) · [Next · Clean up lab resources →](../06-cleanup/README.md)
