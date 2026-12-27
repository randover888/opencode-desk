# Development

Use the [Mac prerequisites](SOURCE.md). The Swift shell hosts a nonpersistent WebKit view. The Python bridge handles metadata and pseudoterminals. The scheduler stores tasks in SQLite. The model adapter and SSH helpers run on the relevant device. Static assets and third-party notices ship in vendor.

```sh
/usr/bin/python3 -B -m unittest discover -s tests -v
for f in src/*.js; do node --check "$f"; done
./build.sh
/usr/bin/python3 tests/ui_fleet.py
"OpenCode Desk.app/Contents/MacOS/Desk" --self-test
```

Node is only needed for JavaScript syntax checks and updating frontend dependencies. The full native runtime suite needs OpenCode Desktop 2. Tests use temporary projects, mock peers and simulated model responses. Tests that need an unavailable client skip. The provider suite runs a complete planner, builder and reviewer sequence with the actual OpenCode executable and a loopback fixture when Desktop is present. No real account is billed. The GitHub workflow checks source and builds the Mac bundle. It does not install provider credentials or connect physical workers.

For release verification, install the ZIP in a clean user account, run the hidden UI test and confirm a new project opens. Verify a local model, each intended worker type, account login and billing limits in a controlled environment before relying on them.

## Dependencies

OpenCode, Ollama, Tailscale and model weights are separate installs. The MIT license covers original Desk code. Bundled xterm.js, its fit addon, Marked, DOMPurify and Lucide assets retain their individual license notices in `vendor/*.LICENSE`. Version pins and integrity values are in `vendor/package-lock.json`. To refresh the vendored frontend from the repository root, review the lockfile and run the following with a compatible Node release.

```sh
npm ci --prefix vendor --ignore-scripts
/usr/bin/python3 -B vendor/build.py vendor/node_modules
git diff --stat
```

Review any dependency, generated icon and license changes before committing. Keep runtime data, caches, built apps and signing material out of source control.

## Release a Mac disk image

On an Apple silicon build host, use `scripts/distribute.sh --build-only` for a local build. It checks SHA-256 pins for [Sparkle](https://sparkle-project.org/documentation/) and [Python Build Standalone](https://github.com/astral-sh/python-build-standalone), bundles the runtime, libraries and license files, then verifies signatures. A Mac with Xcode and tar supporting zstd is required for packaging. The disk image is arm64 and targets macOS 14+.

For public distribution, set `DEVELOPER_ID` to the full Developer ID Application identity and `NOTARY_PROFILE` to the notarytool Keychain profile. Run `scripts/distribute.sh`. The script signs nested code, submits the app and disk image to Apple and staples the tickets when those credentials are configured. Without an identity, the result is an ad hoc signed community build. Label it clearly as lacking Developer ID signing and notarization on every distribution page. Verify Gatekeeper acceptance and first launch on a clean Mac before promoting a notarized build.

Sparkle uses the Keychain account matching the bundle identifier. Maintain a secure offline backup of the release key. Forks must generate their own keys, change the identifier, feed URL and release links, and update the public key. Bump the numeric build number and release version in Info.plist. Publish the matching DMG and **unchanged** appcast.xml together as GitHub release assets after verifying the archive and feed signatures. The app checks the latest release for that feed. See [Sparkle settings](https://sparkle-project.org/documentation/customization/).
