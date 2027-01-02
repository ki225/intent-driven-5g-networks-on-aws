[Workshop 3 home](../README.md) · 07 · 10 min

# Execute network actions

You are the operator on duty. Review the proposed traffic change and decide whether to run it once. This chapter applies only to `TEST` plans. A different plan continues directly to [chapter 08](../08-intent-verification/README.md).

## 1. Confirm the scope

```bash
cat case.json
cat plan.json
cat topology.json
```

Check the mode, case ID, and target. In the AWS path, use terminal A on the Linux management host or in WSL. Keep the Workshop 2 UE running in terminal B and any API relay active. Leave the control-center server idle and confirm no other camera is using it. A baseline older than two hours requires a new case.

## 2. Decide in the terminal

```bash
lab execute
```

The command displays the plan and target, then waits for input. Choose one outcome.

- **Approve.** Type `APPROVE` followed by one space and the exact case ID shown at the prompt. In live mode the CLI records your decision, checks the current Pod identities, restart counts, tunnel address, and route, then sends the bounded test. In replay mode it loads a simulated response.
- **Reject.** Press Enter or enter any other text. The case records `REJECTED`. No second stream is sent.

Approval applies once to this case. The tool has no background scheduler. A changed topology stops the measurement. The gNB and UE continue to use free-ran-ue throughout.

The approval phrase records a human decision for one case. It grants no additional Kubernetes permissions. A read-only observer can review the same plan but cannot run a command in the UE Pod. If the Kubernetes API returns `Forbidden`, stop and review the context and [Pod permissions](../../02-5g-core-on-eks/03-deploy-5g-core/README.md#optional-check-of-your-kubernetes-permissions) used by `kubectl`. Keep any decision record for verification.

## 3. Inspect the decision

```bash
cat decision.json
if test -f after.json; then cat after.json; fi
```

For an approved accident replay, expect an offered load of 6,000 Kbit/s. In live mode the client exits after the 30-second window. There is no persistent sender setting to undo. If interrupted, confirm that the remote test has finished before trying another case.

| Observation | What to do |
| --- | --- |
| Plan validation failed before a decision | Keep the case for diagnosis. Review the original request and start a new case. |
| `APPROVED` but no `after.json` | Wait until the command has stopped. Verify as inconclusive and inspect the saved files. |
| Unexpected result before approval | The CLI refuses to send traffic if `after.json` already exists. Preserve the folder and start a new case. |
| UE restarted or receiver IP changed | Restore the path with [Workshop 2 recovery steps](../../02-5g-core-on-eks/06-city-traffic/README.md), then collect a fresh baseline in a new case. |
| Case already closed for execution | Keep the original decision. A new action requires a new case and approval. |

**Checkpoint** — Explain why an approved decision alone cannot establish intent fulfillment.

[← Previous](../06-action-planning/README.md) · [Next · Verify intent fulfillment →](../08-intent-verification/README.md)
