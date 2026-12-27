#!/bin/zsh
# Only prepares this Mac's public key. No SSH server or firewall changes.
set -eu
(( EUID != 0 )) || { print 'Run as your regular account.'; exit 1; }
ts=/Applications/Tailscale.app/Contents/MacOS/Tailscale
[[ -x "$ts" ]] || { print 'Install https://tailscale.com/download/mac and sign in first.'; exit 1; }
export TERM=xterm-256color
ip="$("$ts" ip -4)" || { print 'Connect Tailscale and try again.'; exit 1; }
key="$HOME/.ssh/id_ed25519_opencode_desk"
if [[ ! -e "$key" && ! -e "$key.pub" ]]; then
  print 'Create a dedicated SSH key for this Mac. Use a passphrase and keep the private key here.'
  read -q '?Create the key now? [y/N] ' || exit 1
  print
  umask 077
  mkdir -p "$HOME/.ssh"
  /usr/bin/ssh-keygen -t ed25519 -C opencode-desk -f "$key"
fi
[[ -f "$key" && -f "$key.pub" ]] || { print 'Incomplete key pair. Check ~/.ssh before retrying.'; exit 1; }
/usr/bin/ssh-add --apple-use-keychain "$key"
print "Controller Tailscale IPv4: $ip"
print 'Copy only this public authorization line to your Mac worker:'
print -n "from=\"$ip\",restrict,pty "
cat "$key.pub"
print 'For a Windows worker use this public key and restrict the Windows firewall as described in docs/NETWORK.md:'
cat "$key.pub"
print 'Next: follow docs/NETWORK.md on the worker, then open Workers → Pair device.'
