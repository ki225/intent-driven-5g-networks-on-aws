[Workshop 3 home](../README.md) · 03 · 5 min

# Define network intents

The dispatcher needs an outcome. The operator must decide what to measure and how much traffic this lab can safely offer. Keep those two decisions separate.

## 1. Read the request

```bash
cat request.txt
cat "$WS3/assets/scenarios.json"
```

Find the `accident` entry in the [scenario catalog](../assets/scenarios.json). Underline the words that describe a location, a service, and a threshold. The three locations are scenario labels applied to the same simulated UE. This exercise uses one session at a time.

## 2. Map the fields to their owners

| Field | Value for this exercise | Source |
| --- | --- | --- |
| `scenario` | `accident` | Dispatcher request |
| `location` | `downtown` | Dispatcher request |
| `service` | `emergency_video` | Controlled vocabulary for ambulance video |
| `min_uplink_mbps` | `5` | Explicit minimum in decimal Mbit/s |
| `max_mean_rtt_ms` | `30` | Local service policy |
| `offered_kbps` | `6000` | Local test profile, kept outside the intent |

The validator accepts only the four request fields above and checks them against the chosen exercise. It adds the RTT ceiling from the catalog. The application caps offered traffic at 6,000 Kbit/s for 30 seconds. The operator can decline even a valid plan.

Suppose the dispatcher asks for **100 Mbit/s** and the model extracts exactly that number. Would you start a test? The value disagrees with the fixed accident scenario, so the validator would stop here. Even with a matching catalog entry, a test capped at 6 Mbit/s could never demonstrate 100 Mbit/s. A capacity review would need different evidence.

## 3. Decide what is missing

Consider the request *Give the ambulance better video*. Could you verify it with this lab?

<details><summary>Show answer</summary>

Ask for the location and a measurable uplink minimum. A model that invented a rate would change the acceptance test. In this workshop a mismatched translation stops before planning. In an operational system, you would return the ambiguity to the requester.

</details>

**Checkpoint** — Write the acceptance rule using both metrics. Equality counts as a pass at each boundary. Loss and jitter remain diagnostic signals.

[← Previous](../02-network-observability/README.md) · [Next · Translate natural language into network intents →](../04-intent-translation/README.md)
