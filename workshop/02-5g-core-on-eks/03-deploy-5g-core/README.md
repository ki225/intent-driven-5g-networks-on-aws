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

## 2. Inspect the release

[The lab values](../assets/core.yaml) choose a single UPF, disable the upstream local volume, and keep MongoDB data in temporary storage. Replacing the database Pod can erase the subscriber. Use a private working directory for rendered manifests because charts can include Secrets.

```bash
export RUN=$(mktemp -d)
core_args=(-n "$NS" -f "$LAB/assets/core.yaml"
  --set-string "free5gc-upf.upf.nodeSelector.lab-site=$UPF_SITE")
helm template free5gc-helm "$CHARTS/charts/free5gc" "${core_args[@]}" > "$RUN/core.yaml"
grep -E 'lab-site:|image:|kind: PersistentVolume' "$RUN/core.yaml"
```

Review the images and placement. Expect central selectors and no PersistentVolume. Chart revisions pin templates. Some images use mutable tags, so record the actual image IDs for each experiment.

## 3. Install and check service discovery

```bash
helm install free5gc-helm "$CHARTS/charts/free5gc" "${core_args[@]}" --wait --timeout 12m
helm list -n "$NS"
kubectl -n "$NS" get deployments,statefulsets,pods -o wide
kubectl -n "$NS" get svc free5gc-helm-free5gc-amf-amf-n2 free5gc-helm-free5gc-upf-upf-service webui-service
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=free5gc-helm-free5gc-upf-upf-service
kubectl -n "$NS" logs deploy/free5gc-helm-free5gc-smf-smf -c smf | grep -E 'UPF|PFCP'
```

Find the UPF Pod IP. The headless UPF Service should list this address as an endpoint. Compare it with the address resolved by the SMF wrapper. Look for successful PFCP association before connecting the gNB. The AMF N2 Service should show `38412/SCTP`.

| Symptom | What to check |
| --- | --- |
| Helm times out | Inspect `kubectl -n "$NS" get events --sort-by=.lastTimestamp` and describe the first failing Pod. Check registry access, available CPU, memory, and site labels. |
| UPF fails to start | Check the UPF logs, gtp5g kernel compatibility, and admission of the forwarding sysctl. |
| SMF reports a placeholder | Wait for the UPF endpoint and working DNS. Before creating sessions, run `kubectl -n "$NS" rollout restart deploy/free5gc-helm-free5gc-smf-smf` and recheck the logs. |

**Checkpoint** — Record the UPF Pod name, IP, and node. Verify the SMF resolved the same IP. A successful Helm install alone cannot establish a camera session.

[← Previous](../02-networking/README.md) · [Next · Configure distributed network functions →](../04-distributed-network-functions/README.md)
