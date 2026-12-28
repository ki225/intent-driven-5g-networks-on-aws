[Workshop 1 home](../README.md) · 01 · 10 min

# Prepare the AWS environment

You'll run the core, base station, camera, and receiver on one Amazon EC2 instance. Before deploying any containers, verify that the host can create the tunnels that carry 5G traffic.

## 1. Get access to the lab instance

If you're attending a workshop, ask the organizer for the AWS Region, instance ID, and lab account. For a self-paced lab, start with a dedicated instance that meets the requirements below. Allow extra time for host preparation.

| Component | Lab requirements |
| --- | --- |
| Operating system | x86_64 Linux, Bash, sudo access, and the same account in both terminals |
| Kernel | A compatible gtp5g module, SCTP, TUN, and IPv4 forwarding |
| Containers | Docker Engine and Compose v2 or a compatible version, with Docker access for your lab account |
| Tools | Git, iproute2, nsenter, curl, and an iperf3 version that supports `--bind-dev` |
| Connectivity | Access through AWS Systems Manager Session Manager and outbound access to GitHub and Docker Hub |
| Address space | Reserve `10.0.1.0/24`, `10.0.2.0/24`, `10.0.10.0/24`, `10.60.0.0/16`, and `10.61.0.0/16` for the lab. Check for conflicts with existing routes and Docker networks. |

Review the [free-ran-ue Compose guide](https://github.com/free-ran-ue/fru-compose/tree/603040bc8f9fada6c0c2110f788f019e63909bdc) and [gtp5g installation instructions](https://github.com/free5gc/gtp5g). A standard Linux image may need matching kernel headers and modules. Use a host dedicated to this lab to avoid conflicts with other 5G deployments.

## 2. Open two terminals

In the AWS Management Console, select the correct Region. Go to **EC2 → Instances**, select your instance, and choose **Connect → Session Manager → Connect**. Repeat the process and label the tabs A and B.

- **Terminal A** runs the deployment, starts the UE, and sends traffic.
- **Terminal B** runs the receiver in chapter 04.

Run `hostname` and `whoami` in each terminal. Check that both sessions use the same host and account. Keep the Webconsole and iperf3 ports closed to the public internet.

## 3. Check the host in terminal A

If you're using a different shell, enter `bash` first. The following commands ask Linux to load modules already installed on the instance.

```bash
uname -rm
docker info --format '{{.ServerVersion}}'
docker compose version
command -v git ip nsenter curl iperf3
iperf3 --help | grep -- --bind-dev
sudo modprobe gtp5g
sudo modprobe sctp
sudo modprobe tun
test -c /dev/net/tun && echo "TUN ready"
sysctl net.ipv4.ip_forward
ip -4 route
docker network ls
```

**Expected results** — Docker reports its version, all five tools have executable paths, and iperf3 lists the interface binding option. The modules load without errors. Look for `TUN ready` and `net.ipv4.ip_forward = 1`. For existing custom Docker networks, run `docker network inspect NETWORK_NAME` to check each subnet.

> [!IMPORTANT]
> If `modprobe gtp5g` reports a missing module, compare `uname -r` with the kernel version for which you installed gtp5g. Resolve the mismatch before continuing. The UPF needs kernel support even when Docker is working correctly.

## 4. Prepare access to the Webconsole

In chapter 03, you'll add a test subscriber through a browser. Use the private URL provided by your event organizer, or prepare the AWS CLI and [Session Manager plugin](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html) on **your local computer**. Verify that your account can start a port forwarding session to the instance. Chapter 03 provides the command.

## Check your understanding

The host can download images and run Docker. Why check `/dev/net/tun` separately?

<details>
<summary>Show answer</summary>

free-ran-ue creates a TUN interface for each data session. Without the TUN device, the container can start but the application has no UE tunnel to use.

</details>

**Checkpoint** — Both terminals connect to the same instance, the host checks pass, and the lab address ranges are available.

[← Previous](../00-introduction/README.md) · [Next · Deploy the 5G core and base station →](../02-deploy-5g-core/README.md)
