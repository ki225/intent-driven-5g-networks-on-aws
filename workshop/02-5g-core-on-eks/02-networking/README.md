[Workshop 2 home](../README.md) · 02 · 20 min

# Prepare the networking environment

Before you install free5GC, check both layers of networking. Kubernetes gives a Pod an address. Later, the 5G core will assign a second address to the camera inside its UE tunnel. You will use both addresses to show which path the traffic took.

## 1. Verify the cluster network

In terminal A, check the Amazon VPC CNI, service routing, and DNS.

```bash
kubectl -n kube-system get daemonsets aws-node kube-proxy
kubectl -n kube-system rollout status deployment/coredns --timeout=3m
kubectl -n kube-system get pods -o wide
kubectl top nodes
```

Expect three ready instances of each DaemonSet and a successful CoreDNS rollout. The first metrics can take a few minutes. If Pods stay in `ContainerCreating`, describe one of them. For IP allocation errors, check subnet capacity and the IAM permissions used by `aws-node`.

## 2. Trace the interfaces

The lab uses the primary VPC CNI interface on each Pod. Check that your lab's network policies, security groups, and network ACLs allow the following internal paths, return traffic, DNS, and communication among the core services.

| Path | Purpose | Lab traffic |
| --- | --- | --- |
| free-ran-ue UE ↔ gNB | Simulated radio link | gNB Service ports 31413 and 31414, TCP and UDP |
| N2 · gNB ↔ AMF | Registration signaling | SCTP 38412 |
| N3 · gNB ↔ UPF | Encapsulated user packets | GTP-U over UDP 2152 |
| N4 · SMF ↔ UPF | Session forwarding rules | PFCP over UDP 8805 |
| N6 · UPF ↔ control center | Decapsulated camera traffic | ICMP for the path check, TCP and UDP 5201 for iperf3 |

Keep all endpoints private. N6 names the data network side of the UPF. Its application ports depend on the test. The receiver will see the UPF's translated address in chapter 06.

## 3. Verify the worker image

For the **self-paced stack**, map each site to its EC2 instance in terminal A. The final part of each provider ID is the worker instance ID.

```bash
kubectl get nodes -o custom-columns='SITE:.metadata.labels.lab-site,PROVIDER:.spec.providerID'
```

Open a Session Manager shell for **each worker**, one at a time. Leave the relay running. Enter the worker ID at the prompt.

```bash
{
  read -rp 'Worker instance ID: ' WORKER_ID
  aws ssm start-session --region "$REGION" --target "${WORKER_ID:?}"
}
```

On the worker, run `sudo cloud-init status --wait` and look for `5G worker ready` in `sudo tail -n 50 /var/log/cloud-init-output.log`. A Ready Kubernetes node can still have a failed module installation.

With a **prepared image**, use the administrative session for each worker or ask the event operator for the image check results. On either path, run these read-only commands on the worker, outside the management shell.

```bash
uname -r
ls -d /sys/module/gtp5g /sys/module/sctp
test -c /dev/net/tun && echo "TUN device present"
test -r /proc/sys/net/netfilter/nf_conntrack_sctp_timeout_established && echo "SCTP tracking available"
```

Record the kernel version and confirm both module paths, the TUN device, and SCTP connection tracking. Run `exit` to return to terminal A and repeat for the other two sites. If a check fails, inspect the first build or module error in the cloud-init log. Correct the lab image or setup script and replace affected workers before continuing.

The UPF also needs `net.ipv4.ip_forward` in its Pod. The lab launch template allows this specific [namespaced sysctl](https://kubernetes.io/docs/tasks/administer-cluster/sysctl-cluster/). Check that your isolated cluster admits the chart's network capabilities and privileged simulator Pods.

## 4. Decide when to use Multus

Open [core.yaml](../assets/core.yaml). Find the three `multus.enabled` settings. With these set to `false`, the UPF uses the same primary Pod address for N3 and N4. This keeps interface configuration constant across both placement runs.

If your design requires separate interfaces, review [Multus on Amazon EKS](https://docs.aws.amazon.com/eks/latest/userguide/pod-multus.html). Plan the secondary CNI, network attachments, address allocation, interface routes, and matching peer addresses first. Enabling a chart flag alone cannot provision those networks. Leave the baseline unchanged for this exercise.

**Checkpoint** — Name the protocol used for N2 and the interface that carries camera packets between the gNB and UPF. Confirm that both candidate UPF nodes can load gtp5g.

[← Previous](../01-eks-cluster/README.md) · [Next · Deploy the 5G core →](../03-deploy-5g-core/README.md)
