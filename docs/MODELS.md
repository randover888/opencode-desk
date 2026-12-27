# Choose a model

Use **Models** for an explicit selection or choose a provider inside a project chat. Interactive OpenCode and the automated queue have separate settings.

## Subscriptions and API access

1. On the computer where the chat will run, open **Projects**, browse to a trusted folder and start **New chat**. Use the full OpenCode terminal for first-time sign-in.
2. Type `/connect`. Choose the sign-in method your account supports.
   - **ChatGPT Plus or Pro** — choose OpenAI, then **Sign in with ChatGPT** if offered. Complete the official browser flow.
   - **GitHub Copilot** — choose GitHub Copilot and complete device authorization using the account that holds the subscription. Your organization may restrict access.
   - **API billing** — choose the provider and use its official API key option. API usage can be separately metered even when you have a chat subscription. Review spending limits and data handling before sending code.
3. Type `/models` and select an available model. Verify the provider and model shown before sending a prompt. For a remote session, authenticate on that device. If browser login is difficult over SSH, sign in directly there as the same user.
4. For another chat on the controller, open **Models → Choose provider model**. Search the OpenCode catalog by provider or model, select the exact ID and click **Choose folder**. Pick a folder on **This Mac** and confirm. Desk starts OpenCode Mini with that ID. A catalog entry alone cannot activate a plan.
5. To switch accounts or disconnect, use OpenCode’s own authentication controls. Do not paste tokens, device codes or cookies into Desk goals or issues.

The sign-in methods and models available depend on OpenCode, the provider and your plan. Check [OpenCode’s provider guide](https://opencode.ai/docs/providers/) for current options. If a provider offers only API access, a consumer subscription alone may not work. Desk does not reuse browser cookies, pool subscriptions or transfer credentials to workers.

## Ollama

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
- Queued work only routes to Ollama. The catalog filters cloud references and accepts simple local tags such as `qwen3:4b`. Namespaced model names containing slashes are unsupported in this version. To use a local alias, run `ollama cp vendor/model:tag mymodel:local` with your installed model name, then refresh. Never disguise a cloud service as a local model.
- Desk reads Ollama’s [model catalog](https://docs.ollama.com/api/tags), checks model capabilities and uses the [OpenAI-compatible endpoint](https://docs.ollama.com/api/openai-compatibility). Keep the service at `127.0.0.1:11434`. A worker contacts its own loopback service over an SSH-launched helper. No Ollama firewall rule is required.

If the list is empty, run `ollama list` on the model host and check the Ollama app is running. On macOS try `curl --noproxy '*' http://127.0.0.1:11434/api/tags`. If **Tools** says No, install a tool-capable model or update Ollama. If OpenCode reports a context error, shorten the assignment and check the model’s actual context settings. Desk advertises a 16,384-token context and 4,096-token output limit to queued agents. Available context depends on the runtime.

**Privacy boundary.** Open-weight describes model distribution. It does not guarantee private execution. Use trusted Ollama installations, review project settings and integrations, and verify where a model is served. A provider chat can transmit prompts, files and tool results to an external service. Running Ollama does not change the default provider of existing OpenCode chats.
