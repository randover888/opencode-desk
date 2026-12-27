# Optional developer install from source

For the Mac disk image use the [graphical installer](INSTALL.md). Source builds use system Python, local signing and manual upgrades. To join another computer to an existing Desk setup, see the [network guide](NETWORK.md).

## 1. Check your Mac

Use a current macOS release with an Apple developer toolchain that includes Swift, the macOS SDK and Python 3.9 or later at `/usr/bin/python3`. Desk was tested on Apple silicon with macOS 26.6. Intel Macs and earlier macOS releases are unverified.

Open Terminal using Spotlight. Run the following commands one at a time.

```sh
xcode-select -p
/usr/bin/python3 --version
/usr/bin/swiftc --version
```

If tools are missing, run `xcode-select --install`, accept Apple’s installer and wait for completion. Reopen Terminal. A full Xcode install also works after first launch and any requested component setup.

[Download OpenCode for macOS](https://opencode.ai/download), choose the build for your processor, move the app into **Applications** and open it once. Verify the client.

```sh
/Applications/OpenCode.app/Contents/Resources/opencode-cli --version
```

Look for version 2.x. Desk prefers that executable. With a CLI-only install it looks for `opencode` under `/opt/homebrew/bin`, `/usr/local/bin`, `~/.local/bin` and `~/.opencode/bin`. The reference build is 2.5.1. The app uses OpenCode’s session database and command flags, which can change between versions.

## 2. Run setup

Download **OpenCode-Desk-Setup.zip** from the [latest release](https://github.com/randover888/opencode-desk/releases/latest). For integrity verification, download **SHA256SUMS** beside the ZIP and run `shasum -a 256 -c SHA256SUMS` in that folder. Expect `OK`. If Safari expanded the ZIP automatically, keep a copy of the original archive for this check.

Double-click the ZIP to expand it. In Terminal type `cd `, drag the expanded **OpenCode-Desk-Setup** folder into the window and press Return. Review the scripts in a text editor. Run these commands from the folder.

```sh
/bin/zsh Install.command --check
/bin/zsh Install.command
```

The first command checks requirements. The second stages a fresh app, locally signs and verifies it, and opens it. No sudo, package manager, Python packages, npm install, cloud sign-in or SSH setup is required by the build. Use `--no-open` to install without launching. Keep the Apple tools installed at runtime.

If macOS blocks the download, stop and check the origin and checksum. You can also clone the repository and inspect the source before building. Keep Gatekeeper enabled.

## 3. Verify your first session

1. Create an empty folder using `mkdir -p "$HOME/Desk Demo"`. Open **OpenCode Desk Community**. Seeing **Ollama · Optional** is normal until you start the local service.
2. Go to **Projects → Browse This Mac → Home → Desk Demo → New chat**. Confirm the folder. If macOS prompts, grant only the access needed for that project.
3. Follow [Choose a model](MODELS.md) and ask “Reply with the word ready. Do not edit files.” A real reply may consume credits. The terminal should show a response.
4. Refresh with ⌘R. Check **Chats** for the saved conversation. Recent chats exclude temporary folders and archived sessions.
5. Add [automated agents](GUIDE.md) or [other devices](NETWORK.md) when ready. Find these guides later under **Help → Show setup guides**.

## Common fixes

| Symptom | Try this |
| --- | --- |
| Invalid developer path or Swift SDK error | Update Command Line Tools in System Settings → Software Update, or open Xcode and select its current tools. Check `xcrun --show-sdk-path`. |
| OpenCode missing even though Terminal finds it | Install the desktop app in /Applications or use a supported CLI path. Finder launches do not load shell version managers. |
| Empty history | Start and save a chat with OpenCode 2. Check All chats. Desk reads the default `~/.local/share/opencode/opencode.db` in read-only mode. Custom database paths are unsupported. Legacy chats can be previewed. Use New chat for those projects. |
| A folder is missing | Use an ordinary directory under Home or a mounted volume. Hidden folders, links, home itself and drive roots cannot be selected from the browser as project roots. Check Files and Folders permissions. |
| Scheduler offline | Quit other copies of Desk, relaunch, refresh and check free space. A single scheduler owns the queue. |
| No models or no automatic fit | Follow the [model checklist](MODELS.md). For account models, choose Subscription or API under Model source and refresh on the workspace computer. |
| SSH or worker unavailable | Follow [network diagnostics](NETWORK.md#diagnostics). |
| Need more help | Run the diagnostics below. Open a [public issue](https://github.com/randover888/opencode-desk/issues) with the version, expected action and redacted error. Omit personal data and credentials. |

```sh
/bin/zsh Install.command --check
"$HOME/Applications/OpenCode Desk Community.app/Contents/MacOS/Desk" --self-test
```

The second command runs a hidden WebKit check. Look for `"mac":true` and a positive `ui` count. It may read session metadata and check already paired devices. It does not dispatch agents or submit prompts.

## Update, roll back or remove

Quit Desk first. Back up `~/Library/Application Support/OpenCode Desk Community` privately. Install a new release using the same command. The installer keeps the previous app under a timestamped name in `~/Applications`. To roll back, quit, move the new app aside and restore the previous app and matching data backup. Remove old backups when ready.

To uninstall, quit and move the app to Trash. For a complete removal, follow [disconnect a worker](NETWORK.md#disconnect-a-worker) and move the support directory to Trash only if you no longer need the queue, decisions and pairing records. Desk does not uninstall OpenCode, delete sessions, revoke provider accounts or remove downloaded models.
