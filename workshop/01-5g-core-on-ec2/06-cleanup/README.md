[Workshop 1 home](../README.md) · 06 · 5 min

# Clean up lab resources

Save your evidence, stop the lab, and check which AWS resources remain. If you left the lab early, complete only the steps that apply to the resources you started.

> [!IMPORTANT]
> **Event participants** should follow the organizer's cleanup instructions. Leave shared hosts, volumes, and networking in place. **Self-paced participants** should verify the AWS account, Region, and instance ID before terminating a dedicated lab instance.

## 1. Save the results and stop traffic

1. Save your [chapter 04 results](../04-city-traffic/README.md) and [chapter 05 observations](../05-deployment-limitations/README.md) outside the instance. Include the UE interface, test time, sender and receiver rates, packet loss, and verdict. Exclude subscriber credentials.
2. If a traffic test or statistics display is still running, press `Ctrl+C` in that terminal. Stop the iperf3 receiver in **terminal B** if it is still listening.
3. If you opened a Session Manager port forwarding session in chapter 03, press `Ctrl+C` in the **local terminal** running that session. Keep **EC2 terminal A** open for the next step.

## 2. Remove the lab containers

If you skipped deployment, continue to step 3. Otherwise, in **terminal A**, check the Compose project before removing anything.

```bash
cd "$HOME/free5gc-compose"
pwd
docker compose ps -a
docker compose config --volumes
```

Confirm that you're in the lab directory and recognize the services from chapter 02. The supplied configuration declares a named volume called `dbdata` for subscriber records. If the directory or project is unfamiliar, stop and check with the owner.

Choose **one** cleanup option for your own deployment.

- **Keep subscriber records on this host** for another run. This removes the lab containers and project network while retaining the named volume.

```bash
docker compose down
```

- **Delete the lab's subscriber records** only if you own the data and no longer need it. This option also removes the project's named and attached anonymous volumes. You will need to recreate the subscriber to repeat the lab.

```bash
docker compose down --volumes
```

Verify the result.

```bash
docker compose ps -a
```

**Expected result** — No container rows remain for this project. If you see any, confirm the project directory and review the previous command's output. See the [Docker Compose cleanup reference](https://docs.docker.com/reference/cli/docker/compose/down/) for volume behavior.

## 3. Release the AWS resources

**If an organizer provided the host**, close your Session Manager sessions and return the environment as instructed. Skip the self-paced steps below.

**If you created the EC2 instance for this lab**, closing a terminal or removing containers leaves the instance running. Decide whether to keep the environment or finish the lab.

| Your plan | What to do |
| --- | --- |
| Resume later | Stop the dedicated instance if appropriate. Retained EBS volumes and other resources can still incur charges. |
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
