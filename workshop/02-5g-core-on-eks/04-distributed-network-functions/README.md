[Workshop 2 home](../README.md) · 04 · 20 min

# Configure distributed network functions

An operator wants to shorten the path from the base station to the UPF. You will use [node selectors](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) to prepare two layouts and check which one is running.

## 1. Map functions to nodes

```bash
kubectl get nodes -L lab-site,topology.kubernetes.io/zone
kubectl -n "$NS" get pods -o wide
kubectl -n "$NS" get deployments,statefulsets \
  -o custom-columns='KIND:.kind,NAME:.metadata.name,SITE:.spec.template.spec.nodeSelector.lab-site'
```

Match the node names from the first two commands. A selector constrains scheduling. The Pod's node name tells you what actually happened. MongoDB uses a StatefulSet. Other core services without a site selector can run on any eligible worker.

| Component | Run A | Run B |
| --- | --- | --- |
| AMF, SMF, MongoDB | central | central |
| UPF | central | edge-a |
| free-ran-ue gNB and UE in chapter 05 | edge-a | edge-a |
| Control center in chapter 06 | edge-b | edge-b |

In Run A, N3 crosses workers. In Run B, the gNB and UPF share a worker, while N4 crosses workers. Both runs send the N6 traffic to another Availability Zone. These labels simulate sites within a Region.

## 2. Preview the alternate layout

Render both profiles. Use the same release and namespace as chapter 03. Keep the API relay running if you use one. The [client dry run](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/) can contact the API for discovery and validation. It leaves the cluster unchanged.

```bash
for site in central edge-a; do
  helm template free5gc-helm "$CHARTS/charts/free5gc" -n "$NS" \
    -f "$LAB/assets/core.yaml" \
    --set-string "free5gc-upf.upf.nodeSelector.lab-site=$site" \
    > "$RUN/$site.yaml"
  echo "$site"
  printf 'KIND\tNAME\tSITE\n'
  kubectl create --dry-run=client -n "$NS" -f "$RUN/$site.yaml" \
    -o jsonpath='{.kind}{"\t"}{.metadata.name}{"\t"}{.spec.template.spec.nodeSelector.lab-site}{"\n"}' \
    | awk 'NF == 3'
done
kubectl -n "$NS" get deploy/free5gc-helm-free5gc-upf-upf -o yaml | grep 'lab-site:'
```

Expect four rows with a site selector for each profile. AMF, SMF, and MongoDB stay on `central`. Only the UPF Deployment changes to `edge-a`. Confirm that the running release still uses `central` on your first pass. If a Pod is Pending, inspect its events for insufficient resources or an unmatched selector before proceeding.

## 3. Plan the second run

Continue to chapter 05 with the current release. After saving Run A in [chapter 08](../08-deployment-comparison/README.md), you can repeat the experiment with `UPF_SITE=edge-a`. Use a fresh release so the SMF and gNB discover the new UPF address. The lab has one UPF at a time and provides no live session migration.

Only the UPF site selector changes between the two profiles. Kubernetes can also reschedule services without site selectors when you recreate the release. Keep the `placement.txt` file from each [chapter 06 measurement](../06-city-traffic/README.md) to check what actually moved.

**Checkpoint** — Predict which hop will become local to a worker. Explain why that change alone cannot guarantee a lower end-to-end RTT.

[← Previous](../03-deploy-5g-core/README.md) · [Next · Connect the radio access network →](../05-ran-connectivity/README.md)
