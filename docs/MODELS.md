# Choose a model

Use **Setup** to save a starter preset. Use **Models** for an explicit selection or choose a provider inside a project chat. Interactive OpenCode and the automated queue have separate settings.

## Subscriptions and API access

1. On the computer where the chat will run, open **OpenCode Desktop** and select **Connect provider**. You can launch it from **Desk → Setup → Models**.
2. Choose the sign-in method your account supports.
   - **ChatGPT Plus or Pro** — choose OpenAI, then **Sign in with ChatGPT** if offered. Complete the official browser flow.
   - **GitHub Copilot** — choose GitHub Copilot and complete device authorization using the account that holds the subscription. Your organization may restrict access.
   - **API billing** — choose the provider and use its official API key option. API usage can be separately metered even when you have a chat subscription. Review spending limits and data handling before sending code.
3. Return to Desk and select **Refresh models**. Pick a tool-capable model and confirm the active account. For a remote session, sign in directly on the worker as the same operating system user. Existing interactive chats also support OpenCode’s `/connect` and `/models` commands.
4. For another chat on the controller, open **Models → Choose provider model**. Search the OpenCode catalog by provider or model, select the exact ID and click **Chat**. Pick a folder on **This Mac** and confirm. Desk starts OpenCode Mini with that ID. A catalog entry alone cannot activate a plan.
5. To switch accounts or disconnect, use OpenCode’s own authentication controls. Do not paste tokens, device codes or cookies into Desk goals or issues.

