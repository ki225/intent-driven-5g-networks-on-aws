[Workshop 1 home](../README.md) · 02 · 15 min

# Deploy the 5G core and base station

Before the camera can register, the base station needs a connection to the core. In this module, you'll start the network and verify that **the gNB receives an NG Setup response from the AMF**.

## 1. Get the lab configuration

In terminal A, download [free5GC Compose v4.3.0](https://github.com/free5gc/free5gc-compose/tree/v4.3.0). This tag pins the configuration files used in the lab. If you already have this release, skip the clone and enter its directory.

```bash
cd "$HOME"
git clone --depth 1 --branch v4.3.0 https://github.com/free5gc/free5gc-compose.git
cd "$HOME/free5gc-compose"
docker compose config --services
docker compose config --images
```

Find `free5gc-amf`, `free5gc-smf`, `free5gc-upf`, `free5gc-webui`, and `ueransim` in the service list. The first three handle access, session management, and packet forwarding. The last two provide subscriber management and radio simulation. Record the image list because individual image tags can differ from the Compose release.

> [!NOTE]
> This configuration publishes ports on the host, including the Webconsole port. Use an isolated instance and check that its security groups restrict access to these services. You can complete the lab through Session Manager.

## 2. Start the core

Start the services for simulated 5G radio access. Compose also starts dependencies such as the database. This lab skips components used for other access types.

```bash
docker compose up -d db free5gc-nrf free5gc-webui free5gc-upf
docker compose up -d free5gc-amf free5gc-smf free5gc-ausf free5gc-udm free5gc-udr free5gc-nssf free5gc-pcf free5gc-chf free5gc-nef
docker compose ps -a
curl -sS -o /dev/null -w 'Webconsole HTTP %{http_code}\n' http://127.0.0.1:5000/
```

Give the services time to start, then repeat the last two commands. The selected containers should stay up, and the Webconsole should return a 2xx response or a redirect. If a container exits, inspect its logs.

```bash
docker compose logs --tail=50 free5gc-nrf free5gc-amf free5gc-smf free5gc-upf
```

If the UPF cannot create its GTP interface, revisit the [kernel checks in chapter 01](../01-environment-setup/README.md). If a service exited before the Network Repository Function (NRF) was ready, wait for the NRF to start and rerun the startup commands.

## 3. Connect the base station

```bash
docker compose up -d ueransim
docker compose logs --tail=40 ueransim
docker compose logs --tail=40 free5gc-amf
docker compose images
```

Look for `NG Setup procedure is successful` or a similar message in the gNB logs. Match the timestamp to the NG Setup request in the AMF logs. The exact wording can vary across image versions.

| Observation | Next step |
| --- | --- |
| The gNB completes NG Setup | Record the time and continue to chapter 03. |
| The gNB keeps retrying the SCTP connection | Check host SCTP support, AMF status, and the AMF address in `config/gnbcfg.yaml`. |
| The AMF is ready now, but the gNB failed to connect earlier | Before starting the UE, run `docker compose restart ueransim` and check the new log entries. |

## Check your understanding

All containers are running. Why doesn't the camera have an IP address yet?

<details>
<summary>Show answer</summary>

The `ueransim` service has started only `nr-gnb`. The base station and AMF can exchange signaling messages. You'll start `nr-ue` for the camera in the next module.

</details>

**Checkpoint** — The Webconsole responds and the gNB has completed NG Setup. Leave the containers running and keep terminal A in `$HOME/free5gc-compose`.

[← Previous](../01-environment-setup/README.md) · [Next · Verify UE registration and PDU sessions →](../03-5g-connectivity/README.md)
