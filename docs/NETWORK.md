# Advanced Tailscale configuration and diagnostics

For setup without Terminal, start with the [graphical pairing walkthrough](PAIRING.md).

Run the Desk app on one **controller Mac**. Add **multiple remote Macs and one Windows PC**. Each worker can hold a project, run OpenCode, serve an Ollama model or do all three. Each computer keeps its own files and credentials. A single Mac works without this guide.

```text
Controller Mac  ── Tailscale + OpenSSH on TCP 22 ── Remote Macs
      │                                              └─ optional Ollama on loopback
      ├─────────── Tailscale + OpenSSH on TCP 22 ── Windows PC
      │                                              └─ optional Ollama on loopback
      └─ Desk queue, project editor, optional local Ollama
```

Use devices and accounts you control. SSH grants command execution with the worker account’s access. Use dedicated standard accounts and trusted project folders. The SSH service is the operating system’s OpenSSH server. Leave Tailscale SSH off on the worker. Never forward ports on your router, publish a model server or enable Funnel for this setup.

## 1. Join the same network

1. Install [Tailscale](https://tailscale.com/download) on each computer. Install the Mac app at `/Applications/Tailscale.app` on the controller. Connect each device under the **same Tailscale account**. Desk checks the owner ID, so shared devices, differently owned devices and tagged servers may be rejected.
2. Open the [Machines page](https://login.tailscale.com/admin/machines). Approve devices if required. Check each machine’s name, operating system and Tailscale IPv4 address. These addresses start with 100 and belong to `100.64.0.0/10`.
3. Allow the controller to reach each worker on **TCP 22** in your tailnet policy. If your policy already allows that route, no change is needed. For a restricted network, merge a grant like this into the existing grants list with your own addresses. The example permits one controller to contact two workers.

```json
{
  "grants": [
    {"src":["100.64.0.10"],"dst":["100.64.0.11","100.64.0.12"],"ip":["tcp:22"]}
  ]
}
```

Grants are additive. This example cannot narrow an existing broad rule. Preserve existing policy and review effective access and tests with your administrator. See the [policy reference](https://tailscale.com/docs/reference/syntax/policy-file). Tailscale policy only governs traffic over Tailscale. Also restrict the worker’s SSH service and firewall.

4. In Terminal on the controller, check connectivity. Replace the example IP in the final command with a worker address. Repeat for each worker.

```sh
ts=/Applications/Tailscale.app/Contents/MacOS/Tailscale
"$ts" status
"$ts" ip -4
"$ts" ping 100.64.0.11
```

A direct or relayed reply shows the device is reachable. SSH still needs its own authorization. See [Tailscale CLI](https://tailscale.com/docs/reference/tailscale-cli).

## 2. Prepare the controller key

Open Terminal in the downloaded setup folder and run the optional helper.

```sh
/bin/zsh Network.command
```

It offers to create a dedicated ED25519 key at `~/.ssh/id_ed25519_opencode_desk`. Choose a passphrase. The helper adds the key to the macOS agent and Keychain, then prints public authorization lines. It does not modify any worker or enable remote access.

Copy only the public line for the appropriate OS to the worker over a trusted channel. **Never transfer the private key.** Keep the worker’s SSH host fingerprint separate from this login key.

To do the same manually, first check for an existing pair. Skip key generation if it already exists. Never overwrite an existing key.

```sh
mkdir -p "$HOME/.ssh"
ssh-keygen -t ed25519 -C opencode-desk -f "$HOME/.ssh/id_ed25519_opencode_desk"
ssh-add --apple-use-keychain "$HOME/.ssh/id_ed25519_opencode_desk"
cat "$HOME/.ssh/id_ed25519_opencode_desk.pub"
```

## 3A. Set up a remote Mac

1. Sign in as the worker’s standard user. Install [OpenCode Desktop 2](https://opencode.ai/download) in Applications, open it and install Apple’s Command Line Tools with `xcode-select --install` if needed. Verify the commands below and note the short username and IP.

```sh
id -un
/Applications/Tailscale.app/Contents/MacOS/Tailscale ip -4
python3 --version
/Applications/OpenCode.app/Contents/Resources/opencode-cli --version
mkdir -p "$HOME/Desk Demo"
```

2. In **System Settings → General → Sharing → Remote Login**, choose **Only these users**, add the worker user and enable Remote Login. Leave full disk access disabled. Remote Login can also listen on other interfaces. Use your host or network firewall to restrict SSH to the controller and avoid enabling it on untrusted networks. See [Apple’s Remote Login guide](https://support.apple.com/guide/mac-help/allow-a-remote-computer-to-access-your-mac-mchlp1066/mac).
3. On the worker, prepare the public authorization file without replacing its contents.

```sh
mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"
touch "$HOME/.ssh/authorized_keys"
chmod 600 "$HOME/.ssh/authorized_keys"
nano "$HOME/.ssh/authorized_keys"
```

Append the entire Mac authorization line printed by Network.command on a new line. For manual setup the format is `from="100.64.0.10",restrict,pty ssh-ed25519 PUBLIC_KEY_DATA opencode-desk`. Substitute the **controller’s** IP and actual public key. Save with Control-O, Return, Control-X. The address restriction applies to this specific key.

4. Read the worker’s public host fingerprint directly on its screen. If macOS requires it, have the worker administrator read this public file.

```sh
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub -E sha256
```

Record only the `SHA256:…` field. Continue to step 4.

## 3B. Set up a Windows PC

Use a standard local account with a short username containing no spaces. Keep the default Windows OpenSSH command shell (cmd.exe). Desk expects `python` and `opencode` to be executable in a noninteractive SSH session. A Microsoft Store placeholder or a PowerShell-only alias will not work.

1. Install [Python 3.9 or later](https://www.python.org/downloads/windows/) with Python on PATH and [OpenCode CLI 2](https://opencode.ai/) for the worker account. Prefer a native executable on PATH. Open a new PowerShell window as that user and verify the following.

```powershell
$env:USERNAME
tailscale ip -4
python --version
opencode --version
New-Item -ItemType Directory -Force -Path "$HOME\Desk Demo"
```

2. On a new worker, use **PowerShell as Administrator** to install OpenSSH Server. If SSH is already managed, ask the administrator to check its rules instead of changing them. Use the controller’s real IP. Configure the firewall before starting the service. The standard rule can initially permit broad inbound SSH.

```powershell
$ControllerIP = '100.64.0.10'
$Capability = Get-WindowsCapability -Online -Name 'OpenSSH.Server*'
if ($Capability.State -ne 'Installed') {
    Add-WindowsCapability -Online -Name $Capability.Name
}
$Rule = Get-NetFirewallRule -Name 'OpenSSH-Server-In-TCP' -ErrorAction SilentlyContinue
if ($Rule) {
    Set-NetFirewallRule -Name $Rule.Name -Enabled True -RemoteAddress $ControllerIP
} else {
    New-NetFirewallRule -Name 'OpenCode-Desk-SSH' -DisplayName 'Desk SSH from controller' -Direction Inbound -Protocol TCP -LocalPort 22 -RemoteAddress $ControllerIP -Action Allow
}
Set-Service -Name sshd -StartupType Automatic
Start-Service sshd
Get-Service sshd
ssh-keygen -lf "$env:ProgramData\ssh\ssh_host_ed25519_key.pub" -E sha256
```

Check other inbound rules for broader access. Record the `SHA256:…` host fingerprint from the PC’s screen. Microsoft documents [OpenSSH installation](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_install_firstuse) and [Windows key permissions](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_keymanagement).

3. Back in a **normal PowerShell window as the worker user**, append the Windows public line printed by Network.command. Paste it at the prompt as one line.

```powershell
New-Item -ItemType Directory -Force -Path "$HOME\.ssh"
$PublicKey = Read-Host 'Paste the ssh-ed25519 public key'
if ($PublicKey -notmatch '^ssh-ed25519 [A-Za-z0-9+/=]+( .*)?$') { throw 'Check the public key' }
Add-Content -Path "$HOME\.ssh\authorized_keys" -Value ("`r`n" + $PublicKey) -Encoding ascii
```

Windows administrators use a different default key file. Use the standard account for this walkthrough. If PATH changed after sshd started, have the administrator restart the service when no one depends on active sessions.

## 4. Verify and pair in Desk

1. If using this machine for inference, install [Ollama and a model](MODELS.md#ollama) on it. Keep Ollama on loopback and the worker signed in and awake. A worker can also just host files.
2. On the controller, open **Workers → Pair device** next to the matching operating system.
3. Select the worker by its Tailscale IPv4, then enter the short username separately. Paste the separate **host fingerprint from that worker’s screen**. Never use a value from an unverified network prompt.
4. Click **Verify and pair**. Desk checks network ownership, OS, device identity, host key, SSH authentication, Python and OpenCode before saving a pairing. It uses strict host key checking, disables forwarding and ignores SSH aliases.
5. Refresh Workers. Open **Projects**, select that machine and browse to **Desk Demo**. Try **Edit** with a harmless file and verify it appears on the worker. For a live chat choose **New chat**, check the device label, then use `/connect` and `/models` on the worker.
6. For cross-machine inference, open **Models**, click **Goal** next to the worker’s downloaded model, and use **Change** to choose the controller’s demo folder. Verify the selected host and model in Goals. The model host receives prompts and relevant context. Files remain on the execution host. No folders are replicated.

## Use a subscription on a worker

Sign in with `/connect` as the worker account on the machine holding the project. Open **New goal → Change**, select that device and folder, then choose **Subscription or API · OpenCode**. Check that Desk displays the correct computer and refresh its available models. The worker uses its own account. The controller’s subscription credentials do not travel with the job. For a mixed workflow, Ollama can run on any paired computer. [Review the scope and data-sharing options](MODELS.md#automated-agents).

## Diagnostics

- **Worker unavailable** — confirm both devices are awake, approved and signed in as the same owner. Check the correct OS slot and IPv4. On the controller, `nc -vz -w 5 100.64.0.11 22` tests the selected worker’s SSH port. Use your own worker IP.
- **SSH cannot sign in** — run `ssh-add -l` on the controller. Re-add the dedicated key with the command in step 2 after a restart. Verify the username, authorized key line, file permissions, account type and firewall source IP.
- **Wrong fingerprint** — stop. Confirm the device and read the host fingerprint locally again. Reinstallation or key rotation can change identity. Do not bypass verification.
- **Version check failed** — check Python and OpenCode on PATH for the exact account over SSH. To diagnose, use `ssh -i "$HOME/.ssh/id_ed25519_opencode_desk" -o IdentitiesOnly=yes desk@100.64.0.11` with the real address. Verify any first-connect fingerprint independently before accepting. Run the platform’s version checks and exit. Desk maintains separate host pins.
- **Models missing** — run `ollama list` locally on the worker. Check Ollama is running and the model supports tools. Keep port 11434 closed to the network.
- **Connection interrupted** — reconnect both devices. Inspect saved files and chat history before retrying. Partial edits may remain.

## Disconnect a worker

Pause the queue, cancel outstanding tasks for the device and quit Desk. Remove only the Desk key line from that worker’s authorized_keys. Disable Remote Login or sshd and remove Desk-specific firewall access if installed solely for this purpose. Restore any pre-existing firewall policy you changed.

On the controller, in Finder use **Go → Go to Folder** and enter `~/Library/Application Support/OpenCode Desk Community`. Move the matching pair of files (`mac.json` and `mac.host`, `mac-<id>.json` and `mac-<id>.host` for each additional Mac, or `windows.json` and `windows.host`) out of that folder. Check the username, address and name inside the JSON file before moving it. Leave `first-mac.node` in place to reserve the original identity. For replacement hardware, archive the whole directory first and start with a fresh queue so old assignments cannot run on the new device. Keep backups private. Remove the dedicated key only when it is no longer used by any worker.
