# Hands-on | Multi-agent coordination and state management with Amazon Bedrock Converse, Lambda and DynamoDB

[Português (Brasil)](README.pt-BR.md) · **TravelPilot** · AIP-C01 · Skill 2.1.1 · 45–60 min

When a travel advisor prepares a quote, two prices follow different rules. The airline charges each traveler. The hotel charges for a room each night. A couple can share a room, but each person still needs a ticket.

Now imagine the customer asks, “What if we stay just two nights?” Which parts of the quote should change? Which details should the assistant still know when the customer comes back tomorrow?

In a multi-agent system, a supervisor can delegate parts of a request to specialists. We'll use Amazon Bedrock to interpret the request and AWS Lambda to control the steps. You'll see the difference between carrying details into the next turn and saving a preference in DynamoDB.

## Meet TravelPilot

TravelPilot is a training assistant for a fictional agency. You're preparing a five-day trip from São Paulo to Salvador for two travelers sharing a room. They have R$5,000 for round-trip flights and **four nights**. You'll check the price, shorten the stay, save a breakfast preference and try a budget that cannot cover even the flights.

The console is your interface. The AWS calls are real. Prices are fixed examples in reais. No bookings, live inventory or personal data are involved.

**Why use Converse?** Our account could not create [Bedrock Agents Classic](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html). This implementation uses four logical roles with distinct prompts on the same Nova Lite model. The supervisor Lambda runs the model calls and enforces the routes in Python. The trace you see is produced by our code. No Agents Classic or AgentCore setup is required.

## Architecture — Lambda supervision and Bedrock Converse

![Calls and permissions in one AWS account](architecture/1-en.png)

*Calls and permissions in one AWS account*

1. A console test or the CloudShell client sends the question to the supervisor.
2. The supervisor calls Converse to select a task. For a quote, the application runs Flight, Hotel and Budget in that order. Each specialist has its own model call.
3. The three tool Lambdas handle data and arithmetic. The supervisor cannot read the table directly.
4. Flight reads the route. Budget uses integer arithmetic and needs no database access.
5. Hotel reads the rates and profile. Only its role can write to the profile key.

[Compact Mermaid diagram](architecture/mermaid.md)

## Before you start
- [ ] Sign in to a dedicated AWS sandbox with an IAM identity. Select **US East (N. Virginia)**, `us-east-1`. Use that Region for every step.
- [ ] Confirm access to CloudShell, Nova Lite v1 on demand, Lambda, DynamoDB and CloudWatch Logs. You need to list, create and remove lab resources, create IAM roles with inline policies and pass those roles to Lambda. Use the console in a desktop browser.
- [ ] Use only synthetic requests. The single shared profile and CloudWatch logs are for a one-person exercise. No local CLI, website or CloudFormation stack is needed.

