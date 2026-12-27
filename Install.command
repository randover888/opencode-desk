#!/bin/zsh
# Build against the Mac's own SDK. No global package or system changes.
set -eu
cd "${0:A:h}"
mode=${1:-install}
case "$mode" in
  install|--check|--no-open) ;;
  *) print 'Usage: zsh Install.command [--check | --no-open]'; exit 2 ;;
esac
[[ "$(uname -s)" = Darwin ]] || { print 'Desk requires macOS. See docs/NETWORK.md for Windows workers.'; exit 1; }
(( EUID != 0 )) || { print 'Run this as your regular user without sudo.'; exit 1; }
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$HOME/.opencode/bin:/usr/bin:/bin:/usr/sbin:/sbin"
print 'OpenCode Desk 1.8.0  •  Mac setup'
print "System   $(sw_vers -productVersion) ($(uname -m))"
if ! xcode-select -p >/dev/null 2>&1 || ! xcrun --find swiftc >/dev/null 2>&1; then
  print 'Apple Command Line Tools are required. Run xcode-select --install, finish the Apple installer, then run this command again.'
  if [[ "$mode" = install && -t 0 ]] && read -q '?Open the Apple tools installer now? [y/N] '; then
    print; xcode-select --install || true
  fi
  exit 1
fi
/usr/bin/python3 -B -c 'import sys, sqlite3; print("Python  ",sys.version.split()[0]); sys.exit(sys.version_info < (3,9))' || { print 'Update your Apple developer tools for Python 3.9 or later.'; exit 1; }
cli=/Applications/OpenCode.app/Contents/Resources/opencode-cli
[[ -x "$cli" ]] || cli="$(command -v opencode || true)"
version=''
if [[ -x "$cli" ]]; then version="$("$cli" --version 2>/dev/null || true)"; fi
if ! print -r -- "$version" | grep -Eiq '^(opencode +)?v?2\.'; then
  print 'Install OpenCode 2 in /Applications from https://opencode.ai/download and launch it once. Then rerun this installer.'
  if [[ "$mode" = install && -t 0 ]] && read -q '?Open the OpenCode download page? [y/N] '; then
    print; open https://opencode.ai/download
  fi
  exit 1
fi
print "Client   $version"
if curl --noproxy '*' -fs --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null; then
  print 'Ollama   Responding. Check Models in Desk for tool support.'
else
  print 'Ollama   Optional. Use local models or a connected OpenCode account.'
fi
if [[ -x /Applications/Tailscale.app/Contents/MacOS/Tailscale ]]; then
  print 'Network  Tailscale installed. See docs/NETWORK.md to pair devices.'
else
  print 'Network  Optional. Install Tailscale only for additional computers.'
fi
[[ "$mode" != --check ]] || { print 'Required tools found.'; exit 0; }
target="$HOME/Applications/OpenCode Desk Community.app"
mkdir -p "$HOME/Applications"
if [[ -e "$target" || -L "$target" ]]; then
  if [[ -L "$target" ]] || [[ "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$target/Contents/Info.plist" 2>/dev/null || true)" != io.github.randover888.opencodedesk ]]; then
    print "A different app already exists at $target. Move it before installing."; exit 1
  fi
  if pgrep -f -x "$target/Contents/MacOS/Desk" >/dev/null; then print 'Quit OpenCode Desk Community first.'; exit 1; fi
fi
stage="$(mktemp -d "$HOME/Applications/.desk-build.XXXXXXXX")"
trap 'rm -rf -- "$stage"' EXIT
print 'Building and verifying a local copy…'
/bin/zsh ./build.sh "$stage/Desk.app"
backup=""
if [[ -d "$target" ]]; then
  backup="$HOME/Applications/OpenCode Desk Backup $(date +%Y%m%d-%H%M%S).app"
  [[ ! -e "$backup" ]] || { print 'A backup with this timestamp exists. Retry in a moment.'; exit 1; }
  mv "$target" "$backup"
fi
if ! mv "$stage/Desk.app" "$target"; then
  if [[ -n "$backup" ]]; then mv "$backup" "$target"; fi
  exit 1
fi
print "Installed $target"
if [[ -n "$backup" ]]; then print "Previous version saved at $backup"; fi
print 'First chat: Projects → Browse This Mac → select a trusted folder → New chat. Type /connect, then /models.'
print 'Agents: in New goal or New task, pick Ollama or Subscription or API under Model source. See Help → Show setup guides.'
if [[ "$mode" = install ]]; then open "$target"; fi
