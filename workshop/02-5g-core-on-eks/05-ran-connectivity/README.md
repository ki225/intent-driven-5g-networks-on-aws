[Workshop 2 home](../README.md) · 05 · 15 min

# Connect the radio access network

Use **free-ran-ue** to run both the simulated base station (gNB) and the camera's user equipment (UE). Check three milestones separately. The gNB connects to the AMF, the UE registers, and the core establishes a PDU session for the camera.

## 1. Connect the gNB

[radio.yaml](../assets/radio.yaml) places both Pods on `edge-a` and points the gNB at the single UPF Service. The gNB starts automatically. The UE container waits for you to start the simulator.

```bash
helm install fru "$CHARTS/charts/free-ran-ue" -n "$NS" \
  -f "$LAB/assets/radio.yaml" --wait --timeout 5m
kubectl -n "$NS" get pods -l app=freeranue -o wide
kubectl -n "$NS" logs deploy/fru-freeranue-gnb -c gnb --tail=60
```

Find `N2 setup complete`. Compare the UPF endpoint in the wrapper output with the Pod IP in chapter 03. If the gNB stays in Init, inspect the AMF endpoints and the SCTP path to port 38412. Resolve this before starting a UE.

## 2. Add the camera subscriber

In terminal A, forward the private Webconsole to the loopback address on the computer running kubectl. With the self-paced setup, this is your local Linux or WSL environment. Leave the API relay on port 16443 running.

```bash
kubectl -n "$NS" port-forward service/webui-service 15000:5000
```

Open [the Webconsole](http://127.0.0.1:15000) in your local browser. If you use a remote management host, first forward local port 15000 to its loopback port 15000 through your approved private session. Use your organizer's Webconsole account or, for a fresh self-paced deployment, the initial administrator credentials in **step 4** of the [free5GC subscriber guide](https://free5gc.org/guide/Webconsole/Create-Subscriber-via-webconsole/).

Choose **Subscribers**, search for `208930000000001`, and choose **Create** if it is missing. Match the [free-ran-ue chart values](https://github.com/free-ran-ue/fru-helm/blob/9f116c60cf96f896cacb5db1c6593d87398a5fb5/values.yaml) under `ue.configuration`.

| Field | Setting |
| --- | --- |
| PLMN and MSIN | MCC `208`, MNC `93`, MSIN `0000000001` |
| SUPI | `imsi-208930000000001`. Omit any prefix already displayed by the form. |
| Authentication | Use the test `encPermanentKey`, `encOpcKey` (OPc), and `authenticationManagementField` from the UE configuration. |
| S-NSSAI | The default form lists two slices. Remove SD `112233` and keep only SST `1`, SD `010203`. |
| Data network | Use DNN `internet` and an uplink limit above 1.2 Mbit/s. Leave static IPv4 disabled so the SMF assigns the UE address. |

Save the entry, sign out, and press **Ctrl+C** in terminal A to stop forwarding. Keep test authentication fields out of your report.

## 3. Start one camera UE

In terminal A, print the settings for terminal B. These commands print a profile name when configured and leave credentials out of the output.

```bash
printf 'export KUBECONFIG=%q NS=%q AWS_REGION=%q\n' "$KUBECONFIG" "$NS" "${AWS_REGION:-$REGION}"
if [[ -n ${AWS_PROFILE:-} ]]; then
  printf 'export AWS_PROFILE=%q\n' "$AWS_PROFILE"
else
  echo 'unset AWS_PROFILE'
fi
```

Open **terminal B** on the same host as A, using the same Linux account. Paste the two printed lines. If your lab uses an instance role, continue with that role. Verify the lab context and the three workers before starting the UE.

```bash
kubectl config current-context
kubectl get nodes -L lab-site
```

```bash
kubectl -n "$NS" exec -it deploy/fru-freeranue-ue -c ue -- \
  ./free-ran-ue ue -c ./config/ue.yaml -n 1
```

Keep this command running. Confirm all three messages — `UE Registration finished`, `PDU session establishment complete`, and `PDU session UE IP`. The IP may appear before the session completion message. If registration fails, check the subscriber identity and OPc. If only session creation fails, compare the slice and DNN with the SMF configuration and verify N4 association.

## 4. Identify the two addresses

Return to terminal A.

```bash
kubectl -n "$NS" exec deploy/fru-freeranue-ue -c ue -- ip -o -4 addr show dev eth0
kubectl -n "$NS" exec deploy/fru-freeranue-ue -c ue -- ip -o -4 addr show dev ueTun0
```

**Checkpoint** — The `ueTun0` address should be in `10.60.0.0/16` and match the PDU session log. Record it separately from the UE Pod's VPC address. If the tunnel is missing, check TUN access and the UE process in terminal B.

[← Previous](../04-distributed-network-functions/README.md) · [Next · Generate smart city traffic →](../06-city-traffic/README.md)
