# Build an Intent-Driven 5G Network with Amazon Bedrock AgentCore and free5GC

As telecom networks grow, it gets harder for operators to adjust traffic settings by hand every time service demands change. A change that improves one service can also affect another service sharing the same network path. One way to manage these requests is to start with an *intent*.

But why do we need intent? Imagine a doctor requesting a stable, real-time video connection with an ambulance transporting a patient to the hospital. Should the doctor need to understand 5G QoS policies, bandwidth allocation, or which user plane function (UPF) to select? Ideally, the doctor should only need to describe what they want to achieve. The network should determine how to fulfill that request and adapt as network conditions change. This is the idea behind intent-driven networking.

In this post, I use free5GC on Amazon Elastic Kubernetes Service (Amazon EKS) to build a 5G lab where two video streams compete for bandwidth. With Amazon Bedrock AgentCore and Strands Agents, we will explore how multiple AI agents can work together to understand service requirements, assess network conditions, and negotiate bandwidth allocation to fulfill competing intents.

## 1. What is an intent in a 5G network?

In network management, an *intent* describes what you expect a service to deliver without specifying how to configure the network. This is the idea behind [3GPP TS 28.312, section 4.1](https://www.etsi.org/deliver/etsi_ts/128300_128399/128312/18.03.00_60/ts_128312v180300p.pdf).

For example, “Set the ambulance's video sender to 6 Mbit/s” tells me which setting to change. “Deliver at least 5 Mbit/s to the hospital” gives me a target I can verify. Achieving this seemingly simple goal may involve multiple network configurations, such as adjusting QoS policies, allocating bandwidth, or selecting a different UPF. With intent-driven networking, we only need to specify the desired outcome and let the network determine how to achieve it as conditions change.

## 2. Turn a service request into a measurable intent

Let's go back to the ambulance example. A dispatcher might send the following request:

> “An accident has occurred downtown. We need an emergency video uplink of at least 5 Mbit/s for the ambulance.”

How can we translate this request into something that a network management system can understand and verify?

In [Workshop 3](https://github.com/ki225/intent-driven-5g-networks-on-aws/blob/main/workshop/03-intent-driven-5g-with-bedrock/README.md), we explore how to translate a natural language request into a structured intent. We use a foundation model on Amazon Bedrock to extract key information from a dispatcher's message, including the scenario, location, service type, and requested uplink rate.


```json
{
  "scenario": "accident",
  "location": "downtown",
  "service": "emergency_video",
  "min_uplink_mbps": 5
}
```

The extracted information is then validated and enriched with additional requirements, such as latency limits, based on predefined service policies.

Once we have a measurable intent, we can compare it with actual network measurements to determine whether the service requirements are being met.

## 3. Why negotiate when you can calculate an allocation?

Now, let's introduce another service.

While the ambulance is transmitting video to the hospital, a nearby festival is also broadcasting a live concert over the same network. Both services request 6 Mbit/s of uplink bandwidth, but the shared network path can only support 8 Mbit/s.

Since emergency medical services have a higher priority in this scenario, we define different minimum service requirements for the two applications.

| Service | Requested bandwidth | Minimum throughput |
|---|---:|---:|
| Ambulance video | 6 Mbit/s | 5 Mbit/s |
| Festival broadcast | 6 Mbit/s | 1 Mbit/s |

We could easily calculate several ways to distribute the available bandwidth. But who gets to decide which stream slows down? And how much bandwidth is each service willing to give up?

If a single network operator manages both services, predefined policies may be sufficient to resolve the conflict. However, when different stakeholders have their own service objectives, priorities, and operational constraints, finding a mutually acceptable solution becomes more challenging.

This is where multi-agent negotiation can help. By assigning agents to represent different stakeholders, we can allow them to evaluate proposals, negotiate trade-offs, and reach an agreement within the available network resources.

## 4. Solution architecture on AWS

![Reference architecture showing the 5G core, central and edge user planes, and agent services on AWS](./architecture/diagram.png)

*Figure 1. The overall system architecture. In this post, we focus on the 5G network and the multi-agent negotiation components powered by Amazon Bedrock AgentCore.*

### 4.1 Follow the packets through the 5G network

Before diving into the multi-agent system, let's take a look at our 5G network environment. In this workshop, we use free5GC, an open-source project hosted by the Linux Foundation, as our 5G Core.

In the workshop we use Terraform to provision the [Amazon EKS environment](https://github.com/ki225/intent-driven-5g-networks-on-aws/blob/main/workshop/02-5g-core-on-eks/README.md) and Helm to deploy free5GC and free-ran-ue. The latter simulates the devices, called user equipment (UE), and the 5G base station (gNB). Each device establishes its own data session.

```mermaid
flowchart LR
    A["Ambulance UE"] --> G["Simulated gNB"]
    F["Festival UE"] --> G
    G -->|N3| U["free5GC UPF"]
    U -->|N6| P["DN"]
    P --> H["Hospital receiver"]
    P --> V["Festival receiver"]
```

*Figure 2. Both streams cross the same receiver-side limit. The receivers run on separate ports in one Pod.*

In our lab, both video streams travel from their respective devices through the simulated 5G base station and the 5G core powered by free5GC before reaching their destinations. To simulate network congestion, I use Linux Traffic Control (tc) to introduce a shared bandwidth limit at the receiver. This allows me to reproduce a scenario where multiple services compete for limited network resources and observe how different traffic management strategies affect each service.

### 4.2 Follow the decision through AWS

To make decisions based on network conditions, our agents need access to network measurements, service requirements, and tools that allow them to interact with the existing infrastructure. Amazon Bedrock AgentCore provides a managed environment for deploying and operating AI agents, with built-in support for tool integration, identity management, and observability. This makes it easier to connect agents with existing applications, databases, and monitoring systems.

In this workshop, we will use Amazon Bedrock AgentCore Runtime to host the multi-agent application built with Strands Agents. Each agent uses a foundation model from Amazon Bedrock and has its own role and responsibilities. To provide agents with a consistent view of the network, the controller collects network measurements and stores them as snapshots in Amazon DynamoDB. AgentCore Gateway exposes an AWS Lambda function as a tool through the Model Context Protocol (MCP), allowing the application to retrieve these snapshots during negotiation.

Observability is another important part of the architecture. At the network level, metrics such as throughput, packet loss, and jitter help us determine whether the network meets the service requirements. At the agent level, Amazon CloudWatch helps us monitor and troubleshoot agent execution. AgentCore also supports OpenTelemetry (OTel), which can provide deeper visibility into model invocations, tool calls, and the execution flow across agents when tracing is enabled.

## 5. Implement multi-agent negotiation with Amazon Bedrock AgentCore

### 5.1 Define agent roles and responsibilities

In [Workshop 4](https://github.com/ki225/intent-driven-5g-networks-on-aws/blob/main/workshop/04-agentic-5g-with-bedrock-agentcore/assets/aws/agent.py), the service agent checked whether the ambulance stream needed protection. The radio access network (RAN) agent checked whether the simulated 5G base station (gNB) was ready. The core network agent reviewed both assessments before recommending an action.

But what if both service owners need to approve the proposed rates? In Workshop 5, I kept the RAN and core agents for network checks. I replaced the single service agent with a mediator and two agents, one representing each owner. Each round adds three model calls, but I can now trace which rates each owner accepted, countered, or rejected.

| Role | Question | Possible response |
| --- | --- | --- |
| Radio access network (RAN) | Is the simulated gNB Pod ready? | `READY` or `HOLD` |
| Core | Did the shared receiver policer drop packets? | `CONTENDED` or `HOLD` |
| Mediator | Which pair of rates should the owners consider next? | Two integer rates in Kbit/s |
| Ambulance owner | Can the hospital accept these terms? | Accept, reject, or counter with two new rates |
| Festival owner | Can the production crew accept these terms? | Accept, reject, or counter with two new rates |

The first two roles review the evidence once. The mediator can open negotiations only if the RAN role returns `READY` and the core role returns `CONTENDED`. The RAN role has no cell load measurements. The core role has no authority to move a UPF.

Three projects inspired my approach to multi-agent coordination and negotiation. [AWS and Nokia](https://aws.amazon.com/blogs/industries/intent-based-nokia-network-slicing-powered-by-amazon-bedrock-enabling-intelligent-adaptive-5g-slicing/) describe agents that share event information and slice objectives. A [TM Forum Catalyst](https://inform.tmforum.org/research-and-analysis/proofs-of-concept/autonomy-breaks-without-coordination) shows how a conflict manager can check a proposed action against existing service commitments. [AGORAN](https://arxiv.org/abs/2508.09159) takes the next step by introducing a mediator that helps stakeholders choose among competing offers.

When designing a multi-agent system, consider who owns each decision, what information each agent needs, and how much coordination overhead you are willing to introduce.

### 5.2 Provide your agents with network context

Imagine the ambulance agent sees a congested link and the festival agent sees a sample from five minutes earlier. Both agents might make reasonable decisions based on the information they have, but those decisions could conflict with each other. To avoid this inconsistency, we need to provide all agents with a consistent view of the network before they start negotiating and voting.

```mermaid
sequenceDiagram
    participant C as Local Controller
    participant D as DynamoDB
    participant R as AgentCore Runtime
    participant G as AgentCore Gateway
    participant L as AWS Lambda
    participant B as Amazon Bedrock

    C->>C: Collect network measurements
    C->>D: Store network snapshot
    C->>R: Invoke runtime with snapshot ID

    loop Before each agent decision
        R->>G: Call get_snapshot via MCP
        G->>L: Invoke Lambda function
        L->>D: Retrieve network snapshot
        D-->>L: Network measurements
        L-->>G: Return snapshot
        G-->>R: Return tool response
        R->>R: Validate snapshot consistency
        R->>B: Provide context and limits
        B-->>R: Return structured decision
        R->>R: Validate proposed rates
    end
```

*Figure 3. Retrieving network context through AgentCore Gateway and MCP before each agent decision.*

During a negotiation round, the runtime supplies the current status, the pairs already offered, and the history of completed rounds. Each owner votes on the same proposal without seeing the other owner's vote for that round.

### 5.3 Coordinate the negotiation between agents

In our example, both the ambulance and the festival request 6 Mbit/s of uplink bandwidth. However, only 7.2 Mbit/s is available after reserving 0.8 Mbit/s for protocol overhead and traffic variations.

This is where multi-agent negotiation comes into play.

Based on the current network conditions and service requirements, the mediator agent generates an initial bandwidth allocation. Each service agent independently evaluates the proposal against its own objectives and preferences. It can accept the proposal, reject it, or generate a counteroffer with a different bandwidth allocation. This gives each agent the flexibility to propose its own solution within predefined network and service constraints.

```mermaid
sequenceDiagram
    participant A as Ambulance Agent
    participant M as Mediator Agent
    participant F as Festival Agent

    Note over A,F: Available bandwidth: 7.2 Mbit/s

    rect rgb(235, 244, 255)
        Note over A,F: Round 1
        M->>A: Propose 5.8 / 1.4 Mbit/s
        M->>F: Propose 5.8 / 1.4 Mbit/s
        A-->>M: Accept
        F-->>M: Counteroffer 5.2 / 2.0 Mbit/s
    end

    Note over A,F: ...

    Note over A,F: Agreement reached
    Note over A,F: Ambulance: 5.5 Mbit/s | Festival: 1.7 Mbit/s
```
*Figure 4. An example of multi-agent negotiation for bandwidth allocation using the offline replay in Workshop 5. Actual proposals and negotiation outcomes may vary when running with foundation models on Amazon Bedrock.*

The mediator considers previous proposals and counteroffers to generate a revised allocation. The negotiation continues until both agents accept the same rates in the same round, either agent rejects the proposal, or three rounds have passed.

The runtime and the local controller check each proposal and counteroffer independently. Both rates must be integers in Kbit/s, stay within each service's limits, and add up to at most 7,200 Kbit/s. The pair must differ from every pair the mediator has already put to a vote.

### 5.4 Apply the negotiated solution and verify the outcome

Once an agreement is reached, how do we apply it to the network? Depending on the use case, agents can invoke tools through Amazon Bedrock AgentCore Gateway to interact with the 5G Core or the underlying infrastructure. For example, these tools could update QoS policies, adjust traffic rates, or scale Kubernetes workloads.

The following diagram illustrates one possible implementation of this approach.

```mermaid
sequenceDiagram
    participant A as AI Agents
    participant G as AgentCore Gateway
    participant L as AWS Lambda
    participant K as Amazon EKS
    participant N as 5G Network

    A->>G: Invoke tool via MCP
    G->>L: Execute authorized action
    L->>K: Apply network configuration
    K->>N: Update network settings
    N-->>K: Network measurements
    K-->>L: Return results
    L-->>G: Tool response
    G-->>A: Verify service objectives
```
*Figure 5. An example of how AI agents can interact with network infrastructure through AgentCore Gateway and MCP to apply negotiated changes.*

In Workshop 5, we take a simpler approach by separating decision-making from network execution. The agents use a read-only MCP tool to retrieve network measurements, while a local controller applies the negotiated sending rates to the simulated UEs after receiving operator approval.

Once the changes are applied, we collect network measurements again and compare them with the original service objectives. This brings us back to the concept of intent-driven networking. Reaching an agreement between agents does not guarantee that the network can deliver the expected service quality.

## 6. Try it yourself

I’ve put together a series of [hands-on workshops on GitHub](https://github.com/ki225/intent-driven-5g-networks-on-aws/tree/main/workshop) so you can try these experiments yourself. For a closer look at how the 5G core works, see [5G Core Easy Learning](https://free-ran-ue.github.io/doc-5g-core-book/en/). You can also explore the [industry and research use cases](https://github.com/ki225/intent-driven-5g-networks-on-aws/tree/main/use-cases) or check out [5GCityVerse](https://github.com/ki225/5GCityVerse) for an on-premises implementation.

If you have any feedback or suggestions, feel free to reach out to me, [open an issue](https://github.com/ki225/intent-driven-5g-networks-on-aws/issues), or submit a pull request on GitHub.
