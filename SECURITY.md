# Privacy and responsible reporting

Desk runs with your macOS account’s permissions. Only open trusted projects. OpenCode can run project configuration and tools. Use separate accounts and disposable branches when appropriate. Agent restrictions, file filters and the optional Python checker are defense in depth. They cannot make untrusted code safe.

- The local queue, goals, decisions, model responses and pairing details live under `~/Library/Application Support/OpenCode Desk Community`. They are ordinary files. Restrict access and protect backups.
- Desk reads saved chat metadata and previews from OpenCode on each device. OpenCode owns session storage and provider authentication. Interactive providers and integrations can receive project content and incur charges.
- Paired workers have shell access under the configured SSH user. Remote files, task context and test snapshots may pass through the controller. Desk uses verified SSH over Tailscale and contacts Ollama on the model host’s loopback interface. A temporary local adapter is used for automated tasks.
- Never commit authentication files, prompts containing secrets, pairing files, databases, private keys or personal logs. Redact usernames, paths, IP addresses, account information and device identifiers from issue reports.

For a security concern use **Security → Report a vulnerability** on GitHub if available. Otherwise open an issue requesting a private contact channel without disclosing technical details. For suspected exposure revoke the affected key or token first and disconnect affected workers. See [disconnect instructions](docs/NETWORK.md#disconnect-a-worker).
