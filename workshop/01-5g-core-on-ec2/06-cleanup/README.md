[Workshop 1 home](../README.md) · 06 · 5 min

# Clean up lab resources

Save your evidence, stop the lab, and check which AWS resources remain. If you left the lab early, complete only the steps that apply to the resources you started.

> [!IMPORTANT]
> **Event participants** should follow the organizer's cleanup instructions. Leave shared hosts, volumes, and networking in place. **Self-paced participants** should verify the AWS account, Region, and instance ID before terminating a dedicated lab instance.

## 1. Save the results and stop traffic

Stop any running test or statistics display with **Ctrl+C**. Stop the iperf3 server in **EC2 terminal B** so the receiver log is complete. Close the local Session Manager port forwarding session if it is still running. Keep **EC2 terminal A** open.

Before removing containers or terminating the instance, collect the evidence for **each** attempt. The shell variables point only to the latest attempt in that terminal.

| Evidence | Where to find it |
| --- | --- |
| Sender and server output, start and end times, image IDs, UPF route, and both NAT snapshots | Each `$HOME/camera-run.*` directory from [chapter 04](../04-city-traffic/README.md) |
| Original receiver logs | `$HOME/camera-server.*` on the EC2 host |
| Context and verdict | UE tunnel and IP, test time, rates, loss, pass or fail reason, and [chapter 05 observations](../05-deployment-limitations/README.md) |
| Optional UE diagnostic log | The `/tmp/camera.*` path printed **inside** the UE container in [chapter 03](../03-5g-connectivity/README.md) |

If you need the UE log, copy it out **before** `docker compose down`. In terminal A, check that `UE_LOG` names the intended attempt in the current container. For an earlier attempt, use its recorded path. A recreated container may no longer have those files.

```bash
cd "$HOME/fru-compose"
echo "${UE_LOG:?Use the log path from chapter 03}"
LOG_DIR=$(mktemp -d "$HOME/camera-ue.XXXXXX")
docker compose cp "ue:$UE_LOG" "${LOG_DIR:?}/ue.log"
```

For a short record, display just the timestamps and iperf3 summaries in **Session Manager terminal A**. This skips connection details, account names, and subscriber logs.

```bash
for run in "$HOME"/camera-run.*; do
  [ -f "$run/camera.txt" ] || continue
  cat "$run/start.txt" "$run/end.txt"
  awk '$NF == "sender" || $NF == "receiver"' "$run/camera.txt"
done
```

Copy the output and your [chapter 04 verdict and next step](../04-city-traffic/README.md) to a local file. Mark attempts with missing summaries as incomplete. Review any additional files privately, remove subscriber credentials and sensitive identifiers, and transfer the selected evidence to approved storage **outside the instance**. Reopen the local record and check it against terminal A before deleting the stack. Files under `$HOME` on EC2 disappear with the root volume.

## 2. Remove the lab containers

If you skipped deployment, continue to step 3. Otherwise, in **terminal A**, check the Compose project before removing anything.

```bash
cd "$HOME/fru-compose"
pwd
docker compose ps -a
docker compose config --volumes
```

Confirm that you're in the lab directory and recognize the services from chapter 02. The supplied configuration declares a named volume called `dbdata` for subscriber records. If the directory or project is unfamiliar, stop and check with the owner.

Choose **one** cleanup option for your own deployment. If you're deleting the self-paced stack, use the second option after saving your evidence.

- **Keep subscriber records on this host** for another run. This removes the lab containers and project network while retaining the named volume.

```bash
docker compose down
```

- **Delete the lab's subscriber records** only if you own the data and no longer need it. This option also removes the project's named and attached anonymous volumes. You will need to recreate the subscriber to repeat the lab.

```bash
docker compose down --volumes
```

Verify the result. With the default lab directory, the Compose project name is normally `fru-compose`.

```bash
docker compose ps -a
PROJECT=$(docker compose config | awk '/^name: / {print $2}')
echo "Checking project: ${PROJECT:?Check the project name}"
docker network ls --filter "label=com.docker.compose.project=${PROJECT:?}"
docker volume ls --filter "label=com.docker.compose.project=${PROJECT:?}"
```

