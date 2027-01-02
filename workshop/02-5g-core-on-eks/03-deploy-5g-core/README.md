[Workshop 2 home](../README.md) · 03 · 20 min

# Deploy the 5G core with Helm

Install one free5GC release, then check whether the Session Management Function can find the correct UPF. Use the release names in this guide because several service names depend on them.

## 1. Get the charts

In terminal A, fetch the [free5GC Helm project](https://github.com/free5gc/free5gc-helm/tree/8a6d61dbc5591c3b4ff2352dc74c141d543ae96e) and its free-ran-ue submodule. Keep this checkout for both runs.

```bash
export CHARTS=$(mktemp -d)
git clone https://github.com/free5gc/free5gc-helm.git "$CHARTS"
git -C "$CHARTS" checkout --detach 8a6d61dbc5591c3b4ff2352dc74c141d543ae96e
git -C "$CHARTS" submodule update --init charts/free-ran-ue
git -C "$CHARTS" submodule status
kubectl config current-context
kubectl get namespace "$NS" --ignore-not-found
```

Expect the radio submodule revision to start with `9f116c6`. On the first run, the namespace lookup should return nothing. Stop if it belongs to an existing installation. Create the namespace once for this lab.

```bash
kubectl create namespace "$NS"
export UPF_SITE=central
```

### Optional check of your Kubernetes permissions

<details><summary>Compare the operator and a monitoring client (5 min)</summary>

Before installing the chart, predict which checks would pass for a monitoring client that can only list Pods. Then run them **as your current lab operator** in terminal A.

```bash
kubectl auth can-i list pods -n "${NS:?}"
kubectl auth can-i create pods --subresource=exec -n "${NS:?}"
```

[`kubectl auth can-i`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/) asks the Kubernetes API for a permission decision without running anything inside a Pod. A cluster administrator should see two `yes` answers. The monitoring client would see `yes`, then `no`. If your answers differ, check the context and the assigned lab permissions with the organizer.

IAM controls AWS API calls such as creating the cluster. For Kubernetes operations, an [EKS access entry](https://docs.aws.amazon.com/eks/latest/userguide/access-entries.html) can associate an IAM principal with an EKS access policy or with groups granted permissions through Kubernetes role-based access control (RBAC).

In Workshops 4 and 5, the local controller runs commands in Pods. Agents read measurements through a tool. Keep the operator's kubeconfig private and avoid granting agents [`cluster-admin`](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

</details>

## 2. Inspect the release

[The lab values](../assets/core.yaml) choose a single UPF, disable the upstream local volume, and keep MongoDB data in temporary storage. Replacing the database Pod can erase the subscriber. Use a private working directory for rendered manifests because charts can include Secrets.

```bash
export RUN=$(mktemp -d)
core_args=(-n "$NS" -f "$LAB/assets/core.yaml"
  --set-string "free5gc-upf.upf.nodeSelector.lab-site=$UPF_SITE")
helm template free5gc-helm "$CHARTS/charts/free5gc" "${core_args[@]}" > "$RUN/core.yaml"
grep -E 'lab-site:|image:|kind: PersistentVolume' "$RUN/core.yaml"
```

Review the images and placement. Expect central selectors on the first run and no PersistentVolume. Find `free5gc/upf:v4.3.1@sha256:` in the rendered images. The chart default, v4.3.0, rejects gtp5g 0.10.3. The lab pins the UPF by digest because [v4.3.1 supports this module version](https://github.com/free5gc/go-upf/blob/fb1ea55b54fc9114956ecd203dd13b9a0495c589/internal/forwarder/gtp5g.go). Some other images use mutable tags, so record the actual image IDs for each experiment.

The upstream chart selects the UPF's outgoing interface by looking for a Calico address in `192.168.0.0/16`. Here the Amazon VPC CNI assigns a VPC address to `eth0`. The lab sets `natifname: eth0` for the `internet` data network so the UPF can translate traffic from the UE pool (`10.60.0.0/16`) on the correct interface.

## 3. Install and check service discovery

### Prepare terminal B

You will monitor startup here, then run the camera UE in chapter 05. In **terminal A**, print the lab settings. The commands include the profile name when configured and omit credentials.

```bash
printf 'export KUBECONFIG=%q NS=%q AWS_REGION=%q\n' "$KUBECONFIG" "$NS" "$REGION"
if [[ -n ${AWS_PROFILE:-} ]]; then
  printf 'export AWS_PROFILE=%q\n' "$AWS_PROFILE"
else
  echo 'unset AWS_PROFILE'
fi
```

Open **terminal B** on the same host as A, using the same Linux account. Paste both printed lines. If your lab uses an instance role, continue with that role. Check that both terminals point to the same lab cluster and that all three workers are Ready.

```bash
kubectl config current-context
kubectl get nodes -L lab-site
```

### Install the chart

Start the install in **terminal A**. Helm waits up to 12 minutes for the release.

```bash
helm install free5gc-helm "$CHARTS/charts/free5gc" "${core_args[@]}" --wait --timeout 12m
```

While Helm waits, check the UPF in **terminal B**. If the container restarted, append `--previous` to the log command to inspect the failed attempt. For a `version mismatch`, compare the rendered image above with the running Pod's image and the worker's gtp5g version.

```bash
kubectl -n "$NS" get pods -o wide
kubectl -n "$NS" logs deploy/free5gc-helm-free5gc-upf-upf -c upf --tail=50
```

After the install completes, return to **terminal A** to verify the release.

```bash
helm list -n "$NS"
kubectl -n "$NS" get deployments,statefulsets,pods -o wide
kubectl -n "$NS" get svc free5gc-helm-free5gc-amf-amf-n2 free5gc-helm-free5gc-upf-upf-service webui-service
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=free5gc-helm-free5gc-upf-upf-service
kubectl -n "$NS" logs deploy/free5gc-helm-free5gc-smf-smf -c smf | grep -E 'UPF|PFCP'
```

Check that the UPF Pod is Ready. The headless UPF Service should list the Pod IP as an endpoint. Compare it with the address resolved by the SMF wrapper and confirm a successful PFCP association before connecting the gNB. The AMF N2 Service should show `38412/SCTP`.

| Symptom | What to check |
| --- | --- |
| The API connection drops during installation | Restore the [chapter 01 relay](../01-eks-cluster/README.md#4-verify-the-cluster) if you use one. Confirm `kubectl get nodes` succeeds, then run `helm status free5gc-helm -n "$NS"`. For a deployed release, resume the checks after `helm install`. For a pending or failed release, inspect events before taking action. Retry installation only if Helm confirms the release is absent. |
| Helm times out | Inspect `kubectl -n "$NS" get events --sort-by=.lastTimestamp` and describe the first failing Pod. Check registry access, available CPU, memory, and site labels. |
| UPF fails to start | Check the UPF logs, gtp5g kernel compatibility, and admission of the forwarding sysctl. |
| `Forwarder started` followed by `natIfCIDR` errors | The UPF can start its forwarder before it checks the outgoing interface. Verify that the rendered UPF configuration uses `natifname: eth0` for `internet`. |
| SMF reports a placeholder | Wait for the UPF endpoint and working DNS. Before creating sessions, run `kubectl -n "$NS" rollout restart deploy/free5gc-helm-free5gc-smf-smf` and recheck the logs. |

### Retry a failed first install

For a self-paced lab, wait for the original Helm command to finish and confirm no other Helm operation is active. In terminal A, check the target and release state.

```bash
kubectl config current-context
echo "$NS"
helm status free5gc-helm -n "$NS"
```

Continue only if this is your dedicated lab, the release status is `failed`, and you have no subscribers or active sessions to preserve. Save the error logs first. Removing the release also removes its temporary database.

```bash
helm uninstall free5gc-helm -n "$NS" --wait
helm list -a -n "$NS"
kubectl -n "$NS" get pods
```

Confirm that the release and its Pods are gone. Correct the cause, then repeat [step 2](#2-inspect-the-release) to render and inspect a fresh manifest before repeating step 3. Keep the existing namespace and chart checkout.

**Checkpoint** — Record the Ready UPF Pod's name, IP, and node. Verify that the SMF resolved that IP and completed PFCP association. `Forwarder started` alone cannot confirm either result.

[← Previous](../02-networking/README.md) · [Next · Configure distributed network functions →](../04-distributed-network-functions/README.md)
