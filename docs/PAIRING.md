# Add a computer without Terminal

The first Mac runs Desk and coordinates work. You can pair multiple Macs and one Windows PC. Each computer keeps its own projects and sign-ins. Desk can send work or model requests between them. Pairing grants command-line access under the worker account. Use dedicated standard accounts and computers you control.

## Make a private network

1. Install [Tailscale](https://tailscale.com/download) on both computers. Choose the standalone Mac app in Applications. Sign in on both with **the same Tailscale account**. Check the [Machines page](https://login.tailscale.com/admin/machines) and approve either machine if needed. See [Tailscale quickstart](https://tailscale.com/docs/how-to/quickstart).
2. On the first Mac, open **Desk → Setup → Devices → Find devices**. Note the first Mac’s address starting with 100. It is the controller address. Select the worker by name and address. Only online, same-owner Mac and Windows devices are listed. A shared or tagged server can be excluded.
3. Desk uses the operating system’s OpenSSH server. Leave Tailscale SSH off. The network policy must allow the controller to reach the worker on TCP 22. See [restricted network example](NETWORK.md#1-join-the-same-network) if your administrator limits connections. Tailscale policy applies only to traffic on that network. Restrict incoming SSH at the worker too. Never forward router ports, publish Ollama or enable Funnel.
4. Select **Create Desk key** if no key exists. Read and approve the Mac prompt. The wizard creates a dedicated SSH key without a passphrase for unattended access. Turn on FileVault and protect your login. An existing Desk key is preserved. If you require a passphrase, use the [advanced Keychain method](NETWORK.md#2-prepare-the-controller-key) instead. Click **Copy public line**. Send only this line to the other computer through a trusted private channel. Never copy the private key.

## Add another Mac

[Using MacBooks with broken displays? Start here.](HEADLESS.md)

1. Install the [Desk disk image and OpenCode](INSTALL.md) on each worker Mac under the standard worker account. Keep Desk in Applications or the account’s Applications folder so the worker can use its bundled Python. If using the worker for local inference, also set up Ollama there. Connect any paid account directly on the worker.
2. On the worker Mac choose **Setup → Devices → Use this Mac as a worker → Open Sharing**. Under **System Settings → General → Sharing → Remote Login**, choose **Only these users** and add just this account. Leave full disk access off. Enable Remote Login on a trusted network. A Mac may listen on other interfaces too. Restrict access with your firewall or administrator. See [Apple’s guide](https://support.apple.com/guide/mac-help/allow-a-remote-computer-to-access-your-mac-mchlp1066/mac).
3. Back in Desk, click **Find devices**. Paste the Mac public line from the first Mac. It starts with a restriction to the controller’s exact address. Verify this line with the first Mac and select **Review access**. Only click **Allow access** if it matches. The app appends this key to the worker account’s authorized keys. It leaves other entries intact.
4. Read the short username, address and SHA256 fingerprint from the worker screen. Choose **Copy pairing details** and transfer the text privately. Return to the controller to finish below.

## Add a Windows PC

These one-time steps use Windows Settings, File Explorer, Services and Notepad. You’ll need administrator help for the server and firewall. Sign in as a **standard local user** with a short username without spaces. Keep Windows OpenSSH’s default command shell.

1. Install [Python 3](https://www.python.org/downloads/windows/) for this user. Choose a full installer with **Add Python to PATH**. Desk requires 3.9 or newer. A Microsoft Store shortcut alone is insufficient.
2. Download the matching **opencode-windows-x64.zip** or **opencode-windows-arm64.zip** from an [official OpenCode 2 release](https://github.com/anomalyco/opencode/releases). Right-click → **Extract All** to a permanent folder in your profile. Find the folder holding **opencode.exe**. Copy that folder’s address from File Explorer. In Start search for **Edit environment variables for your account**. Under your user variables, choose **Path → Edit → New**, paste the folder and confirm. Install [OpenCode Desktop](https://opencode.ai/download) as this same user to connect a provider, or install [Ollama](https://ollama.com/download/windows) and select a local tool-capable model. Sign out and back in after updating Path.
3. Ask the administrator to open **Settings → Optional features → View features** and install **OpenSSH Server** if missing. Before starting it, open **Windows Defender Firewall with Advanced Security → Inbound Rules**. Find **OpenSSH SSH Server (sshd)**. In **Properties → Scope → Remote IP address**, select **These IP addresses** and add only the controller’s Tailscale address. Check for other broad rules granting port 22 access. If the rule is missing, use **New Rule → Custom**, choose the OpenSSH server program, TCP local port 22 and that same remote address, then allow the connection. Consult the administrator before changing existing access.
4. Open **Services → OpenSSH SSH Server → Properties**. Set startup to **Automatic**, then **Start**. If already running, restart only when safe. See [Microsoft’s installation guide](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_install_firstuse).
5. Back as the standard user, enter **%USERPROFILE%** in File Explorer. Turn on **View → Show → File name extensions** and **Hidden items**. Create a folder named **.ssh** if needed. Inside, open **authorized_keys** in Notepad, or create it with **Save As → All files** and UTF-8 without BOM. Ensure there is no .txt extension. Append the controller’s Windows public line beginning with **ssh-ed25519** on a new line. Leave existing lines intact. Windows uses a different file for administrator accounts. See [Microsoft’s key guide](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_keymanagement).
6. Open **%ProgramData%\ssh\ssh_host_ed25519_key.pub** with Notepad. Verify the **.pub** extension. Copy that public line directly to your first Mac through a trusted channel. Do not copy the similarly named private file. This public line identifies the PC and is different from the controller key.

## Verify and use

1. On the first Mac, choose **Setup → Devices → Find devices**. Select the worker, paste **pairing details** for a Mac, or enter the short username and fingerprint or public host line for Windows. Never use a fingerprint supplied by an unverified network prompt.
2. Click **Verify and pair**. Desk checks owner, device ID, operating system, host key, login, Python and OpenCode before saving. An identity mismatch stops the connection. Never ignore a mismatch.
3. Open **Workers** and check that the device is online. In **Projects** browse that device and open a disposable folder. For automated work, choose **Goals → New goal → Change** and select the worker folder. Check the model and location before starting. To use a worker’s local model with files on your first Mac, choose that model in **Models → Goal** and select a project on **This Mac**.
4. Keep the controller and any required workers awake. File locations and credentials stay separate. Prompts, file contents, outputs and test data can cross devices or reach approved providers. [Review model access](MODELS.md#automated-agents).

If discovery fails, check ownership and power in Tailscale. If SSH fails, recheck the account, access line, service and firewall. If Python or OpenCode is missing, check application locations and restart the worker after saving work. Never weaken host verification to fix a connection.

## Disconnect

Pause the queue, cancel outstanding work on that device and quit Desk. On the worker remove just the Desk entry from **.ssh/authorized_keys** using a plain-text editor. On Mac use Finder → Go → Go to Folder → **~/.ssh**. Turn off Remote Login or OpenSSH Server and remove firewall access if dedicated to Desk. On the controller follow [remove saved pairing files](NETWORK.md#disconnect-a-worker). Removing a device from Tailscale alone leaves its authorized key in place.
