[Workshop 1 home](../README.md) · 01 · 10 min

# Prepare the AWS environment

You'll run the core, base station, camera, and receiver on one Amazon EC2 instance. Before deploying any containers, verify that the host can create the tunnels that carry 5G traffic.

## 1. Get access to the lab instance

**At an event**, ask the organizer for the Region, instance ID, and lab account. Skip to step 2. **If you already have a dedicated host**, check the requirements below. **For a new self-paced lab**, allow extra time for the following setup.

### Create a self-paced lab

The [CloudFormation template](lab.yaml) launches an Ubuntu 24.04 instance in its own VPC. A public subnet lets the host download dependencies. The instance security group has no inbound rules. You'll use AWS Systems Manager Session Manager to connect.

You need a configured [AWS CLI v2](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html), the [Session Manager plugin](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html), and permission to manage the stack and its EC2, VPC, and IAM resources, pass the instance role, read the AMI parameter, and start sessions. Review the template before you launch it.

In a **local Bash terminal**, start in the root of your copy of this repository. Choose a configured profile and a Region such as `us-east-1`. Keep this terminal open through cleanup.

> [!TIP]
> Paste each Bash block in full, including any surrounding `{` and `}`, then press **Enter**. Wait for each prompt before typing a value. This lets Bash read all the commands before a prompt can consume the next line. Use the same technique in Session Manager.

```bash
{
  aws configure list-profiles
  read -rp 'AWS profile: ' AWS_PROFILE
  read -rp 'AWS Region: ' AWS_REGION
  export AWS_PROFILE AWS_REGION AWS_DEFAULT_REGION="${AWS_REGION:?}" AWS_PAGER=""
  aws sts get-caller-identity
  session-manager-plugin --version
}
```

Check that the AWS account and identity match the intended lab account. Record the profile, Region, and unique stack name. [CAPABILITY_IAM](https://docs.aws.amazon.com/cli/latest/reference/cloudformation/create-stack.html) acknowledges that the template creates IAM resources.

```bash
STACK="camera-lab-$(date -u +%Y%m%d%H%M%S)"
echo "$STACK"
aws cloudformation create-stack --stack-name "$STACK" \
  --template-body file://workshop/01-5g-core-on-ec2/01-environment-setup/lab.yaml \
  --capabilities CAPABILITY_IAM --tags Key=Lab,Value="$STACK"
aws cloudformation wait stack-create-complete --stack-name "$STACK"
```

If creation fails, check **CloudFormation → Stacks → Events** for the first failed resource. [Clean up the stack](../06-cleanup/README.md) before retrying. After a successful wait, record the instance ID and other outputs for cleanup.

```bash
aws cloudformation describe-stacks --stack-name "$STACK" \
  --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output table
```

Continue to step 2. The stack can reach `CREATE_COMPLETE` while the instance is still installing software.

### Requirements for an existing host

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

In the AWS Management Console, select the correct Region. Go to **EC2 → Instances**, select your instance, and choose **Connect → Session Manager**. Wait for the instance to appear online. Choose **Connect** to open **terminal A** first and run `whoami`. Wait for a valid username before opening another session.

> [!TIP]
> If `whoami` cannot identify your user or you see `sudo: you do not exist in the passwd database`, close the affected session and reconnect to the same instance. Check `whoami` again before retrying.

**Existing or event host** — Open **terminal B** on the same instance and use the designated lab account in both sessions. Skip the stack setup checks below.

**Self-paced stack** — Check that host setup finished in **terminal A**.

```bash
{
  sudo cloud-init status --wait
  test -f /var/local/5g-ready && echo "Lab host ready"
}
```

If `cloud-init` finishes without `Lab host ready`, stop here. Run `uname -r` and open `sudo less /var/log/cloud-init-output.log` (press `q` to exit). Save the kernel version and the first installation or compiler error on your local computer. [Delete the stack in chapter 06](../06-cleanup/README.md#delete-the-chapter-01-cloudformation-stack) and verify `DELETE_COMPLETE` before retrying. Resolve the reported problem first, such as a mismatch between the kernel and gtp5g revision.

Once ready, run `sudo -iu ubuntu` in **terminal A** and confirm that `whoami` prints `ubuntu`. Then open **terminal B** on the same instance through Session Manager and run `sudo -iu ubuntu` there too.

- **Terminal A** runs the deployment, starts the UE, and sends traffic.
- **Terminal B** runs the receiver in chapter 04.

Run `hostname` and `whoami` in each terminal. Check that both sessions use the same host and account. Keep the Webconsole and iperf3 ports closed to the public internet.

## 3. Check the host in terminal A

If you're using a different shell, enter `bash` first. Paste the whole block including the braces. The following commands ask Linux to load modules already installed on the instance.

```bash
{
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
}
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