**Expected result** — No containers or networks remain for this project. The volume list should be empty after `down --volumes`. If you chose to keep subscriber records, expect the project's `dbdata` volume. For unexpected rows, confirm the project directory and review the previous command's output. See the [Docker Compose cleanup reference](https://docs.docker.com/reference/cli/docker/compose/down/) for volume behavior.

## 3. Release the AWS resources

**If an organizer provided the host**, close your Session Manager sessions and return the environment as instructed. Skip the self-paced steps below.

### Delete the chapter 01 CloudFormation stack

The [lab.yaml](../01-environment-setup/lab.yaml) stack is designed for one lab session. If the host rebooted during the lab, repeat [chapter 01, step 3](../01-environment-setup/README.md#3-check-the-host-in-terminal-a) before resuming. Kernel updates can require rebuilding gtp5g.

When finished, close both EC2 sessions. Return to the **local Bash terminal** from chapter 01. Stop port forwarding with **Ctrl+C** if it is still running. If you opened a new terminal, restore the profile and Region from chapter 01 and set `STACK` to the **recorded** name.

```bash
aws sts get-caller-identity
echo "$AWS_REGION ${STACK:?Set the recorded stack name}"
aws cloudformation describe-stacks --stack-name "$STACK" \
  --query 'Stacks[0].{ID:StackId,State:StackStatus,Outputs:Outputs}' --output json
```

Match the account, Region, stack and outputs to your records before proceeding. For a running instance, open **EC2 → Instances → Storage** and record its volume ID. If stack creation rolled back, outputs may be missing. Check the stack's **Resources** and **Events** tabs to confirm ownership.

> [!WARNING]
> Deleting this stack terminates the instance and deletes its root volume, including any evidence and subscriber records still on the host.

```bash
aws cloudformation delete-stack --stack-name "${STACK:?}"
aws cloudformation wait stack-delete-complete --stack-name "$STACK"
```

The [delete request](https://docs.aws.amazon.com/cli/latest/reference/cloudformation/delete-stack.html) starts cleanup. Wait for the second command to succeed. If it fails, inspect **CloudFormation → Stacks → Events** for the resource and reason before retrying.

Verify **DELETE_COMPLETE** in the CloudFormation **Deleted** view. In the same Region, check the recorded IDs in EC2 and VPC. The instance should be terminated or absent, and the EBS volume and VPC should be gone. In IAM, confirm the role and instance profile are gone using the names from `RoleName` and `ProfileName`.

Paste the full block, including the braces, and enter the recorded names when prompted.

```bash
{
  read -rp 'Recorded RoleName: ' ROLE
  read -rp 'Recorded ProfileName: ' INSTANCE_PROFILE
  aws iam get-role --role-name "${ROLE:?}" --query 'Role.RoleName'
  aws iam get-instance-profile --instance-profile-name "${INSTANCE_PROFILE:?}" \
    --query 'InstanceProfile.InstanceProfileName'
}
```

Expect `NoSuchEntity` for both lookups. An access error leaves deletion unverified. Skip these lookups if creation rolled back before creating those resources. Continue to **Check your understanding**.

### Release an independently created instance

**If you created the EC2 instance for this lab**, closing a terminal or removing containers leaves the instance running. Decide whether to keep the environment or finish the lab.

| Your plan | What to do |
| --- | --- |
| Resume later | Stop the dedicated instance if appropriate. Retained EBS volumes and other resources can still incur charges. On restart, repeat [chapter 01, step 3](../01-environment-setup/README.md#3-check-the-host-in-terminal-a) before deploying the core. |
| Finish permanently | Save any records you need outside the instance, then follow the termination steps below. |

1. In the Amazon EC2 console, open **Instances**. Match the Region and instance ID to chapter 01. Under **Storage**, note the attached EBS volume IDs and their deletion settings.
2. Confirm that the instance belongs exclusively to this lab. [Termination is permanent](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/terminating-instances.html). A Docker volume kept in step 2 can still be lost when its underlying EBS volume is deleted.
3. Select the instance and choose **Instance state → Terminate (delete) instance**. Confirm the ID again, choose **Terminate (delete)**, and wait for the state to change to `terminated`.
4. Under **Elastic Block Store → Volumes**, check the recorded IDs. Review any [volumes preserved after termination](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/preserving-volumes-on-termination.html) and any other billable resources you created specifically for the lab. Keep shared resources and data you still need.

## Check your understanding

The project has no containers left, but the EC2 console still shows `running`. Is cleanup complete?

<details>
<summary>Show answer</summary>

The Compose project is down. The EC2 instance is still running and can incur charges. Follow the appropriate ownership path above, then check retained storage separately.

</details>

**Workshop complete** — You traced a camera's uplink through the 5G core, evaluated the receiver's evidence, and identified what a single-host test can establish. Keep the baseline report for your next experiment.

[← Previous](../05-deployment-limitations/README.md) · [Workshop 1 home](../README.md) · [All workshops](../../README.md)
