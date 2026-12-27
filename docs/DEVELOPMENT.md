# Development

Use the [Mac prerequisites](INSTALL.md). The Swift shell hosts a nonpersistent WebKit view. The Python bridge handles metadata and pseudoterminals. The scheduler stores tasks in SQLite. The model adapter and SSH helpers run on the relevant device. Static assets and third-party notices ship in vendor.

```sh
/usr/bin/python3 -B -m unittest discover -s tests -v
for f in src/*.js; do node --check "$f"; done
./build.sh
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
