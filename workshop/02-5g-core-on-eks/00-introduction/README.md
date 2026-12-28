[Workshop 2 home](../README.md) · 00 · 10 min

# Why Amazon EKS for 5G Core?

In the single-host lab, a camera, a base station, a 5G core, and a receiver share one EC2 instance. That setup lets you check registration and throughput. To test how **placement** affects the camera, you need to control where those components run.

## 1. Follow the two control paths

AWS manages the [EKS control plane](https://docs.aws.amazon.com/eks/latest/best-practices/control-plane.html). Its Kubernetes API accepts deployment requests, and the scheduler places Pods on workers. Your team still manages the 5G core. The Access and Mobility Management Function (AMF) handles registration. The Session Management Function (SMF) establishes sessions and programs the UPF.

```mermaid
flowchart TB
  EKS["Amazon EKS control plane"] -. schedules Pods .-> C
  EKS -. schedules Pods .-> A
  EKS -. schedules Pods .-> B
  subgraph C["central · EC2"]
    AMF["AMF"] --- SMF["SMF"]
    SMF -. N4 .-> UPF["UPF · baseline"]
  end
  subgraph A["edge-a · EC2"]
    UE["Camera UE"] --> G["gNB"]
  end
  subgraph B["edge-b · EC2"]
    R["Control center"]
  end
  G -. N2 .-> AMF
  G -->|N3| UPF
  UPF -->|N6| R
```

Only the solid arrows from the UE through the gNB and UPF to the receiver carry camera traffic. The diagram shows the functions relevant to this experiment. Other free5GC services also run in the cluster.

## 2. Choose what to vary

| Question | Kubernetes mechanism | Evidence |
| --- | --- | --- |
| Where does each workload run? | Labels on managed node groups and Pod node selectors | Compare Pod names, node names, and site labels. |
| Can the platform replace a lost replica? | Deployment reconciliation | Watch a replacement become ready and record its UID. |
| Did the service recover? | Application-level checks after a change | Verify a PDU session and repeat a receiver test. |

EKS handles Kubernetes control plane availability and provides managed worker groups. Kubernetes supplies placement and reconciliation. Your 5G application must still handle session state. With one worker per site, a strict placement constraint may leave a replacement Pending until that site has capacity again.

## 3. Define the experiment

Start with the UPF on `central`. For a second run, place it beside the gNB on `edge-a`. Keep the receiver on `edge-b` and the load at **1.2 Mbit/s UDP for 30 seconds**. The service passes when the receiver averages **at least 1.0 Mbit/s**. Record RTT and loss separately. The site names are logical labels. They make no promise about physical proximity or latency.

## Check your understanding

If the Kubernetes API is healthy, can you accept the camera service?

<details><summary>Show answer</summary>

No. The API tells you that you can manage workloads. Only a receiver measurement on the intended UE path can establish that the service meets its target.

</details>

**Checkpoint** — Identify the one placement variable, the fixed receiver, and the measurement that decides the outcome.

[Next · Provision an Amazon EKS cluster →](../01-eks-cluster/README.md)
