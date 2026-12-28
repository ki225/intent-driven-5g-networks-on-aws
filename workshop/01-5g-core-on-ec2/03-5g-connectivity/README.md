[Workshop 1 home](../README.md) · 03 · 15 min

# Verify UE registration and PDU sessions

The camera at intersection A is ready to connect. You'll create a test subscriber, start the UE, and find the tunnel that carries the camera's traffic. Save the interface name and IP address for chapter 04.

## 1. Open the free5GC Webconsole

If your event provides a private Webconsole URL, open it and continue to step 2. Otherwise, run the following commands in a **Bash terminal on your local computer**. Enter the Region and instance ID to start [Session Manager port forwarding](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-sessions-start.html#sessions-start-port-forwarding).

```bash
read -rp 'AWS Region: ' REGION
read -rp 'EC2 instance ID: ' INSTANCE_ID
aws ssm start-session --region "$REGION" --target "$INSTANCE_ID" \
  --document-name AWS-StartPortForwardingSession \
  --parameters '{"portNumber":["5000"],"localPortNumber":["15000"]}'
```

Leave the session open. In your local browser, visit [http://127.0.0.1:15000](http://127.0.0.1:15000) and sign in with your lab administrator account. If you set up the environment yourself, follow the [free5GC Webconsole guide](https://free5gc.org/guide/Webconsole/Create-Subscriber-via-webconsole/).

## 2. Create a subscriber for the camera

Under **Subscribers**, search for `208930000000001`. If the subscriber exists, verify its settings. Otherwise, choose **Create** and use the [UE configuration for this release](https://github.com/free-ran-ue/fru-compose/blob/603040bc8f9fada6c0c2110f788f019e63909bdc/config/uecfg.yaml) to complete the form.

| Field | Lab value |
| --- | --- |
| PLMN | MCC `208` and MNC `93` |
| UE ID / SUPI | `imsi-208930000000001`. If the form supplies a prefix, enter only the remaining characters. |
| Authentication | Match `encPermanentKey`, `encOpcKey`, and `authenticationManagementField` under `ue.authenticationSubscription` in the instance's `config/uecfg.yaml`. This example uses OPc. |
| S-NSSAI | Use SST `1` and one slice differentiator, `010203`. |
| DNN | Use `internet` for this slice and allow IPv4. |

Keep the other lab defaults. Check that the uplink rate limit allows 1.2 Mbit/s, then save the subscriber. Use only test subscriber data and keep authentication fields out of screenshots and reports.

## 3. Start one UE

In **EC2 terminal A**, run the UE in the background and write its output to a separate log. Start only one copy of this UE in the container.

```bash
cd "$HOME/fru-compose"
docker compose up -d ue
docker compose top ue
```

The container starts an idle `tail` process. Check the process list for `free-ran-ue ue`. If it is already running, reuse its log and continue to step 4. **Only if no UE process is running**, start one below. Save the printed path with the attempt so you can find the log again after a restart.

```bash
UE_LOG=$(docker compose exec -T ue mktemp /tmp/camera.XXXXXX)
echo "UE log in the container: ${UE_LOG:?}"
docker compose exec -d ue sh -c 'exec ./free-ran-ue ue -c ./uecfg.yaml -n 1 > "$1" 2>&1' sh "${UE_LOG:?}"
docker compose exec -T ue tail -n 35 "$UE_LOG"
```

Wait a few seconds and rerun the last command. Look for the following events in order.

| Log text or equivalent | What it confirms |
| --- | --- |
| `UE Registration finished` | The core accepted the UE registration. |
| `PDU session establishment complete` | The network established a data session. |
| `PDU session UE IP` and a matching `ueTun0` in step 4 | Applications can send packets through the interface. |

## 4. Identify the camera's tunnel

```bash
docker compose exec -T ue ip -o -4 addr show
```

The camera requests one IPv4 session on the `internet` DNN. The [SMF address pools](https://github.com/free-ran-ue/fru-compose/blob/603040bc8f9fada6c0c2110f788f019e63909bdc/config/smfcfg.yaml) assign addresses from `10.60.0.0/16` to the slice with SD `010203`. Choose the interface by address because interface numbering can vary.

```text
Sample output (the core assigns the actual addresses)
2: eth0       inet 10.0.2.2/24
3: ueTun0  inet 10.60.0.1/32
```

In this example, record `ueTun0` and `10.60.0.1`. If you see only `eth0`, check the UE log. For a registration rejection, verify the subscriber and authentication settings. If registration succeeded but no `10.60.x.x` address appears, check the DNN, slice settings, and SMF logs.

After correcting the settings, you can run `docker compose restart ue` on the dedicated lab host. Restarting the container stops the simulator. Confirm the gNB is connected, then repeat steps 3 and 4 to start the UE and verify a fresh registration, PDU session, and tunnel.

## Check your understanding

Why would a successful test over `eth0` leave you unsure whether the camera's 5G connection works?

<details>
<summary>Show answer</summary>

The `eth0` interface connects directly to the container network. Its traffic can bypass the UE tunnel and UPF. Bind the sender to the [free-ran-ue TUN interface](https://github.com/free-ran-ue/free-ran-ue) to test the selected session.

</details>

**Checkpoint** — You have evidence of successful registration, the current `10.60.x.x` address, and the matching TUN interface. Leave the UE running.

[← Previous](../02-deploy-5g-core/README.md) · [Next · Send traffic for the city camera scenario →](../04-city-traffic/README.md)
