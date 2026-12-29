[Workshop 1 home](../README.md) · 02 · 15 min

# Deploy the 5G core and base station

Before the camera can register, the base station needs a connection to the core. In this module, you'll start the network and verify that **the gNB receives an NG Setup response from the AMF**.

## 1. Get the lab configuration

In terminal A, download [free-ran-ue Compose](https://github.com/free-ran-ue/fru-compose/tree/603040bc8f9fada6c0c2110f788f019e63909bdc). Pin the repository to the revision below. Its image tags can change, so save the actual image IDs with your measurements. If you already have this release, skip the clone and enter its directory.

```bash
cd "$HOME"
git clone https://github.com/free-ran-ue/fru-compose.git
cd "$HOME/fru-compose"
git checkout --detach 603040bc8f9fada6c0c2110f788f019e63909bdc
docker compose config --services
docker compose config --images
```

Find `amf`, `smf`, `upf`, `webconsole`, `gnb`, and `ue` in the service list. The first three handle access, session management, and packet forwarding. The Webconsole manages subscribers. The `gnb` and `ue` services run separate containers from the same free-ran-ue image.

> [!NOTE]
> This configuration publishes ports on the host, including the Webconsole port. Use an isolated instance and check that its security groups restrict access to these services. You can complete the lab through Session Manager.

## 2. Start the core

Start the services for simulated 5G radio access. Compose also starts dependencies such as the database. This lab skips components used for other access types.

```bash
docker compose up -d db nrf webconsole upf
docker compose up -d amf smf ausf udm udr nssf pcf chf
docker compose ps -a
curl -sS -o /dev/null -w 'Webconsole HTTP %{http_code}\n' http://127.0.0.1:5000/
```

Give the services time to start, then repeat the last two commands. The selected containers should stay up, and the Webconsole should return a 2xx response or a redirect. Now check whether the SMF can control the UPF.

```bash
docker compose logs upf
docker compose logs smf
```

Look for `Forwarder started` in the UPF logs and `Received PFCP Association Setup Accepted Response` in the SMF logs. The Packet Forwarding Control Protocol (PFCP) association lets the SMF install forwarding rules for the camera's session. The SMF may retry while the UPF starts. Wait a few seconds and recheck for a successful association before continuing.

If the UPF cannot create its GTP interface, revisit the [kernel checks in chapter 01](../01-environment-setup/README.md). If a service exited, inspect `docker compose logs --tail=50 nrf amf smf upf`. If the Network Repository Function (NRF) was still starting, wait for it to become ready and rerun the startup commands.

## 3. Connect the base station

```bash
docker compose up -d gnb
docker compose logs --tail=40 gnb
docker compose logs --tail=40 amf
docker compose images
```

Match `N2 setup complete` in the gNB logs with `Send NG-Setup response` in the AMF logs at about the same time. The response and completion messages confirm the exchange even if the AMF log omits the request. The exact wording can vary across image versions.

| Observation | Next step |
| --- | --- |
| The gNB completes NG Setup | Record the time and continue to chapter 03. |
| The gNB keeps retrying the SCTP connection | Check host SCTP support, AMF status, and the AMF address in `config/gnbcfg.yaml`. |
| The AMF is ready now, but the gNB failed to connect earlier | Before starting the UE, run `docker compose restart gnb` and check the new log entries. |

## Check your understanding

All containers are running. Why doesn't the camera have an IP address yet?

<details>
<summary>Show answer</summary>

The `gnb` service runs `./free-ran-ue gnb -c ./gnbcfg.yaml`. The base station and AMF can exchange signaling messages. You'll start the free-ran-ue UE process for the camera in the next module.

</details>

**Checkpoint** — The Webconsole responds and the gNB has completed NG Setup. Leave the containers running and keep terminal A in `$HOME/fru-compose`.

[← Previous](../01-environment-setup/README.md) · [Next · Verify UE registration and PDU sessions →](../03-5g-connectivity/README.md)