**Estimated cost** in us-east-1, December 2026, under US$1 for a short run with these inputs. This is an estimate, not a spending cap. Check [Bedrock](https://aws.amazon.com/bedrock/pricing/), [Lambda](https://aws.amazon.com/lambda/pricing/), [DynamoDB](https://aws.amazon.com/dynamodb/pricing/on-demand/) and [CloudWatch](https://aws.amazon.com/cloudwatch/pricing/). Storage and logs remain until deleted.

## Explore the project

Start with [lab.py](code/lab.py) to see how the console commands create and clean up resources. In [supervisor.py](code/supervisor.py), follow the call to `bed.converse` and the conditions that select the tools. Open [tool.py](code/tool.py) to check the arithmetic independently of the model. Compare the [events](https://github.com/higorbarbosa/hands-on-bedrock-multi-agent-travelpilot/tree/main/inputs) for tests 2 and 3 before running them. Only the follow-up carries the previous trip explicitly.

```text
📂 travelpilot211/
├── 📄 code/lab.py           → setup, team, test, audit, cleanup
├── 📄 code/supervisor.py    → Converse + Lambda Invoke
├── 📄 code/tool.py          → Flight, Hotel, Budget
└── 📂 inputs/               → budget.json, test-1…6.json, unconfirmed.json
```

### ☁️ What will you create?

| AWS resource | Name | Purpose |
| --- | --- | --- |
| DynamoDB | TravelPilot211 | Route, hotel rates and optional profile. |
| Lambda | TravelPilot211-Flight | Reads the round-trip price. |
| Lambda | TravelPilot211-Hotel | Reads rates and can update demo-01. |
| Lambda | TravelPilot211-Budget | Calculates total and balance. |
| Lambda | TravelPilot211-Supervisor | Routes requests and validates results. |
| IAM | TravelPilot211 + Flight, Hotel, Budget, Planner | Four execution roles, each with one inline policy. |
| CloudWatch Logs | /aws/lambda/TravelPilot211-… | One group per function. |

The first provisioning command is `setup`. It builds the tools. The `team` command adds the supervisor. The first supervisor test starts billable inference. Keep the generated `lab-state.json` private and intact until cleanup.

## Console walkthrough

### 1. Open the console and prepare the files

In Amazon Bedrock you may see **Agents (classic)**. The notice below explains why we use the runtime API directly. You can skip the agent creation wizard.

![Availability notice for Agents Classic](images/infra-console-01.png)

*Availability notice for Agents Classic*

[Download travelpilot211.zip](https://raw.githubusercontent.com/higorbarbosa/hands-on-bedrock-multi-agent-travelpilot/main/travelpilot211.zip). Keep it zipped. In the AWS search bar open **CloudShell** and wait for the prompt. Choose **Actions → Upload file**, then select the downloaded archive. CloudShell includes Python and Boto3 and keeps your home directory across sessions in this Region.

![Upload file in the Actions menu](images/infra-create-02.png)

*Upload file in the Actions menu*

Run this from the home directory. If the folder already exists, inspect it first. Never reuse another run’s state file.

```bash
mkdir travelpilot211 && cd travelpilot211 && unzip -q ~/travelpilot211.zip && ls && ls code && ls inputs
```

![Three scripts and eight example events](images/infra-create-03.png)

*Three scripts and eight example events*

Check for name collisions. All four counts must be zero. If a count is positive, stop and identify the owner before making changes.

```bash
python3 code/lab.py audit
```

![Initial inventory](images/infra-verify-04.png)

*Initial inventory*

### 2. Create the tools and inspect the catalog

Run the two stages below once. The second starts only if the first succeeds. Allow about a minute for IAM permissions to propagate. Keep this CloudShell tab open and use a second tab for service consoles.

```bash
python3 -u code/lab.py setup && python3 -u code/lab.py team
```

![Three tools become active before the supervisor](images/infra-create-05.png)

*Three tools become active before the supervisor*

Open **DynamoDB → Tables**. Select **TravelPilot211**. On-demand capacity suits this short, irregular test.

![Lab table in the console](images/infra-console-06.png)

*Lab table in the console*

Check the partition key `id` of type String. A single key identifies each independent record.

![Table details and key](images/infra-console-07.png)

*Table details and key*

Choose **Explore table items → Scan → Run**. Expect two items. GRU-SSA holds the return fare and SSA holds both room options. The customer profile doesn't exist yet.

![Catalog before the first preference](images/infra-console-08.png)

*Catalog before the first preference*

Open **SSA → JSON view**. Check the room rates and leave without saving. Mar costs R$380 without breakfast. Sol costs R$460 with breakfast. Both rooms fit two guests.

![Two rates for one shared room](images/infra-console-09.png)

*Two rates for one shared room*

### 3. Test the calculation before using AI

Open **Lambda → Event Functions** and filter for TravelPilot211. The first capture shows the tools during setup. Once team finishes, a fourth function appears.

![Flight, Hotel and Budget functions](images/infra-console-10.png)

*Flight, Hotel and Budget functions*

Select **TravelPilot211-Budget → Test**. We’ll invoke the tool directly, so no model is involved.

![Test tab for the budget tool](images/infra-console-11.png)

*Test tab for the budget tool*

Open [budget.json](inputs/budget.json) and copy its contents into **Event JSON**, replacing the sample. Use an unsaved test event. The parameter names identify people, nights, fare per traveler, nightly room rate and total budget. Choose **Test**.

![Values for a two-person quote](images/infra-create-12.png)

*Values for a two-person quote*

Expand **Details** and read the body. Two tickets cost R$1,700. Four nights cost R$1,520. That leaves R$1,780 from the R$5,000 budget. Keep this independent check handy.

![Verified total of R$3,220](images/infra-verify-13.png)

*Verified total of R$3,220*

### 4. Follow a request through the supervisor

Return to CloudShell. Wait for the last function to become active before testing. You already ran `team` after `setup`.

![Deployment complete](images/infra-create-14.png)

*Deployment complete*

Refresh the Lambda list. Open the supervisor, the entry point for all six requests.

![Four Lambda functions](images/infra-console-15.png)

*Four Lambda functions*

Under **Configuration → General configuration**, check the timeout. Several model calls may run in sequence, so the supervisor has 90 seconds to respond.

![Supervisor timeout and memory](images/infra-console-16.png)

*Supervisor timeout and memory*

Open **Permissions** and select Amazon Bedrock in the resource summary. Converse uses the `bedrock:InvokeModel` permission. Check which model the role can invoke.

![Access to Amazon Nova Lite](images/infra-console-17.png)

*Access to Amazon Nova Lite*

Switch to AWS Lambda. Match the three targets with the tools you just created. This is how the supervisor gets real values from the sample catalog.

![Three allowed Lambda targets](images/infra-console-18.png)

*Three allowed Lambda targets*

#### A single fare

Start small. Can the supervisor answer a question about airfare without looking up a room? In **Test**, create a private event, replace the sample JSON with [test 1](inputs/test-1.json) and choose **Test**.

![Flight request in the Lambda console](images/infra-console-19.png)

*Flight request in the Lambda console*

Expand **Details**. Look for the R$850 fare and check which tools appear in `trace`. This list records application events.

![Flight only](images/infra-verify-20.png)

*Flight only*

Run the same request from the CloudShell directory where you unpacked the ZIP. The script prints the steps so you can compare them with the next request.

```bash
python3 code/lab.py test 1
```

![Flight result in CloudShell](images/infra-verify-21.png)

*Flight result in CloudShell*

#### Can two people travel for R$5,000?

Now ask for flights and four nights in one room. Predict the total using the numbers from step 3, then run [test 2](inputs/test-2.json).

```bash
python3 code/lab.py test 2
```

![Combined quote and returned session](images/infra-verify-22.png)

*Combined quote and returned session*

Why did three tools run this time? Once Nova identifies a quote request, the Python code follows a fixed sequence.

![How the quote is assembled](architecture/2-en.png)

*How the quote is assembled*

1. The supervisor asks Nova Lite to identify the task and extract the trip details.
2. Flight looks up the fare. Two tickets cost R$1,700.
3. Hotel finds Mar at R$380 per night. Four nights cost R$1,520 for the room.
4. Budget adds the two amounts in Python and checks the limit.
5. The supervisor checks the model’s classification and returns R$3,220 with R$1,780 left.

### 5. What does TravelPilot remember?

Ask “What if we stay only two nights?” The client saved the previous session in `lab-state.json` and sends it with [test 3](inputs/test-3.json). Run test 2 first, even if you already tried its JSON in Lambda.

```bash
python3 code/lab.py test 3
```

![Two fewer nights save R$760](images/infra-verify-23.png)

*Two fewer nights save R$760*

The total falls to R$2,460. The client supplied the missing context. What happens when someone comes back another day with an empty session? Follow the two paths below.

![Session context and saved preferences](architecture/3-en.png)

*Session context and saved preferences*

1. Request 2 returns the party size, nights and limit.
2. The client sends them back with the change to two nights.
3. A separate request to save breakfast requires confirmation before Hotel can write.
4. Hotel writes the preference under `demo-01` in DynamoDB.
5. Hotel can read that item on a later visit with no session history.

#### Try the same change twice

Run the first attempt without confirmation. The script omits the flag by default. Check for `CONFIRM_REQUIRED` before continuing.

```bash
python3 code/lab.py test 4
```

![Write paused for confirmation](images/infra-verify-24.png)

*Write paused for confirmation*

Now authorize the change. Compare [the confirmed event](inputs/test-4.json) with [the first attempt](inputs/unconfirmed.json). The flag represents a click in a demo. A production app would authenticate the traveler and bind consent to that specific change.

```bash
python3 code/lab.py test 4 --confirm
```

![Breakfast preference saved](images/infra-verify-25.png)

*Breakfast preference saved*

Return to **DynamoDB → Explore table items**, select the lab table and run **Scan → Run**. Look for a third item alongside the two catalog entries.

![Catalog and traveler profile](images/infra-console-26.png)

*Catalog and traveler profile*

Open `demo-01` in JSON view. Find the value `yes`. Leave it unchanged for the last two tests.

![Stored preference for demo-01](images/infra-verify-27.png)

*Stored preference for demo-01*

#### A new visit

Back in the supervisor’s **Test** tab, paste [test 5](inputs/test-5.json). Read the question before you run it. It asks for a hotel that matches the saved preference without revealing what that preference is.

![Hotel request without a session](images/infra-console-28.png)

*Hotel request without a session*

Choose **Test → Details**. Why did Sol replace Mar? Sol includes breakfast and costs R$460 per night.

![Sol matches the saved preference](images/infra-verify-29.png)

*Sol matches the saved preference*

Repeat the request in CloudShell. Compare the empty session with the profile lookup in the trace.

```bash
python3 code/lab.py test 5
```

![Profile lookup with an empty session](images/infra-verify-30.png)

*Profile lookup with an empty session*

Finally, [test 6](inputs/test-6.json) sets a R$500 limit. The flights alone exceed it. Check that TravelPilot reports the shortfall instead of silently dropping breakfast.

```bash
python3 code/lab.py test 6
```

![OVER_BUDGET — R$3,540 total, R$3,040 over the limit](images/infra-verify-31.png)

*OVER_BUDGET — R$3,540 total, R$3,040 over the limit*

### 6. Check the evidence in CloudWatch

Open the supervisor in Lambda and choose **Monitor**. Invocations and errors give you a starting point. A successful invocation can still return an over-budget quote.

![Lambda invocation metrics](images/infra-verify-32.png)

*Lambda invocation metrics*

Choose **View CloudWatch logs**. Open the most recent log stream. If a request is missing, check adjacent streams and widen the time range.

![Supervisor log streams](images/infra-console-33.png)

*Supervisor log streams*

Filter for `"Budget calculate"` including the quotes. Compare the three calculations. Nights changed in the second quote. The room rate and spending limit changed in the last one.

![Budget calculations across requests](images/infra-verify-34.png)

*Budget calculations across requests*

Replace the filter with `"Supervisor"`. Compare the task selected for a single flight with the task for a complete quote. These are application logs. Use only fictional data here.

![Routing decisions recorded by the supervisor](images/infra-verify-35.png)

*Routing decisions recorded by the supervisor*

#### If your results differ

- **AccessDenied** — Check the region, model access and execution role. A new IAM role can take a moment to propagate.

- **REVIEW** — Open [the supervisor](code/supervisor.py) and compare the last trace entry with the validation checks. Model responses can vary. Retry the original input before changing the rules.

- **Unexpected hotel** — Check the saved profile. Restarting CloudShell leaves DynamoDB intact. To repeat from scratch, clean up first and use a fresh directory.

### 7. Remove the lab

From the same directory, check the inventory. Keep `lab-state.json` until cleanup finishes. The full lab has four functions, one table, four roles and four log groups.

```bash
python3 code/lab.py audit
```

![Inventory before cleanup](images/infra-cleanup-36.png)

*Inventory before cleanup*

Confirm these resources belong to your run. Deleting the table also removes the sample profile. Run the commands below and wait for all four counts to reach zero.

```bash
python3 -u code/lab.py cleanup
python3 code/lab.py audit
```

![Final inventory with zero matching resources](images/infra-cleanup-37.png)

*Final inventory with zero matching resources*

If any count remains, inspect the corresponding service before deleting the local files. Once verified, remove only the directory and archive you created. Review each prompt.

```bash
cd "$HOME" && rm -ri travelpilot211 travelpilot211.zip
```

## Exam tips

- When a question mentions a follow-up, ask who supplies the previous values. For a future visit, look for durable storage tied to an identity.

- Separate routing, tool permissions and user consent. Selecting Hotel does not by itself authorize a write.

## Summary and conclusion

The most revealing question in this lab was “What if we stay only two nights?” The route was fixed in the catalog and the client supplied the party size and budget. A later visit used another source entirely, the profile in DynamoDB.

When you design a similar system, start with one request and trace each value back to its source. Let the model interpret the request, keep arithmetic and write checks in code, and add another specialist only when you can explain its job.
