# OpenCode Desk

**An all-in-one AI workstation for macOS.** Pick up a chat, edit the project, send work to agents and review their changes in one window. Start with one Mac or add your own Mac and Windows workers over Tailscale.

[Download v1.8.0 for Mac](https://github.com/randover888/opencode-desk/releases/download/v1.8.0/OpenCode-Desk-Mac.dmg) · [Release notes](https://github.com/randover888/opencode-desk/releases/tag/v1.8.0) · [Setup walkthrough](docs/INSTALL.md) · [Agent routing](docs/MODELS.md#automated-agents) · [Pair devices](docs/PAIRING.md) · [First project](docs/GUIDE.md)

> **Community build** — This release uses an ad hoc signature and has no Apple Developer ID or Apple notarization. macOS may block the first launch. Read the [first-open instructions](docs/INSTALL.md#first-open) before installing. Keep Gatekeeper enabled.

## Run several MacBooks from one Mac

[Follow the headless setup guide](docs/HEADLESS.md). Use one working screen for setup, then manage files, goals, chats and model capacity from **Workers** on the main Mac. Desk runs OpenCode tasks over SSH. For remote control of the macOS desktop, use Screen Sharing separately.

## Start with one Mac

**Version 1.8 includes a guided setup for Apple silicon Macs running macOS 14 or newer.** Use the DMG for graphical installation. The source ZIP is for developers.

1. Open the disk image, double-click **OpenCode Desk Community**, then choose **Install and Open**. Desk includes its own Python runtime.
2. Choose **Local**, **Subscription or API**, or **Hybrid**. Setup helps you install OpenCode Desktop, suggests a model for your Mac and downloads local models through Ollama. Connect accounts directly in OpenCode Desktop.
3. Skip **Devices** for a single Mac. To add your own computers later, return to **Setup → Devices**. [Follow the Mac and Windows instructions](docs/PAIRING.md).
4. Select **Test my setup → Save preset**. Start a chat or [give an agent its first task](docs/GUIDE.md). Change your choices anytime with **⌘,**.

![OpenCode Desk setup with Hybrid selected and example hardware](docs/setup.png)

The disk image supports automatic updates from GitHub. Use **OpenCode Desk → Update Settings** to choose notifications, automatic downloads or manual checks. [Installation and troubleshooting](docs/INSTALL.md) · [Build from source](docs/SOURCE.md)

## Choose where your work runs

| I want to… | Start here | What you need |
| --- | --- | --- |
| Chat using my subscription or API account | [Setup → Subscription or API](docs/MODELS.md#subscriptions-and-api-access) | An account supported by OpenCode, such as ChatGPT Plus or Pro, or GitHub Copilot |
| Chat with an open-weight model on my Mac | [Models → Chat](docs/MODELS.md#ollama) | Ollama and a downloaded model |
| Plan, build, test and review a change | [Goals → New goal](docs/GUIDE.md) | A tool-capable Ollama model, a supported OpenCode account or both |
| Use several Macs or a Windows GPU | [Setup → Devices](docs/PAIRING.md) | Same-account Tailscale devices, OpenSSH, Python and OpenCode 2 |
| Browse files, compare edits or explore research libraries | [Editor or Research](docs/GUIDE.md) | A trusted project, or local Obsidian and Zotero data |

**Local is the initial preset.** Hybrid uses a connected account for independent review. Change the model or scope in each new goal. External work requires explicit approval for the chosen model, roles and workspace. OpenCode uses the active account on the computer running the agent. A subscription may have limits, and an API key can incur separate charges. Lane counts do not cap spending. Desk never falls back to a paid model on its own.

## Release scope

The Mac is the controller. Pair multiple Macs and one Windows PC. Desk can run a task where the files live and use a model on another paired machine. It does not sync folders or combine device memory. The controller must stay awake for queued work.

![Example projects in the Desk workstation](docs/overview.png)

Independent community companion for [OpenCode](https://opencode.ai/). Tested on Apple silicon with macOS 26.6 and OpenCode Desktop 2.5.1. Automated checks use disposable projects, simulated SSH peers and model responses. Physical multi-device pairing and paid account access need verification on your setup.

[Setup and troubleshooting](docs/INSTALL.md) · [Privacy and reporting](SECURITY.md) · [Development](docs/DEVELOPMENT.md) · [MIT license](LICENSE) · [Bundled components](vendor/)
