[All workshops](../README.md) · Workshop 6 · Advanced · 210 minutes

# Select a UPF for an ambulance video session

The ambulance is leaving the festival. In [Workshop 5](../05-multi-agent-negotiation/README.md), the hospital negotiated a sender rate for its video stream. In this lab the ambulance sends 5.6 Mbit/s, and the hospital receives only 3 Mbit/s. Would another User Plane Function (UPF) help?

You will compare paths, select a session profile and check which UPF actually delivered the packets. The festival stream stays off during this test. Changing one path cannot tell us whether the festival still meets its agreement.

| Path | Steps |
| --- | --- |
| Replay first | Complete 00–01 and 05–10. Skip **AWS only**. All three candidates and measurements are fictional. |
| Live | After replay, return to 01. Follow the AWS steps in 01–05, 07–08 and 10. Use a fresh Workshop 2 cluster with two UPFs. |

Allow extra time for cluster creation and deletion. EKS, EC2, networking, storage and logs incur charges. Keep one lab per cluster and [clean up](#10--clean-up) even after a partial run.

## 00 · Decide what the hospital needs

The hospital needs **at least 5 Mbit/s**, **at most 30 ms mean round-trip time** and **at most 1% UDP loss**. The RTT limit is new. A short ping sample measures round-trip time separately from the video trial.

[Workshop 2](../02-5g-core-on-eks/README.md) changed where a single UPF ran. Here both UPFs run at once. The local selector chooses an allowed slice profile. The Session Management Function (SMF) selects a UPF for the new PDU Session using the configured topology. See [3GPP TS 23.501 section 6.3.3](https://www.etsi.org/deliver/etsi_ts/123500_123599/123501/18.06.00_60/ts_123501v180600p.pdf) and the [free5GC slicing example](https://free5gc.org/blog/20250625/20250625/).

```mermaid
flowchart LR
  S[Local selector] -->|Choose the next profile| U[One simulated UE]
  U --> G1[Central profile gNB]
  U --> G2[Edge profile gNB]
  M[SMF] -->|N4| C[Central UPF]
  M -->|N4| E[Edge A UPF]
  G1 -->|N3| C
  G2 -->|N3| E
  C --> H[Hospital receiver]
  E --> H
  H -->|Measurements| S
```

The pinned gNB wrapper resolves one N3 peer at startup. We use two simulated gNBs on the same worker, one per profile. The UE attaches to one at a time. Switching profiles restarts the simulated UE and establishes a new session. Expect an interruption. We do not modify SMF code or demonstrate seamless anchor relocation.

## 01 · Prepare your workspace

From the repository root in Bash on Linux or WSL, use Python 3.10 or later. Keep reports and subscriber logs private.

```bash
umask 077
export REPO="$PWD"
export W6="$REPO/workshop/06-dynamic-upf-selection"
export W2="$REPO/workshop/02-5g-core-on-eks/assets"
python3 -B "$W6/assets/test_lab.py" -v
export CASES6=$(mktemp -d "$HOME/city6-cases.XXXXXX")
lab6() { (cd "${CASES6:?}" && python3 -uB "$W6/assets/lab.py" "$@"); }
echo "$CASES6"
```

Expect `OK`. On your first pass, jump to [05](#05--compare-the-candidates). Every run writes a new `selection-report.json` in its printed directory.

**AWS only.** In the same terminal, follow [Workshop 2](../02-5g-core-on-eks/README.md) through chapters 01 and 02, including the private API connection. Then complete **only step 1** of [chapter 03](../02-5g-core-on-eks/03-deploy-5g-core/README.md#1-get-the-charts), including namespace creation. Keep `CHARTS`, `LAB`, `NS`, `CLUSTER` and `KUBECONFIG`. Skip the single-UPF installation.

```bash
export CTX="${CLUSTER:?}"
aws sts get-caller-identity
kubectl config current-context
kubectl get nodes -L lab-site
kubectl top nodes
helm version --short
python3 -c 'import yaml; print(yaml.__version__)'
git -C "$CHARTS" rev-parse HEAD
git -C "$CHARTS" submodule status
```

Check your account, lab context, three Ready sites and CPU readings. Use Helm 3 and PyYAML 6 (install `PyYAML>=6,<7` in your lab Python environment if missing). Expect revisions `8a6d61d` and `9f116c6`. This lab uses an additional container with `NET_ADMIN` in the dedicated receiver Pod. Its filter needs `sch_ingress`, `cls_u32` and `act_police` on the receiver worker.

## 02 · Deploy two UPFs

**AWS only.** Inspect the [Helm post-renderer](assets/topology.py). It adds a second UPF, a separate service selector, a second gNB and a second SMF path. It reads the same charts and pinned images as Workshop 2. Create a private rendering directory.

```bash
export RUN=$(mktemp -d)
export RENDER="$RUN/render"
printf '#!/bin/bash\nexec python3 -B "%s"\n' "$W6/assets/topology.py" >"$RENDER"
chmod 700 "$RENDER"
core6=(-n "$NS" -f "$W2/core.yaml" --post-renderer "$RENDER")
radio6=(-n "$NS" -f "$W2/radio.yaml" --post-renderer "$RENDER")
helm template free5gc-helm "$CHARTS/charts/free5gc" "${core6[@]}" >"$RUN/core6.yaml"
helm template fru "$CHARTS/charts/free-ran-ue" "${radio6[@]}" >"$RUN/radio6.yaml"
python3 -B "$W6/assets/topology.py" receiver >"$RUN/receiver.yaml"
python3 -B "$W6/assets/topology.py" check "$RUN"
```

Look for `w6-edge` on `edge-a` and the original UPF on `central`. Check that the two gNB wrappers resolve different UPF services. Keep the rendered files private because they include Secrets.

```bash
helm install free5gc-helm "$CHARTS/charts/free5gc" "${core6[@]}" --wait --timeout 12m
kubectl -n "$NS" get pods -o wide
```

## 03 · Check the SMF paths

**AWS only.** Both profiles use DNN `internet` and slice type SST `1`. The slice differentiator (SD) determines the eligible pool. The site names are lab labels. They do not imply geographic distance.

| Profile | SD | UE pool | UPF deployment |
| --- | --- | --- | --- |
| central | `010203` | `10.60.0.0/16` | `free5gc-helm-free5gc-upf-upf` |
| edge-a | `112233` | `10.61.0.0/16` | `w6-edge` |

```bash
k6() { kubectl --context "$CTX" -n free5gc "$@"; }
k6 get endpointslices -l kubernetes.io/service-name=free5gc-helm-free5gc-upf-upf-service
k6 get endpointslices -l kubernetes.io/service-name=w6-edge-service
k6 logs deploy/free5gc-helm-free5gc-smf-smf -c smf | grep -E 'Workshop 6|PFCP|Association' | tail -20
```

Match both Pod IPs with the service endpoints and the SMF log. Confirm two successful PFCP associations on N4 before proceeding. If either UPF is replaced, stop the run and rebuild the lab releases before taking new measurements. The wrappers resolve peers at startup.

## 04 · Connect the two radio profiles

**AWS only.**

```bash
helm install fru "$CHARTS/charts/free-ran-ue" "${radio6[@]}" --wait --timeout 5m
for g in fru-freeranue-gnb w6-edge-fru-freeranue-gnb; do
  k6 logs "deploy/$g" -c gnb | grep -E 'UPF endpoint|N2 setup complete'
done
k6 create -f "$RUN/receiver.yaml"
k6 rollout status deploy/control-center --timeout=3m
```

Match each gNB's N3 peer with the correct UPF. Check N2 setup for both. Use [Workshop 2 subscriber setup](../02-5g-core-on-eks/05-ran-connectivity/README.md#2-add-the-camera-subscriber) with the original camera identity for this ambulance.

1. Keep **both** slices, SD `010203` and `112233`, with `internet` on each. Check **Default S-NSSAI** on **both**. Simply keeping the second section can leave that box unchecked. Each simulated gNB advertises only its own slice.
2. Set subscriber and session uplink limits above 5.6 Mbit/s. Leave static IPv4 disabled on both slices. When editing, clear the checkbox beside each empty IPv4 address before updating.
3. Save and reopen the subscriber with **VIEW**. Confirm both **Default S-NSSAI** boxes are checked. This enables registration on either profile. The session request and SMF topology determine which UPF serves the session.

Sign out and stop the Webconsole port forward. Skip the manual UE start. The controller will establish each session in chapter 07.

## 05 · Compare the candidates

Replay the original complaint. Read `probes` in the report. Which path would you exclude before ranking the rest?

```bash
lab6 replay congestion
```

| Fictional UPF | RTT (ms) | Receiver (Mbit/s) | Load index | Loss |
| --- | ---: | ---: | ---: | ---: |
| central | 45 | 3 | 85 | 0% |
| edge-a | 12 | 10 | 40 | 0% |
| edge-b | 22 | 7 | 55 | 0% |

Central misses two limits. Both edges qualify. Each fictional probe sends at its listed rate. Central sends only 3 Mbit/s in this replay, so it can fall short without losing a packet. The live policer instead drops excess packets from a 5.6 Mbit/s sender. Live probes all offer 5.6 Mbit/s, so they cannot establish the maximum available capacity.

**AWS only.** Reproduce a path-specific constraint at the hospital. Apply a 3 Mbit/s UDP policer to packets from **only** the Central UPF. Verify that `eth0` has no existing ingress filter before adding one.

```bash
central_ip=$(k6 get pod -l nf=upf -o jsonpath='{.items[0].status.podIP}')
echo "${central_ip:?}"
tc6() { k6 exec deploy/control-center -c shaper -- tc "$@"; }
tc6 qdisc show dev eth0
```

Match the printed IP with Central from chapter 03. Stop if `ingress` or `clsact` is present.

```bash
tc6 qdisc add dev eth0 handle ffff: ingress &&
  tc6 filter add dev eth0 parent ffff: protocol ip pref 6006 u32 \
    match ip src "${central_ip:?}/32" match ip protocol 17 0xff \
    police rate 3mbit burst 64k drop
tc6 -s filter show dev eth0 ingress
```

Expect preference `6006` and rate `3Mbit`. In the `u32` output, `match XXXXXXXX/ffffffff at 12` shows the Central IPv4 source address in hexadecimal at byte offset 12. Keep `central_ip` for cleanup. The filter limits traffic from this address even when the UPF CPU is idle. Continue to [07](#07--apply-the-selection).

## 06 · Rank only eligible paths

Read [the policy](assets/policy.py). First remove unhealthy paths and paths that miss even one hospital limit. Higher scores win among the survivors.

| Component | Value | Video weight | Streaming weight |
| --- | --- | ---: | ---: |
| Latency | 1 − mean RTT / 30 | 0.4 | 0.1 |
| Throughput | min(receiver rate / 10, 1) | 0.3 | 0.7 |
| Spare capacity | 1 − load index / 100 | 0.2 | 0.1 |
| Reliability | 1 − loss percentage / 100 | 0.1 | 0.1 |

The live load index is UPF Pod CPU in millicores divided by 10, capped at 100. One core is a teaching reference. The metrics sample can overlap only part of a trial. CPU alone cannot tell us how much traffic the UPF can still carry. A healthy current path stays in service unless another score improves by more than 0.05. This margin reduces unnecessary switches.

```bash
lab6 replay nearest
lab6 replay nearest --profile stream
```

The first decision selects `edge-a`. With streaming weights Central's higher measured rate wins. Compare `decision.candidates`. Would the new weights rescue Central in the congestion case?

<details><summary>Show answer</summary>

No. The hard limits apply before any weights. A faster response on one metric cannot cancel a violation on another.

</details>

## 07 · Apply the selection

For replay, compare `decision.selected` and `actual_upf`. The second field stays null until a receiver identifies a real path. The weight and switch-margin experiments use replay. With the live filter active, usually only one path qualifies.

**AWS only.** Reserve the subscriber and receiver for this test. The [controller](assets/network.py) probes Edge A first, then establishes Central as the current session. Each probe checks the UE pool, the UPF return route, five pings and a 30-second UDP receiver report.

```bash
lab6 live --context "${CTX:?}"
```

1. Check both UPF addresses and type `PROBE <context>`. Wait for the two samples. Look for a `10.61` UE followed by a `10.60` UE.
2. Read the exclusions. Central should miss throughput and loss. If Edge A qualifies, type `SELECT <context> edge-a` to release Central, establish a fresh session and retest. Press Enter at either prompt to decline (`CANCELLED`, exit code 1). The controller rejects a decision older than five minutes from the end of the first probe session.
3. The controller checks the original profile again if the selected path fails. Every test session closes after its measurement. The report represents a completed trial. No subscriber policy changes persist.

| Observation | What to check |
| --- | --- |
| Central still qualifies | Check the filter source IP and drop counter. |
| `RENEGOTIATE` | Check whether both probes failed the limits or the fallback also failed verification. |
| `No Network Slices Available` in `edge-ue.log` or `No AllowedNssai` in the AMF log | Reopen the subscriber and verify **Default S-NSSAI** is checked for both `010203` and `112233`. Check each gNB's advertised SD. |
| Route or peer mismatch | On the selected UPF, `ip route get <UE-address>` must use `upfgtp`. Check `iptables -t nat -S POSTROUTING` for a MASQUERADE rule covering that UPF's UE pool on `eth0`. |
| `INCONCLUSIVE` | Read the case logs. Check both PFCP associations, subscriber slices and CPU metrics. |

Never start a second UE while one is attached. Follow [cleanup](#10--clean-up) if a process remains.

## 08 · Verify the selected user plane

**Replay.** Open `selection-report.json` for `congestion`. Compare `after` with the three hospital limits. The receiver peer, iperf3 log and interruption time are available only for real trials.

**AWS only.** Match `after.receiver_peer` with the Edge UPF address from chapter 03 and the peer in `selected-iperf.json`. A successful switch reports `actual_upf` as `edge-a` and `SATISFIED`. Compare both measurements with all three limits. If the controller tested a fallback, `actual_upf` identifies the selected trial and `fallback_upf` identifies the recovery trial.

`interruption_s` spans the last successful Central ping observed by the controller to its first successful Edge ping. It includes kubectl latency, UE restart, registration and route setup. It excludes operator review. Use it as a lab estimate of the service gap.

In one AWS trial, the receiver measured 2.948 Mbit/s with 47.35% loss on Central and 5.600 Mbit/s with 0% loss on Edge A, with a mean Edge A RTT of 1.263 ms and a 15.026 s interruption. This single observation establishes neither a performance guarantee nor the maximum path capacity.

**AWS only.** Check that the Central-only filter recorded drops and the test interface is gone.

```bash
tc6 -s filter show dev eth0 ingress
k6 exec deploy/fru-freeranue-ue -c ue -- ip -o -4 addr
```

## 09 · Explain failure and recovery

```bash
for case6 in failure unstable shared impossible regression; do
  lab6 replay "$case6" || break
done
```

| Case | Expected result | Question to answer from the report |
| --- | --- | --- |
| failure | `SATISFIED` | Which path wins after Edge A becomes unavailable? |
| unstable | `KEPT` | Why keep Central when Edge A scores slightly higher? |
| shared | `RENEGOTIATE` | Can another UPF bypass the same receiver limit? |
| impossible | `RENEGOTIATE` | Which requirement excludes each candidate? |
| regression | `RESTORED` | Why did a selected path with enough throughput fail verification? |

<details><summary>Check your answers</summary>

Central wins after Edge A fails. In `unstable`, Edge A leads by just 0.0133. In `shared`, every path misses throughput and loss. In `impossible`, Central misses RTT, Edge A misses loss and Edge B misses throughput. In `regression` the new path loses 4%, so the selector rechecks Central.

</details>

**Capstone.** Optionally replace the worksheet with a private Workshop 5 `agreement.json`. Run `lab6 --agreement /absolute/path/to/agreement.json replay congestion`. The CLI checks that both owners accepted rates within the Workshop 5 limits and records the source. This exercise carries forward the ambulance floor only. Its probes always offer 5.6 Mbit/s, so they do not verify a different negotiated rate. A prior agreement gives no authority to start a new trial.

In `shared`, all candidates face the same constraint. Return to negotiation or escalate if the owners cannot lower their demands. In `regression`, 4% loss after selection triggers a return to the original path. A live fallback that still misses the SLA requires renegotiation.

**Advanced challenge.** Where would the selection logic move if the SMF could consume fresh path measurements during session establishment? Identify the telemetry, failure handling and continuity tests needed before considering anchor relocation.

## 10 · Clean up

Replay creates local reports only. Keep the evidence you need private. For AWS, finish these steps even if a test stopped early. Keep the original terminal. After a disconnect, restore the lab profile, Region, kubeconfig and `CTX`, then redefine `k6` and `tc6` from chapters 03 and 05.

1. Confirm the account and context in [Workshop 2 cleanup](../02-5g-core-on-eks/09-cleanup/README.md#1-confirm-ownership). Stop the controller. Check the UE. If a test process remains, remove the dedicated `fru` release in the following cleanup step before starting any other lab.
2. If you added the filter, use the original `central_ip` from chapter 05. After a disconnect, recover that address from your saved records or `upfs.central` in the live report.

```bash
echo "${central_ip:?Use the original Central UPF address}"
printf '%02x%02x%02x%02x\n' ${central_ip//./ }
tc6 -s filter show dev eth0 ingress
```

Match the eight hex digits to the value before `/ffffffff at 12`. Confirm preference `6006` and rate `3Mbit`. Stop if the listing fails or you cannot identify your rule. Remove only the confirmed lab filter.

```bash
tc6 filter del dev eth0 parent ffff: protocol ip pref 6006
tc6 filter show dev eth0 ingress
```

If the final listing succeeded and was empty, remove the qdisc and verify that `ingress` is gone.

```bash
tc6 qdisc del dev eth0 ingress
tc6 qdisc show dev eth0
```

3. Complete [Workshop 2 cleanup steps 2–4](../02-5g-core-on-eks/09-cleanup/README.md#2-remove-lab-workloads). The receiver has the same name as in Workshop 2. Helm owns both gNBs in `fru` and both UPFs in `free5gc-helm`. Removing the namespace deletes the temporary subscriber database. Verify that the namespace and lab workloads are gone before deleting infrastructure.
4. For self-paced infrastructure, confirm that the cluster, instances, volumes, relay, NAT gateway, public address, VPC and stack are gone. In a hosted lab follow the organizer's handback instructions. Remove the private render directory after checking its path.

[Return to all workshops](../README.md)
