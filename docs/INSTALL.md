# Set up OpenCode Desk

Start with one Apple silicon Mac running macOS 14 or newer. Check **Apple menu → About This Mac** for an Apple M-series chip. You need internet access for downloads. Local models need several gigabytes of free space. You can add another Mac or Windows PC later.

## Install the app

1. Read the [v1.7.0 community release notes](https://github.com/randover888/opencode-desk/releases/tag/v1.7.0). Download [OpenCode-Desk-Mac.dmg](https://github.com/randover888/opencode-desk/releases/download/v1.7.0/OpenCode-Desk-Mac.dmg). The app has an ad hoc signature with no Apple Developer ID or notarization.
2. Open the disk image in Downloads. Double-click **OpenCode Desk Community** and choose **Install and Open** to put a copy in your personal Applications folder. Alternatively, drag the app to the Applications shortcut, then launch the installed copy.
3. Eject the OpenCode Desk disk in Finder. Next time, find **OpenCode Desk Community** with Spotlight.
## First open

Apple has not notarized this community build. macOS may refuse to launch it. Unverified software can put your data at risk. If macOS warns of malware or damage, stop. Do not override those warnings.

If macOS says it cannot verify the developer, check that the download came from this repository’s release page. The release includes **SHA256SUMS** for integrity checks. Only if you trust the source and are confident the app is intact, follow [Apple’s instructions for an app-specific exception](https://support.apple.com/102445). After trying to open the installed copy, go to **System Settings → Privacy & Security**. If **Open Anyway** is available for OpenCode Desk Community, review the prompt and decide whether to allow this copy. Keep Gatekeeper enabled. On managed Macs, ask your administrator.

The Sparkle signatures protect update files. They do not verify the publisher with Apple.

**Upgrading from 1.5 or 1.6?** Quit Desk and privately back up the support folder below. In Finder, choose **Go → Go to Folder**, enter `~/Applications`, and drag the new app there. Choose **Replace**. Open the new copy. Existing goals and permissions persist. Check your queue before restarting work.

## Start

Pick a preset. You can change it later in **Setup** or **OpenCode Desk → Set up Desk** (⌘,).

![First-run choices with example system details](setup.png)

| Preset | What a new goal uses | Install |
| --- | --- | --- |
| Local | An open model on this Mac | OpenCode Desktop and Ollama |
| Subscription or API | A supported account for every role | OpenCode Desktop |
| Hybrid | Open model for planning and building, account for reviews | OpenCode Desktop and Ollama |

All three need **OpenCode 2**. Click **Get OpenCode**. On the [official download page](https://opencode.ai/download), choose macOS Apple silicon. Drag OpenCode to **Applications** and open it once. Return to Desk and click **Check again**. The Mac disk image includes Desk’s own Python runtime. No Terminal, developer tools or package manager are required.

## Models

- **Subscription or API** — click **Open OpenCode**. In OpenCode Desktop choose **Connect provider**. Select your provider and sign in using the plan option offered. Complete the browser prompts. For API billing, enter your key in OpenCode only. Back in Desk, click **Refresh models** and select a tool-capable model you have access to. A chat subscription may exclude API or automated usage. Check your plan before starting. See [provider options](MODELS.md#subscriptions-and-api-access).
- **Local** — click **Get Ollama**, install the [Mac app](https://ollama.com/download/mac) in Applications and open it. Return to Desk, click **Refresh models** and use an installed model with tool support or choose **Download model**. Desk suggests a [Qwen3](https://ollama.com/library/qwen3) size based on memory. Check available space, data costs and the model license. Progress is per layer. Keep Desk open while downloading. Retry to resume a stopped download. Choose a smaller model if the Mac slows down.
- **Hybrid** — do both. The account is used for review tasks in new automated goals. A single task starts locally. For individual agents, select a model source when adding each one. Confirm the actual model, account and folder before approving external work. [Review the agent guide](MODELS.md#automated-agents).

## Devices and test

1. On **Devices**, click **Continue** for a single Mac. You can skip Tailscale entirely. For extra computers, follow the [graphical pairing walkthrough](PAIRING.md).
2. Choose **Test my setup**. Correct any **Check** result and run again. Desk checks OpenCode, the queue, relevant local tools, selected account catalog and any paired workers. It sends no model prompt and cannot verify billing or answer quality.
3. Click **Save preset**. Desk stores model choices on this Mac. A preset never authorizes spending, changes existing tasks or signs you in. Choose **Done** to open the workstation.
4. In Finder create a new empty folder named **Desk Demo** in your home folder. In Desk use **Setup → Test → Save preset** to choose **Local chat** or **Account chat**, select that folder, check the model and confirm. Ask “Reply with the word ready. Leave all files unchanged.” A provider reply may use quota or money. Try [your first automated task](GUIDE.md) when ready.

## Fix a setup problem

| Symptom | What to try |
| --- | --- |
| OpenCode missing | Confirm the app is named OpenCode in the system Applications folder. Open it, finish required prompts and refresh. |
| No provider models | Sign in on the computer holding the project. Check the selected plan and refresh. Only built-in integrations available to OpenCode’s standalone client appear for agents. |
| No local models | Open Ollama. Download a recommended model and refresh. Check free space. Chat-only and cloud models are excluded from local automation. |
| Queue offline | Quit every copy of Desk, reopen the installed app and test again. |
| Cannot see a folder | Use an ordinary folder inside your home folder. Allow macOS access to just the selected location. Hidden folders, links and drive roots are excluded. |
| No worker | Check both devices in Tailscale, then follow [pairing help](PAIRING.md). |

For help, [open an issue](https://github.com/randover888/opencode-desk/issues) with your versions and the redacted check result. Remove account details, keys, IPs and file paths.

## Updates and removal

Installed disk-image builds use [Sparkle](https://sparkle-project.org/) to check GitHub for signed updates. Choose **OpenCode Desk → Check for Updates** or **Update Settings**. Choose **Notify me**, **Automatic** for background downloads and installation when possible, or **Manual**. Save edits and finish agents before restarting. Updates cover Desk and its runtime. Update OpenCode, Ollama, Tailscale and model files separately.

Back up `~/Library/Application Support/OpenCode Desk Community` using Finder → Go → Go to Folder. It holds project history, pairing data, presets and the queue. For rollback, quit Desk, restore the older app and restore its matching data backup. To uninstall, [revoke worker access](PAIRING.md#disconnect), quit Desk and move the installed app to Trash. Remove the support folder only if you want to discard its contents. OpenCode accounts, chats and downloaded models remain on their respective computers.

Developers and users building locally can use the [source instructions](SOURCE.md).
