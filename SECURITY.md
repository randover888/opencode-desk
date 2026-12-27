# Privacy and responsible reporting

Desk runs with your macOS account’s permissions. Only open trusted projects. OpenCode can run project configuration and tools. Use separate accounts and disposable branches when appropriate. Agent restrictions, file filters and the optional Python checker are defense in depth. They cannot make untrusted code safe.

- The local queue, goals, decisions, model responses and pairing details live under `~/Library/Application Support/OpenCode Desk Community`. They are ordinary files. Restrict access and protect backups.
- Desk reads saved chat metadata and previews from OpenCode on each device. OpenCode owns session storage and provider authentication. Interactive providers and integrations can receive project content and incur charges.
- Automated provider access is opt-in per task tree and role scope. OpenCode uses the current credentials on the execution device, which may draw on subscription quota or paid API access. A provider can receive goal details, prerequisite summaries and file contents. Protect the queue and worker accounts. Pause or cancel paid work before changing credentials. See [agent routing](docs/MODELS.md#automated-agents).
- Paired workers have shell access under the configured SSH user. Remote files, task context and test snapshots may pass through the controller. Desk uses verified SSH over Tailscale and contacts Ollama on the model host’s loopback interface. A temporary local adapter is used for Ollama tasks. Provider tasks use OpenCode’s native integration.
- Never commit authentication files, prompts containing secrets, pairing files, databases, private keys or personal logs. Redact usernames, paths, IP addresses, account information and device identifiers from issue reports.

For a security concern use **Security → Report a vulnerability** on GitHub if available. Otherwise open an issue requesting a private contact channel without disclosing technical details. For suspected exposure revoke the affected key or token first and disconnect affected workers. See [disconnect instructions](docs/NETWORK.md#disconnect-a-worker).

## First run and updates

The wizard stores only the preset and model identifiers in its preferences file. Catalog checks do not submit an inference prompt. Downloads contact Ollama’s registry through the local service. The disk image bundles Python and Sparkle. Sparkle checks GitHub according to your update preferences and verifies the feed and archive against the embedded public key. A signed update feed does not establish Apple notarization of a first install. Review the release notes before opening a build.

The optional graphical pairing flow creates a local key without a passphrase after confirmation for unattended SSH. Keep FileVault enabled and revoke the public key on workers if the controller is lost. The worker grants shell access to the authorized key. Use the [restricted setup instructions](docs/PAIRING.md) and avoid administrator accounts.
