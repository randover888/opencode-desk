# OpenCode Desk

**An all-in-one AI workstation for macOS.** Pick up a chat, edit the project, send work to agents and review their changes in one window. Start with one Mac or add your own Mac and Windows workers over Tailscale.

[Download the setup ZIP](https://github.com/randover888/opencode-desk/releases/latest/download/OpenCode-Desk-Setup.zip) · [Installation](docs/INSTALL.md) · [Choose a model](docs/MODELS.md) · [Connect devices](docs/NETWORK.md) · [User guide](docs/GUIDE.md)

![OpenCode Desk showing the Mac dashboard and four example chats](docs/overview.png)

*Desk 1.5.0 with example projects. Independent community companion for [OpenCode](https://opencode.ai/).*

## Get started

1. Install [OpenCode Desktop 2](https://opencode.ai/download) in Applications. Launch it once. On a new Mac, run `xcode-select --install` in Terminal and finish installing Apple’s Command Line Tools.
2. Download and expand the [setup ZIP](https://github.com/randover888/opencode-desk/releases/latest/download/OpenCode-Desk-Setup.zip). Open Terminal, type `cd ` with a trailing space, drag the expanded folder into Terminal and press Return.
3. Review the installer and run `/bin/zsh Install.command`. It checks the prerequisites, builds from source, verifies the local signature and opens **OpenCode Desk Community** from your Applications folder.
4. In **Projects → Browse This Mac**, choose a trusted project folder and click **New chat**. Type `/connect` and then `/models` in OpenCode, or [run an open model locally](docs/MODELS.md#ollama).

Already have Git and the prerequisites?

```sh
git clone https://github.com/randover888/opencode-desk.git
cd opencode-desk
/bin/zsh Install.command
```

## Choose where your work runs

| I want to… | Start here | What you need |
| --- | --- | --- |
| Chat using my subscription or API account | [Models → Choose provider model](docs/MODELS.md#subscriptions-and-api-access) | An account supported by OpenCode, such as ChatGPT Plus or Pro, or GitHub Copilot |
| Chat with an open-weight model on my Mac | [Models → Chat](docs/MODELS.md#ollama) | Ollama and a downloaded model |
| Plan, build, test and review a change | [Goals → New goal](docs/GUIDE.md) | A tool-capable Ollama model on this Mac or a paired device |
| Use a second Mac or a Windows GPU | [Workers → Pair device](docs/NETWORK.md) | Same-account Tailscale devices, OpenSSH, Python and OpenCode 2 |
| Browse files, compare edits or explore research libraries | [Editor or Research](docs/GUIDE.md) | A trusted project, or local Obsidian and Zotero data |

**Interactive chats** use your OpenCode provider permissions and billing. **Automated goals** use Ollama only. Desk never switches a queued task to a paid provider. Models, subscriptions and API credit are separate. Check the active provider before sending project content.

## Release scope

The Mac is the controller. Pair up to one additional Mac and one Windows PC. Desk can run a task where the files live and use a model on another paired machine. It does not sync folders or combine device memory. The controller must stay awake for queued work.

This release builds on your Mac and uses ad hoc signing. It has no notarized binary. Tested on Apple silicon with macOS 26.6 and OpenCode Desktop 2.5.1. Automated checks use disposable projects, simulated SSH peers and model responses. Physical multi-device pairing and paid account access need verification on your setup.

[Setup and troubleshooting](docs/INSTALL.md) · [Privacy and reporting](SECURITY.md) · [Development](docs/DEVELOPMENT.md) · [MIT license](LICENSE) · [Bundled components](vendor/)
