[Workshop 3 home](../README.md) · 01 · 15 min

# Prepare the workshop environment

Use one Bash shell for the workshop. Start at the root of a complete checkout. If you already have a Workshop 2 lab, use its terminal A. Each case gets a private directory under your home directory, outside the checkout.

## 1. Prepare the CLI

```bash
umask 077
export WS3="$PWD/workshop/03-intent-driven-5g-with-bedrock"
test -f "$WS3/assets/lab.py" && echo "Workshop 3 found"
export CASES=$(mktemp -d "$HOME/workshop3.XXXXXX")
printf 'export CASES=%q WS3=%q\n' "${CASES:?}" "$WS3"
python3 --version
python3 -B "$WS3/assets/test_lab.py" -v
lab() { python3 -B "$WS3/assets/lab.py" "$@"; }
new_case() {
  local folder
  folder=$(mktemp -d "${CASES:?}/case.XXXXXX") || return 1
  cd "$folder" || return 1
  lab init "$@"
}
```

Use Python 3.10 or later. Expect the tests to finish with `OK`. Save the printed `export` line privately for cleanup. Each call to `new_case` moves you to a new directory. If a step fails, inspect the error before starting another case.

**AWS lab** — Stay at the repository root and [continue to step 2](#2-check-the-model-before-provisioning-eks-aws-only). Only the replay path starts a case here.

### Offline replay

```bash
new_case accident
pwd
```

Check for `"mode": "offline"`. **Continue to chapter 02.** Skip every section marked *AWS only*. Replay loads a prepared translation and sample measurements. It never calls AWS or kubectl.

## 2. Check the model before provisioning EKS (AWS only)

Choose an approved, directly invokable regional model supporting [Converse](https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html), system prompts, temperature zero, and text output. This example uses Amazon Nova Pro (`amazon.nova-pro-v1:0`) in `us-east-1`. Confirm approval for your account. This exercise assumes no new subscriptions or cross-Region inference profiles.

Use AWS CLI v2 and GNU date on Linux or WSL. Select your lab profile and Region first, for example with `export AWS_PROFILE=your-profile AWS_REGION=us-east-1`. On a management host using an instance role, keep that role. For an existing cluster, use its Region and identity. Paste the whole block including braces, then answer each prompt.

```bash
{
  export AWS_REGION="${REGION:-${AWS_REGION:?Set the lab Region}}" AWS_PAGER=""
  aws --version
  aws sts get-caller-identity
  read -rp 'Expected 12-digit AWS account ID: ' WS3_ACCOUNT
  read -rp 'Approved Bedrock model ID: ' MODEL_ID
  export WS3_ACCOUNT MODEL_ID
  aws bedrock get-foundation-model --region "$AWS_REGION" --model-identifier "$MODEL_ID" \
    --query 'modelDetails.[modelLifecycle.status,inferenceTypesSupported]'
}
```

Look for `ACTIVE` and `ON_DEMAND`. This lookup uses `bedrock:GetFoundationModel`. Verify [model access](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html) with one **billable** Converse request. It uses the chapter 04 prompt and validator and keeps the response separate from your case.

```bash
PREFLIGHT=$(mktemp -d "${CASES:?}/preflight.XXXXXX")
(
  cd "${PREFLIGHT:?}" || exit 1
  PYTHONPATH="$WS3/assets" python3 -B - <<'PY'
import os
from lab import SCENARIOS, aws, extract, validate
region = os.environ["AWS_REGION"]
if aws(region, "sts", "get-caller-identity")["Account"] != os.environ["WS3_ACCOUNT"]:
    raise SystemExit("Unexpected AWS account")
profile = SCENARIOS["accident"]
settings = {"region": region, "model": os.environ["MODEL_ID"]}
print(validate(extract(settings, profile["request"]), profile))
PY
)
```

Expect a downtown accident intent with a 5 Mbit/s minimum. On failure, check the account, Region, [model permissions](../assets/iam-example.json), and any `translation-response.json` in `$PREFLIGHT`. Resolve the error before creating resources or use offline replay.

This check covers extraction only. In planning tests with accident, festival, and rescue inputs, Nova Pro matched local policy in all three scenarios. The validator blocked Nova Lite's proposal to run an over-cap rescue test. Check every proposal, even with a previously tested model.

## 3. Check the live network (AWS only)

If you need a new cluster, start [Workshop 2](../../02-5g-core-on-eks/README.md) at the repository root in the same terminal A and Region. At [subscriber setup](../../02-5g-core-on-eks/05-ran-connectivity/README.md#2-add-the-camera-subscriber), use an uplink [aggregate maximum bit rate (AMBR)](https://free5gc.org/guide/Webconsole/Create-Subscriber-via-webconsole/) of at least **6 Mbit/s** for the `internet` DNN. This allows for the proposed load without guaranteeing a received rate. Complete Workshop 2 through [chapter 06](../../02-5g-core-on-eks/06-city-traffic/README.md).

Wait for earlier traffic to finish. Leave the UE running in terminal B and the API relay open if you use one. Keep the Workshop 2 settings in terminal A, including `LAB`, `TF`, `NS`, and any `STACK` and `RELAY_ID`. You need one receiver, a route through `ueTun0`, and the tagged UPF translation rule.

<details><summary>Reusing a Workshop 2 lab after subscriber setup or receiver scaling</summary>

- If the existing uplink limit is at least 6 Mbit/s, leave the subscriber unchanged. For a lower limit on your dedicated test subscriber, run `unbind_receiver` in terminal A before stopping the UE with **Ctrl+C** in B. Update the existing subscriber in the Webconsole. Follow [Only the UE restarts](../../02-5g-core-on-eks/06-city-traffic/README.md#only-the-ue-restarts) to establish a fresh session and restore the mapping.
- If you stopped after [scaling back to one receiver](../../02-5g-core-on-eks/07-scaling-and-self-healing/README.md#4-scale-out-and-back), wait for one Ready receiver. If you already restored and verified the mapping, keep it. Otherwise, in the original terminal A, run `unbind_receiver` to clear any saved mapping, then `RX=$(receiver_ip)` and `bind_receiver`. Verify the [route and tagged rule](../../02-5g-core-on-eks/06-city-traffic/README.md#2-route-only-the-test-flow) before continuing.

</details>

```bash
export AWS_REGION="${REGION:?Use the Workshop 2 Region}"
export CLUSTER="${CLUSTER:?Expected the Workshop 2 context alias}"
export KUBECONFIG="${KUBECONFIG:?Use the dedicated lab kubeconfig}"
aws sts get-caller-identity
kubectl config current-context
kubectl --context "$CLUSTER" -n free5gc auth can-i create pods --subresource=exec
```

Confirm the account, Region, context, and namespace belong to the lab. Expect `yes` from the [Pod exec permission check](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/). Stop on `no` and ask the organizer to check your lab role. Export the context and kubeconfig even for a prebuilt cluster so the Python CLI inherits both settings.

Confirm that the operator has the following permissions in `free5gc`. Keep Pod execution permission away from the model.

| Task | Kubernetes permissions |
| --- | --- |
| Inspect the path and run the probes | Get and list `pods`, create `pods/exec` |
| Read resource usage in chapter 02 | Get and list `pods.metrics.k8s.io` |
| Read the receiver logs in chapter 02 | Get `deployments.apps` and `pods/log`, list `pods` |

The UE image must support `ping` and `iperf3 --bind-dev` with JSON receiver summaries. If the API relay disconnects, restore it using [Workshop 2, chapter 01](../../02-5g-core-on-eks/01-eks-cluster/README.md) and repeat the checks above. Wait for any interrupted stream to finish before collecting a fresh baseline.

## 4. Prepare the results table (AWS only)

**Hosted event** — Ask the organizer for the existing table name. Set `TABLE_NAME` with `export TABLE_NAME=your-event-table`, replacing the example name. Skip to [Check the table](#check-the-table).

**Self-managed lab** — Generate a unique name once. Keep the printed line with your lab profile and case directory path. If the shell closes, restore these settings in the original account for cleanup.

```bash
export TABLE_NAME="city-intents-$(date -u +%Y%m%d%H%M%S)-$RANDOM"
printf 'export AWS_REGION=%q TABLE_NAME=%q\n' "${AWS_REGION:?}" "$TABLE_NAME"
```

Review [iam-example.json](../assets/iam-example.json) with your administrator. Replace the uppercase placeholders with these values for a standard AWS partition. It illustrates the runtime permissions for one model, the workshop metric namespace, and one table. Existing EKS access and the separate permissions to create and delete a lab table are prerequisites. Do not attach this example unchanged.

Verify the account, Region, and name. Run the following block **once**. It creates a billable [on-demand table](https://docs.aws.amazon.com/cli/latest/reference/dynamodb/create-table.html). Keep the returned ARN as evidence of ownership for cleanup. Stop if creation fails. Never adopt a conflicting table.

```bash
aws dynamodb create-table --region "$AWS_REGION" --table-name "$TABLE_NAME" \
  --attribute-definitions AttributeName=CaseId,AttributeType=S \
  --key-schema AttributeName=CaseId,KeyType=HASH --billing-mode PAY_PER_REQUEST \
  --query TableDescription.TableArn --output text
```

### Check the table

Both event and self-managed participants can now verify the table.

```bash
aws dynamodb wait table-exists --region "$AWS_REGION" --table-name "$TABLE_NAME"
aws dynamodb describe-table --region "$AWS_REGION" --table-name "$TABLE_NAME" \
  --query '[Table.TableArn,Table.KeySchema,Table.AttributeDefinitions,Table.TableStatus]'
```

Confirm the expected ARN, status `ACTIVE`, and a single string partition key named `CaseId` (`HASH`, type `S`). Then start the live case.

```bash
new_case accident --live
pwd
```

**Checkpoint** — Confirm the case ID, mode, and scenario. In live mode also verify the model, table, and cluster. Keep the case directory private.

**Retry a case** — In the original shell, run `new_case accident --live` for another live accident case or `new_case accident` for replay. Continue from chapter 02. Reuse the verified environment and table. Keep failed attempts for diagnosis.

[← Previous](../00-introduction/README.md) · [Next · Enable 5G network observability →](../02-network-observability/README.md)
