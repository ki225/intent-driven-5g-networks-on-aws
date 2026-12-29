[Workshop 3 home](../README.md) · 01 · 15 min

# Prepare the workshop environment

Use one Bash shell for the workshop. Start from the root of this repository. Keep case files outside the checkout. Each case has a dedicated directory. Start a fresh case to retry a failed exercise.

## 1. Prepare the CLI

```bash
export WS3="$PWD/workshop/03-intent-driven-5g-with-bedrock"
export CASES=$(mktemp -d)
umask 077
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

Use Python 3.10 or later. Expect the tests to finish with `OK`. Keep the path printed by `pwd` after you initialize a case. If a step stops, read the error before proceeding. Use `new_case` to start again in a different directory.

### Offline replay

```bash
new_case accident
pwd
cat case.json
```

Check for `"mode": "offline"`. **Continue to chapter 02.** Skip every section marked *AWS only*. Replay loads a prepared translation and sample measurements. It never calls AWS or kubectl.

## 2. Check the live environment (AWS only)

Use the same Linux management host and terminal A from [Workshop 2, chapter 06](../../02-5g-core-on-eks/06-city-traffic/README.md). Leave the UE running in terminal B. Finish the earlier test. You need one receiver, a working `ueTun0` route and the tagged UPF translation rule. If you continued through scaling, first restore the mapping as described in [Workshop 2, chapter 07](../../02-5g-core-on-eks/07-scaling-and-self-healing/README.md). Retain the Workshop 2 variables, including `LAB` and `TF`.

```bash
export AWS_REGION="${REGION:?Use the Workshop 2 Region}"
export CLUSTER="${CLUSTER:?Expected the Workshop 2 context alias}"
export KUBECONFIG="${KUBECONFIG:?Use the dedicated lab kubeconfig}"
aws --version
aws sts get-caller-identity
kubectl config current-context
kubectl --context "$CLUSTER" -n free5gc get pods -o wide
kubectl --context "$CLUSTER" -n free5gc auth can-i create pods --subresource=exec
```

Confirm the account, Region, context, and namespace belong to the lab. Expect `yes` from the [Pod exec permission check](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/). Stop on `no` and ask the organizer to check your lab role. Export the context and kubeconfig even for a prebuilt cluster so the Python CLI inherits both settings.

Confirm that the operator has the following permissions in `free5gc`. Keep Pod execution permission away from the model.

| Task | Kubernetes permissions |
| --- | --- |
| Inspect the path and run the probes | Get and list `pods`, create `pods/exec` |
| Read resource usage in chapter 02 | Get and list `pods.metrics.k8s.io` |
| Read the receiver logs in chapter 02 | Get `deployments.apps` and `pods/log`, list `pods` |

Use a Linux host with GNU date and the AWS CLI v2 that includes `aws bedrock-runtime converse`. The UE image must support `ping` and `iperf3 --bind-dev` with JSON receiver summaries.

Choose an already approved, directly invokable regional foundation model that supports [Converse](https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html), system prompts, and text responses. Check [model access](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html) with the organizer. This exercise assumes no new subscriptions or cross-Region inference profiles.

```bash
read -rp 'Expected 12-digit AWS account ID: ' WS3_ACCOUNT
read -rp 'Approved Bedrock model ID: ' MODEL_ID
export WS3_ACCOUNT MODEL_ID
export TABLE_NAME="city-intents-$(date -u +%Y%m%d%H%M%S)-$RANDOM"
echo "$TABLE_NAME"
```

Review [iam-example.json](../assets/iam-example.json) with your administrator. Replace the uppercase placeholders with these values for a standard AWS partition. It illustrates the runtime permissions for one model, the workshop metric namespace, and one table. Existing EKS access and the separate permissions to create and delete a lab table are prerequisites. Do not attach this example unchanged.

## 3. Prepare the results table (AWS only)

For an event, set `TABLE_NAME` to the organizer's existing table with a string partition key named `CaseId`. Skip creation. For a self-managed lab, verify the displayed account and name. Run the following block **once**. It creates a billable [on-demand table](https://docs.aws.amazon.com/cli/latest/reference/dynamodb/create-table.html). Keep the returned ARN as evidence of ownership for cleanup.

```bash
aws dynamodb create-table --region "$AWS_REGION" --table-name "$TABLE_NAME" \
  --attribute-definitions AttributeName=CaseId,AttributeType=S \
  --key-schema AttributeName=CaseId,KeyType=HASH --billing-mode PAY_PER_REQUEST \
  --query TableDescription.TableArn --output text
```

Stop if creation fails. Never adopt a conflicting table. Both event and self-managed participants can now check the table and initialize the AWS case.

```bash
aws dynamodb wait table-exists --region "$AWS_REGION" --table-name "$TABLE_NAME"
aws dynamodb describe-table --region "$AWS_REGION" --table-name "$TABLE_NAME" \
  --query '[Table.TableArn,Table.KeySchema,Table.TableStatus]'
new_case accident --live
pwd
cat case.json
```

**Checkpoint** — Confirm the case ID, mode, and scenario. In live mode also verify the model, table, and cluster. Keep the case directory private.

[← Previous](../00-introduction/README.md) · [Next · Enable 5G network observability →](../02-network-observability/README.md)
