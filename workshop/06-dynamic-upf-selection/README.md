[All workshops](../README.md) · Workshop 6 · Advanced · 210 minutes

# Select a UPF for an ambulance video session

The ambulance is leaving the festival. The hospital receives only 3 Mbit/s of video, below the 5 Mbit/s minimum from [Workshop 5](../05-multi-agent-negotiation/README.md). Would another User Plane Function (UPF) help?

In replay, the ambulance sends only 3 Mbit/s on the original path. In the live lab, it sends 5.6 Mbit/s on every path and a filter limits what reaches the hospital. You will select a session profile and check which UPF actually delivered the packets. Only the ambulance minimum carries over from Workshop 5. You can start without an agreement file. The festival stream stays off, so this trial cannot verify its service.

| Path | Steps |
| --- | --- |
| Replay first | Complete 00–01 and 05–10. Skip **AWS only**. All three candidates and measurements are fictional. |
| Live | In the same terminal, start at [the AWS steps in 01](#aws-only--prepare-the-cluster). Follow the AWS steps in 02–05, 07–08 and 10. Use a fresh Workshop 2 cluster with two UPFs. |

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

Start at the repository root in Bash on Linux or WSL. Replay requires only Python 3.10 or later and its standard library. Keep reports and subscriber logs private.

```bash
umask 077
export W6="$PWD/workshop/06-dynamic-upf-selection"
export W2="$PWD/workshop/02-5g-core-on-eks/assets"
python3 -B "$W6/assets/test_lab.py" -v
export CASES6=$(mktemp -d "$HOME/city6-cases.XXXXXX")
lab6() { (cd "${CASES6:?}" && python3 -uB "$W6/assets/lab.py" "$@"); }
printf 'export W6=%q W2=%q CASES6=%q\n' "$W6" "$W2" "${CASES6:?}"
```

Expect `OK`. Save the printed `export` line privately. To reconnect, paste it into Bash on the same host and redefine `lab6`. Keep your original case directory. On your first pass, jump to [05](#05--compare-the-candidates).

### AWS only · Prepare the cluster

The Helm post-renderer requires PyYAML 6. Check it before provisioning.

```bash
python3 -c 'import yaml; print(yaml.__version__)'
```

<details><summary>Install PyYAML if the import fails or the version is outside 6.x</summary>

```bash
python3 -m venv "${CASES6:?}/.venv"
source "$CASES6/.venv/bin/activate"
python3 -m pip install 'PyYAML>=6,<7'
```

Repeat the version check. Keep this environment active through both Helm installs.

</details>

Use the same shell at the repository root as **terminal A** for [Workshop 2](../02-5g-core-on-eks/README.md). With prepared infrastructure, keep both UE pools (`10.60.0.0/16` and `10.61.0.0/16`) separate from VPC and service ranges.

1. Complete chapters 01 and 02, including the private API connection. Keep the self-paced relay running in its own terminal.
2. Complete **only step 1** of [chapter 03](../02-5g-core-on-eks/03-deploy-5g-core/README.md#1-get-the-charts) through namespace creation. Verify the context matches `CLUSTER` and the radio revision starts with `9f116c6`. Skip the single-UPF installation.

```bash
export CTX="${CLUSTER:?}"
git -C "$CHARTS" rev-parse HEAD
```

Expect the chart revision to start with `8a6d61d`. Continue only after Workshop 2 shows three Ready sites and CPU readings.

## 02 · Deploy two UPFs

**AWS only.** Inspect the [Helm post-renderer](assets/topology.py). It adds a second UPF, a separate service selector, a second gNB and a second SMF path. The receiver reuses the [Workshop 4 shaper container](../04-agentic-5g-with-bedrock-agentcore/assets/festival-shaper.yaml) without deploying Workshop 4. Its filter requires `NET_ADMIN` and support for `sch_ingress`, `cls_u32` and `act_police` on the receiver worker.

Create a private rendering directory. Save the three printed declarations for cleanup.

```bash
export RUN=$(mktemp -d)
declare -p RUN CTX CHARTS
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

Define these helpers for this terminal. `k6` targets the lab namespace and `tc6` runs traffic control in the receiver you'll create in chapter 04.

```bash
k6() { kubectl --context "${CTX:?}" -n free5gc "$@"; }
tc6() { k6 exec deploy/control-center -c shaper -- tc "$@"; }
```

Check the two UPF services and the SMF log.

```bash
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

Match each gNB's N3 peer with the correct UPF. Check N2 setup for both.

Use [Workshop 2 subscriber setup](../02-5g-core-on-eks/05-ran-connectivity/README.md#2-add-the-camera-subscriber) **only** for Webconsole access, the camera identity and authentication fields. Before saving, use the settings below. **Keep SD `112233`** for the ambulance's second path.

1. Keep **both** slices, SD `010203` and `112233`, with `internet` on each. Check **Default S-NSSAI** on **both**. Simply keeping the second section can leave that box unchecked. Each simulated gNB advertises only its own slice.
2. Set subscriber and session uplink limits above 5.6 Mbit/s. Leave static IPv4 disabled on both slices. When editing, clear the checkbox beside each empty IPv4 address before updating.
3. Save and reopen the subscriber with **VIEW**. Confirm both **Default S-NSSAI** boxes are checked. This enables registration on either profile. The session request and SMF topology determine which UPF serves the session.

Sign out and stop the Webconsole port forward. Skip the manual UE start. The controller will establish each session in chapter 07.

## 05 · Compare the candidates

**Replay.** Reproduce the original complaint.

```bash
lab6 replay congestion
```

Each run prints an `Evidence` directory. Define this helper once. At the prompt, paste the directory printed for `congestion`, omitting the word `Evidence`.

```bash
report6() {
  read -r -p 'Evidence directory: ' CASE6 &&
    python3 -m json.tool "${CASE6:?}/selection-report.json"
}
report6
```

Run `report6` with the corresponding directory whenever you inspect a trial. After reconnecting, redefine `report6` in the new shell. Check `mode`, `case` and `profile` first. Read `probes`. Which path would you exclude before ranking the rest?

| Fictional UPF | RTT (ms) | Receiver (Mbit/s) | Load index | Loss |
| --- | ---: | ---: | ---: | ---: |
| central | 45 | 3 | 85 | 0% |
| edge-a | 12 | 10 | 40 | 0% |
| edge-b | 22 | 7 | 55 | 0% |

Central misses two limits. Both edges qualify. Each fictional probe sends at its listed rate. Central sends only 3 Mbit/s in this replay, so it can fall short without losing a packet. The live policer instead drops excess packets from a 5.6 Mbit/s sender. Live probes all offer 5.6 Mbit/s, so they cannot establish the maximum available capacity.

**AWS only.** Reproduce a path-specific constraint at the hospital. Apply a 3 Mbit/s UDP policer to packets from **only** the Central UPF. Verify that `eth0` has no existing ingress filter before adding one.

```bash
central_ip=$(k6 get pod -l nf=upf -o jsonpath='{.items[0].status.podIP}')
rx_uid=$(k6 get pod -l app=control-center -o jsonpath='{.items[*].metadata.uid}')
printf 'central_ip=%q rx_uid=%q\n' "${central_ip:?}" "${rx_uid:?}"
tc6 qdisc show dev eth0
```

Match the printed IP with Central from chapter 03. Expect exactly one receiver Pod UID. Save the line with `central_ip` and `rx_uid` privately for cleanup. Stop if `ingress` or `clsact` is present.

```bash
tc6 qdisc add dev eth0 handle ffff: ingress &&
  tc6 filter add dev eth0 parent ffff: protocol ip pref 6006 u32 \
    match ip src "${central_ip:?}/32" match ip protocol 17 0xff \
    police rate 3mbit burst 64k drop
tc6 -s filter show dev eth0 ingress
```

Expect preference `6006` and rate `3Mbit`. In the `u32` output, `match XXXXXXXX/ffffffff at 12` shows the Central IPv4 source address in hexadecimal at byte offset 12. Keep `central_ip` for cleanup. The filter limits traffic from this address even when the UPF CPU is idle. Continue to [07](#07--apply-the-selection).

## 06 · Rank only eligible paths

The local `choose` function in [policy.py](assets/policy.py) determines how Edge A scores. First remove unhealthy paths and paths that miss even one hospital limit. Higher scores win among the survivors.

<details><summary>Which other policies matter to a 5G operator?</summary>

| Policy | Question | Where to look |
| --- | --- | --- |
| 5G policy control | Which rules should 5G control plane functions enforce? | The [Policy Control Function (PCF)](https://www.etsi.org/deliver/etsi_ts/123500_123599/123501/18.11.00_60/ts_123501v181100p.pdf#page=527). This exercise leaves PCF rules unchanged. |
| IAM policy | Which AWS API calls may a principal make? | [Workshop 2](../02-5g-core-on-eks/03-deploy-5g-core/README.md#optional-check-of-your-kubernetes-permissions) also explains Kubernetes permissions. |
| AgentCore Policy | May this caller invoke a Gateway tool with these arguments? | [Workshop 7](../07-agentcore-policy/README.md) uses a separate traffic profile. The selector here runs locally. |

</details>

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

Use `report6` twice, once for each `nearest` directory. Compare `decision.candidates`. The `video` profile selects `edge-a`. With streaming weights Central's higher measured rate wins. Would the new weights rescue Central in the congestion case?

<details><summary>Show answer</summary>

No. The hard limits apply before any weights. A faster response on one metric cannot cancel a violation on another.

</details>

## 07 · Apply the selection

For replay, compare `decision.selected` and `actual_upf`. The second field stays null until a receiver identifies a real path. The weight and switch-margin experiments use replay. With the live filter active, usually only one path qualifies.

This lab assumes one operator authorized for both profiles. The prompts confirm the operator's choices.

<details><summary>Could you probe Edge A if it belonged to another tenant?</summary>

A probe itself establishes a session. In a shared deployment, check the authenticated tenant's permitted profiles before probing and confirm access again before switching. Bind any required approval to the subscriber, target profile and fresh decision. The local prompts do not implement tenant checks.

</details>

**AWS only.** Reserve the subscriber and receiver for this test. The [controller](assets/network.py) probes Edge A first, then establishes Central as the current session. Each probe checks the UE pool, the UPF return route, five pings and a 30-second UDP receiver report.

```bash
lab6 live --context "${CTX:?}"
```

1. Check both UPF addresses and type `PROBE <context>`. Wait for the two samples. Look for a `10.61` UE followed by a `10.60` UE.
2. Read the exclusions. Central should miss throughput and loss. If Edge A qualifies, type `SELECT <context> edge-a` to release Central, establish a fresh session and retest. Press Enter at either prompt to decline (`CANCELLED`, exit code 1). The controller rejects a decision older than five minutes from the end of the first probe session.
3. If the decision keeps Central or no path qualifies, there is no `SELECT` prompt. If a switch fails, the controller rechecks Central only when it can confirm the topology and close the previous session safely. It closes each test session before returning. No subscriber policy changes persist.

| Observation | What to check |
| --- | --- |
| Central still qualifies | Check the filter source IP and drop counter. |
| `RENEGOTIATE` | Check whether both probes failed the limits or the fallback also failed verification. |
| `No Network Slices Available` in `edge-ue.log` or `No AllowedNssai` in the AMF log | Reopen the subscriber and verify **Default S-NSSAI** is checked for both `010203` and `112233`. Check each gNB's advertised SD. |
| Route or peer mismatch | On the selected UPF, `ip route get <UE-address>` must use `upfgtp`. Check `iptables -t nat -S POSTROUTING` for a MASQUERADE rule covering that UPF's UE pool on `eth0`. |
| `INCONCLUSIVE` | Read `error` and the case logs. A topology change or an unconfirmed UE shutdown stops the trial. Check the UE before retrying. |

Never start a second UE while one is attached. Follow [cleanup](#10--clean-up) if a process remains.

## 08 · Verify the selected user plane

**Replay.** Open `selection-report.json` for `congestion`. Compare `after` with the three hospital limits. The receiver peer, iperf3 log and interruption time are available only for real trials.

**AWS only.** Use `report6` with the live `Evidence` directory. Read `status` first. With `CANCELLED` or `INCONCLUSIVE`, a populated `actual_upf` alone cannot establish success. Check [chapter 07](#07--apply-the-selection) and proceed to [cleanup](#10--clean-up).

| Outcome | Evidence |
| --- | --- |
| `SATISFIED` after a switch | Compare `before` and `after` with all three limits. Expect `actual_upf` to be `edge-a`. Match `after.receiver_peer` with the Edge A Pod IP from chapter 03 and the `connected to` address in `selected-iperf.json` under `server_output_text`. |
| `KEPT` | The controller reuses the Central probe. Check `central-iperf.json`. No selected session runs. |
| `RESTORED` or `RENEGOTIATE` | Check `decision.candidates`. If a fallback ran, compare `fallback` with the limits and verify `fallback_upf` against `fallback-iperf.json`. A failed switch can leave `selection_error` without an `after` measurement. |

For a switch, `interruption_s` spans the last successful Central ping observed by the controller to its first successful Edge ping. It includes kubectl latency, UE restart, registration and route setup. It excludes operator review. Use it as a lab estimate of the service gap.

In one AWS trial, the receiver measured 2.948 Mbit/s with 47.35% loss on Central and 5.600 Mbit/s with 0% loss on Edge A, with a mean Edge A RTT of 1.263 ms and a 15.026 s interruption. This single observation establishes neither a performance guarantee nor the maximum path capacity.

**AWS only.** After the Central probe, check that the filter recorded drops. Then [clean up](#10--clean-up).

```bash
tc6 -s filter show dev eth0 ingress
```

## 09 · Explain failure and recovery

**Replay.** Use `report6` with each printed directory. If the loop stops early, inspect the last report for an error before continuing.

```bash
(
  for case6 in failure unstable shared impossible regression; do
    lab6 replay "$case6" || exit 1
  done
)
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

**Capstone.** Optionally replace the worksheet with a private Workshop 5 `agreement.json`. Run `lab6 --agreement /absolute/path/to/agreement.json replay congestion`. The CLI checks the recorded votes and rates against Workshop 5 limits. Use `report6` to find the source in `terms`. The replay measurements stay the same. A prior agreement gives no authority to start a new trial.

If all paths share a constraint or a live fallback still misses the limits, return to negotiation or escalate.

**Advanced challenge.** Where would the selection logic move if the SMF could consume fresh path measurements during session establishment? Identify the telemetry, failure handling and continuity tests needed before considering anchor relocation.

## 10 · Clean up

**Replay.** Keep the evidence you need private. To continue with the live lab, return to [the AWS steps in chapter 01](#aws-only--prepare-the-cluster). Otherwise remove your local case directory after checking its path.

**AWS only.** Finish these steps even if a test stopped early. Keep the original terminal.

<details><summary>Recover the terminal after a disconnect</summary>

Restore the [two Workshop 2 export lines](../02-5g-core-on-eks/01-eks-cluster/self-paced.md#2-launch-the-prerequisites) and [restart the relay](../02-5g-core-on-eks/01-eks-cluster/README.md#4-verify-the-cluster) if needed. In a prepared lab, restore your original profile or role, Region, cluster, namespace, kubeconfig and Workshop 2 paths instead.

Paste the saved chapter 01 export and chapter 02 declarations. Redefine `k6` and `tc6` from [chapter 03](#03--check-the-smf-paths) and `report6` from [chapter 05](#05--compare-the-candidates). Restore the saved `central_ip` and `rx_uid` assignments. The original Central address is also in `upfs.central` in the live report. Do not repeat the chapter 05 lookups to recreate those values. The Pods may have changed.

</details>

1. Stop the controller. [Confirm ownership in Workshop 2](../02-5g-core-on-eks/09-cleanup/README.md#1-confirm-ownership). Check that `CTX` matches the current context. If you installed the radio release, check for both the UE tunnel and the simulator process.

```bash
k6 exec deploy/fru-freeranue-ue -c ue -- sh -ec '
  ip -o link show
  for file in /proc/[0-9]*/comm; do
    read -r name < "$file"
    if [ "$name" = free-ran-ue ]; then echo "UE process still running"; fi
  done'
```

Expect no `ueTun0` and no process warning. If either remains, remove the dedicated `fru` release in step 3 before starting another lab.

2. If you never added an ingress qdisc, skip to step 3. Otherwise compare the saved receiver UID with the current one.

```bash
echo "Original receiver: ${rx_uid:?}"
k6 get pod -l app=control-center -o custom-columns='NAME:.metadata.name,UID:.metadata.uid'
```

If the original Pod is gone, its traffic controls are gone with it. Skip to step 3 and leave any replacement Pod's rules alone. Continue only with one matching Pod and a successful lookup.

```bash
tc6 qdisc show dev eth0
```

If `ingress` is already absent, skip to step 3. Otherwise verify that you added the `ffff:` ingress qdisc in chapter 05. Check its filters against the original Central address.

```bash
echo "${central_ip:?Use the original Central UPF address}"
printf '%02x%02x%02x%02x\n' ${central_ip//./ }
tc6 -s filter show dev eth0 ingress
```

If the filter listing succeeds and is empty, skip filter deletion. Otherwise match the eight hex digits to the value before `/ffffffff at 12`. Confirm preference `6006` and rate `3Mbit`. Stop if any listing fails or you cannot identify your rule. Remove only the confirmed lab filter.

```bash
tc6 filter del dev eth0 parent ffff: protocol ip pref 6006
tc6 filter show dev eth0 ingress
```

Only remove your own ingress qdisc on the original Pod after a successful, empty filter listing. Verify that `ingress` is gone.

```bash
tc6 qdisc del dev eth0 ingress
tc6 qdisc show dev eth0
```

3. Complete [Workshop 2 cleanup steps 2–4](../02-5g-core-on-eks/09-cleanup/README.md#2-remove-lab-workloads). The receiver has the same name as in Workshop 2. Helm owns both gNBs in `fru` and both UPFs in `free5gc-helm`. Removing the namespace deletes the temporary subscriber database. Verify that the namespace and lab workloads are gone before deleting infrastructure.
4. For self-paced infrastructure, confirm that the cluster, instances, volumes, relay, NAT gateway, public address, VPC and stack are gone. In a hosted lab follow the organizer's handback instructions. If you activated the lab virtual environment, run `deactivate`. After verifying the paths and saving the evidence you need, remove your private render directory and local case directory.

[Return to all workshops](../README.md)
