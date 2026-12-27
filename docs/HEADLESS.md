# OpenCode Desk 1.8.0 • One Mac controls several MacBooks

Desk runs OpenCode projects, chats and agents on your other Macs. It does
not stream their screens, sync folders or combine their memory. Start
with one worker. Repeat the same steps for each additional Mac.

## Before you unplug the monitor

Use Apple silicon Macs with macOS 14 or newer. Use a working external
display or existing remote access for initial setup. Give each Mac a
distinct name in System Settings → General → About. Plug in power, keep
the lid open and leave the vents clear. In Battery → Options, prevent
automatic sleep on power when the display is off. The display can sleep.
Keep FileVault on. After a restart you may need a display to unlock it.

## On every Mac

1. Install OpenCode Desk Community from the disk image. This community
   build lacks Apple notarization. Keep Gatekeeper on. If blocked, see
   https://support.apple.com/102445 and the release notes. Stop if macOS
   warns about malware or damage.
2. Install OpenCode Desktop 2 in Applications and open it once.
3. Install standalone Tailscale in Applications and sign into the same
   trusted account on every Mac. Keep Tailscale SSH off. Desk uses
   macOS Remote Login over Tailscale. Do not forward router ports.

## On the main Mac

4. Set up your preferred model. Choose Workers → Add Mac → Find devices.
   Pick the worker by name and address. Create the Desk key once, then
   Copy public line. Share only that restricted public line privately
   with the worker. Reuse it on your other Macs.

## On each worker

5. Use a dedicated standard account. In Desk choose Use as worker on
   the first screen, or Setup → Devices → Use this Mac as a worker.
   No local model is required for a worker that only runs projects.
6. Open Sharing → Remote Login. Allow only that account. Leave full disk
   access off. Restrict incoming SSH to your controller on your trusted
   network. Click Find devices again in Desk.
7. Paste the main Mac's public line. Choose Review access. Check the
   address and key against the main Mac before allowing access. This
   lets it run commands as this user. Choose Copy pairing details and
   transfer those details privately back to the main Mac.
8. To serve local models, run Ollama on this worker and download a
   model with tool support. Keep Ollama private. Leave required apps
   running and enable them at login if needed. Desk itself can quit
   on workers. Leave it installed for the bundled Python runtime.

## Back on the main Mac

9. Select the matching Mac. Paste pairing details and check the username
   and fingerprint against the worker. Choose Verify and pair. Stop if
   the identity differs. Select another Mac to repeat or close setup.
10. Open Workers → Check workers. Check power, idle sleep and online
    status. Choose Files on that worker and open a disposable folder.
    Create a harmless text file and read it back. Disconnect the display,
    wait beyond the normal display timeout, then repeat from the main Mac.
    Use Goal to run a task in that folder. Review the selected machine,
    model and any provider charges before starting.

## Daily operation

Keep Desk open on the main Mac. Up to three queued agents run at a time.
Auto can use another eligible model host when one is busy. Explicit model
choices and file locations stay pinned. Prompts and file content may
travel to paired machines or approved providers.

Offline? Check power, lid, login, Tailscale and Remote Login. Use Check
workers after reconnecting. Review partial edits before retrying a job.
An interrupted terminal does not resume automatically.

For Windows, detailed network setup or revoking access, see PAIRING.md
and NETWORK.md under Help → Show setup guides.