The sign-in methods and models available depend on OpenCode, the provider and your plan. Check [OpenCode’s provider guide](https://opencode.ai/docs/providers/) for current options. If a provider offers only API access, a consumer subscription alone may not work. Desk does not reuse browser cookies, pool subscriptions or transfer credentials to workers.

## Automated agents

OpenCode Desk supports connected accounts in **Goals → New goal**, **Queue → New task**, **Add agent**, and tasks started from the editor or Skills. A provider-only workflow can run without Ollama. For a mixed workflow also set up [Ollama](#ollama).

1. On the computer that owns the project, sign in to a [supported account](#subscriptions-and-api-access) with OpenCode. Use the same operating system account as the Desk worker. Verify your plan permits automated use and the model supports tools. If you intend to use a subscription, check that OpenCode is signed in through that plan. A model ID alone does not tell Desk how the request will be billed.
2. In **New goal**, enter the outcome and use **Change** to choose a trusted folder. Keep **Plan and assign lanes** for an automated workflow. Start with a small lane limit. Select **Verify outputs with an independent reviewer** for a final check.
3. Under **Model source**, choose **Subscription or API · OpenCode**. The list comes from OpenCode on the workspace computer. Select the exact model. If the list is empty, check the provider connection in OpenCode Desktop on that computer, then click **Refresh**. From the main Models page you can also choose a provider model and click **Goal**.
4. Choose **Use provider for** from the options below. For a mixed workflow, choose **Auto** or pin a specific Ollama model for the remaining roles.
5. Review the scope, workspace and lane limit. Uncheck **Start when queued** to keep the project paused. Confirm the provider authorization last, then click **Create goal**. Changes to these choices clear approval. Open the goal to check each assignment and model. Click **Start lanes** when ready.

| Use provider for | Connected OpenCode account | Ollama |
| --- | --- | --- |
| Entire workflow | Planner, follow-ups, builders, tests, docs, researchers, reviews and repairs | Unused |
| Planner only | Initial planner | Implementation, follow-ups, repairs and reviews |
| Builders, testers, writers & researchers | Implementation, tests, docs, research and repairs | Planner and reviewers |
| Reviewers only | Review assignments including rechecks | Planner, implementation, research and repairs |

![Example of a reviewers-only project using a provider account and Ollama](provider-routing.png)

*Example selection using a test catalog. Your available models and account terms may differ.*

### A small mixed workflow

Try the [calculator example](GUIDE.md#plan-a-project-and-check-its-outputs) with a lane limit of two, independent review on and **Reviewers only** selected. Set **Ollama routing** to a local model that supports tools. The local planner schedules a local builder and a provider reviewer. The reviewer reads the declared output and returns a verdict. Two lanes leave no room for an automatic repair. Higher budgets may allow a local repair followed by another provider review.

The lane limit counts automatic assignments after the planner. One assignment may make multiple requests. It is not a cap on tokens, cost or subscription usage. Manually added agents are separate. **New task** and **Add agent** offer one model choice for the assignment and its automatic follow-ups. For different providers on individual tasks, create a goal with **Let me add agents** and choose the source separately in each **Add agent** form. Link work using **Wait for earlier tasks**. New agents default to Ollama and do not inherit paid approval from other tasks.

### What happens when a provider runs

- OpenCode handles the provider login on the execution computer. Desk sends the approved model ID and task over the existing worker connection. It does not copy account tokens between devices. If your login changes, queued work will use the active credentials at execution time. Pause or cancel pending work before switching accounts.
- The provider may receive the goal, instructions, selected skill, decisions, prerequisite excerpts, file contents and tool results. **Reviewers only** still sends project content to the reviewer. A remote model can also receive the output of a local agent.
- The worker runs OpenCode 2 in standalone mode with an isolated configuration, a pinned model and restricted [tool permissions](https://opencode.ai/docs/permissions/). Project-defined providers, custom plugins and interactive-only models may be unavailable. Use a built-in integration connected via OpenCode. Some catalog models lack tool support or subscription access.
- Desk rechecks availability before sending the assignment. A missing model or provider error stops that agent. Desk does not switch accounts, route to another provider or retry an invalid paid plan automatically. The provider or OpenCode may have their own retry behavior. Check your provider dashboard before retrying.
- **Pause queue** prevents future starts. **Cancel** attempts to stop an active task. Already submitted requests can still finish or be billed. Queued approvals survive a relaunch. Retry shows the approved scope again. To change the model or folder, cancel pending assignments and create a new task or goal.
- Updating from 1.5 preserves previous local tasks. They have no external authorization. Back up your support folder before updating and restore the matching backup if downgrading.

## Ollama

For a graphical install use **Setup → Local → Models → Get Ollama**. Launch the app, return to Desk, refresh and download a recommended model. This uses [Ollama’s local download interface](https://docs.ollama.com/api/pull). Your preset pins the selected local model for new goals. Check the [setup instructions](INSTALL.md) for first-run help.

### Optional command-line steps

Install [Ollama](https://ollama.com/download) on each device that will serve open models. Start the app or, for a CLI install, run `ollama serve` in its own terminal. Keep the default loopback address. In a second terminal run the following.

```sh
ollama pull qwen3:4b
ollama list
ollama show qwen3:4b
```

This example downloads [Qwen3 4B](https://ollama.com/library/qwen3:4b). Review the model license, download size and available memory. You may substitute another local model that supports tool calls. For larger projects, use a capable coding model and sufficient context. A small model can struggle with planning or strict JSON.

- On the controller, open **Models**, press ⌘R and find the model under **Open models**. **Chat** launches a local OpenCode Mini session. Select a trusted local project. Check the active model before sending a prompt.
- **Goal** pins that model for a new automated project. Choose the folder separately. A model on Windows can work on a project on the Mac, and vice versa. See [network setup](NETWORK.md).
- **Workers → Compare local models** shows memory estimates. Automatic routing favors an already loaded tool-capable model, then a larger model that fits. Manual pins can exceed free memory. Use smaller models, close unused applications or inspect `ollama ps` if a load fails.
- The Ollama catalog filters cloud references and accepts simple local tags such as `qwen3:4b`. Namespaced model names containing slashes are unsupported in this version. To use a local alias, run `ollama cp vendor/model:tag mymodel:local` with your installed model name, then refresh. Never disguise a cloud service as a local model.
- Desk reads Ollama’s [model catalog](https://docs.ollama.com/api/tags), checks model capabilities and uses the [OpenAI-compatible endpoint](https://docs.ollama.com/api/openai-compatibility). Keep the service at `127.0.0.1:11434`. A worker contacts its own loopback service over an SSH-launched helper. No Ollama firewall rule is required.

If the list is empty, run `ollama list` on the model host and check the Ollama app is running. On macOS try `curl --noproxy '*' http://127.0.0.1:11434/api/tags`. If **Tools** says No, install a tool-capable model or update Ollama. If OpenCode reports a context error, shorten the assignment and check the model’s actual context settings. Desk advertises a 16,384-token context and 4,096-token output limit to queued agents. Available context depends on the runtime.

**Privacy boundary.** Open-weight describes model distribution. It does not guarantee private execution. Use trusted Ollama installations, review project settings and integrations, and verify where a model is served. A provider chat can transmit prompts, files and tool results to an external service. Running Ollama does not change the default provider of existing OpenCode chats.
