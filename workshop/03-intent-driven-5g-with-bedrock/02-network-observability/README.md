[Workshop 3 home](../README.md) · 02 · 15 min

# Enable 5G network observability

Measure the camera at the Workshop 2 load before translating the dispatcher's request. This gives you a baseline for the current path, independent of the higher rate you might approve later. The operator starts this measurement.

## 1. Inspect the data path (AWS only)

```bash
kubectl --context "$CLUSTER" -n free5gc get pods -o wide
kubectl --context "$CLUSTER" -n free5gc top pods --containers
kubectl --context "$CLUSTER" -n free5gc logs deploy/control-center --tail=5
```

Record the UPF node and resource usage. Verify that the control center listens on port 5201. The [measurement code](../assets/network.py) requires exactly one Ready Pod for each of the AMF, SMF, UPF, gNB, UE, and receiver. It checks the UE pool and route before sending traffic and compares the topology again afterward.

## 2. Measure the baseline (both paths)

```bash
lab observe
```

In live mode, inspect the printed topology before typing `BASELINE`. The CLI sends five pings, then uses [iperf3](https://software.es.net/iperf/invoking.html) for one 30-second UDP stream at 1,200 Kbit/s with 1,200-byte datagrams. The UE binds to `ueTun0`. The client requests the server report and saves its JSON output locally.

Both paths print the observation and save it in `baseline.json`. Compare your values with the replay below.

| Signal | Replay | What it tells you |
| --- | ---: | --- |
| Offered load | 1,200 Kbit/s | How much the sender attempted to send |
| Receiver rate | 1.19 Mbit/s | Throughput over the measurement window |
| Mean RTT | 12 ms | Round trip for five probes immediately before the stream |
| Loss and jitter | 0.8% and 0.34 ms | Diagnostic evidence for this path |

The RTT sample describes the path before load. It cannot establish one-way delay or latency under load. In live mode, inspect `baseline-ping.txt` and `baseline-iperf.json`. The verifier expects the Linux ping summary in English, iperf3 JSON with `end.sum_received` and the receiver's text report in `server_output_text`. Its data peer must match the UPF Pod IP. Missing fields or a direct UE Pod path stop the test. Check the image versions and Workshop 2 route and NAT settings, then start a fresh case.

If a probe exits with an error, inspect its saved standard output and the terminal error. The iperf3 file may contain only an error message or partial output after a timeout. A raw file alone cannot establish a baseline. Start a fresh case after you correct the problem. Publish the baseline within two hours of collection.

## 3. Publish the observation (AWS only)

Define a query that reads the scenario from the current case. Keep the function in terminal A for chapter 08.

```bash
receiver_metrics() {
  local scenario
  scenario=$(python3 -c 'import json; print(json.load(open("case.json"))["scenario"])') || return 1
  aws cloudwatch get-metric-statistics --region "$AWS_REGION" \
    --namespace City5G/Workshop3 --metric-name receiver_mbps \
    --dimensions Name=Phase,Value="${1:?Use baseline or after}" Name=Scenario,Value="$scenario" \
    --start-time "$(date -u -d '15 minutes ago' +%FT%TZ)" \
    --end-time "$(date -u +%FT%TZ)" --period 60 --statistics Average
}
lab publish baseline
receiver_metrics baseline
```

This publishes four [CloudWatch custom metrics](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/publishingMetrics.html). If the result has no data points, wait a few minutes and retry only `receiver_metrics baseline`. Data points use publication time and aggregate by scenario and phase. Another team or run can contribute to the same series. Use the local case file for the individual verdict. Publish each phase once.

**Checkpoint** — Find the receiver value and the offered load. Keep the current case directory and leave the receiver idle.

[← Previous](../01-environment-setup/README.md) · [Next · Define network intents →](../03-define-network-intents/README.md)
