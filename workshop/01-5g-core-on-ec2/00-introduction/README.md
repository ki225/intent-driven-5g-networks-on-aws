[Workshop 1 home](../README.md) · 00 · 5 min

# Define a 5G service target

The traffic control center wants a video feed from intersection A. An engineer confirms that the camera has registered with the 5G core. Is that enough to accept the service?

In this module, you'll turn the city's request into a measurable target and identify where to collect evidence. You can complete it without opening the AWS console.

## 1. Define the acceptance criteria

In intent-driven networking, the user describes the outcome the service must deliver. The network management system can then decide which resources to allocate and which path to use.

| Field | Requirement for intersection A |
| --- | --- |
| Device | One traffic camera |
| Direction | Uplink from the camera to the control center |
| Test load | Send UDP traffic at a target rate of 1.2 Mbit/s for 30 seconds |
| Pass condition | Average receiver throughput of at least 1.0 Mbit/s over the same run |
| Evidence | UE address, tunnel interface, test time, and receiver report |

The camera attempts to send 1.2 Mbit/s. The control center accepts a minimum of 1.0 Mbit/s. Recording both values before the test makes the result easy to evaluate. This test covers throughput only. Video quality also depends on encoding, latency, and jitter.

## 2. Trace a packet

```mermaid
flowchart LR
    UE["Camera (UE)"] -->|Simulated radio link| G["Base station (gNB)"]
    G -->|N3 user traffic| U["UPF"]
    U -->|N6| DN["Control center (iperf3)"]
    G -.->|N2 signaling| A["AMF"]
    A -.->|Session management| S["SMF"]
    S -.->|N4 forwarding rules| U
```

Solid arrows trace the camera's traffic. Dashed arrows show the signaling that sets up the connection. free-ran-ue simulates the camera's user equipment (UE) and the base station (gNB). The core runs free5GC. An iperf3 server on the host represents the control center.

| Question | Evidence to collect |
| --- | --- |
| Has the base station connected to the core? | The gNB completes NG Setup with the Access and Mobility Management Function (AMF). |
| Does the camera have a data session? | The UE registers, establishes a Protocol Data Unit (PDU) session with help from the Session Management Function (SMF), and receives an IP address. |
| Did the traffic reach the control center? | The User Plane Function (UPF) forwards the packets, and the receiver reports the volume of data it received. |

## Check your understanding

The UE has registered, but the control center has no record of incoming traffic. What would you check next?

<details>
<summary>Show answer</summary>

Verify that the UE has a PDU session, a tunnel interface, and an IP address. Confirm that the sender uses that interface, then check the receiver's statistics for the same run. Registration confirms that the network accepted the device. You still need evidence of delivery.

</details>

**Checkpoint** — You can trace the camera's packets and explain why the receiver's rate determines whether the service passes.

[Next · Prepare the AWS environment →](../01-environment-setup/README.md)
