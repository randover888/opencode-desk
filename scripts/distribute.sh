#!/bin/zsh
# Run on Apple silicon. Keep credentials in Keychain, never in the repository.
set -euo pipefail
cd "${0:A:h:h}"
[[ $(uname -m) == arm64 ]]
cache="$PWD/build/release"
mkdir -p "$cache"
fetch() {
    local url=$1 file=$2 hash=$3
    [[ -f "$file" ]] || curl --proto '=https' --proto-redir '=https' -fLsS "$url" -o "$file"
    echo "$hash  $file" | shasum -a 256 -c -
}
cd "$cache"
fetch https://github.com/sparkle-project/Sparkle/releases/download/2.11.1/Sparkle-2.11.1.tar.xz spark.tar.xz d1ab0b72bb04127d1bc3c530a65521a69399149c772d18937e4b5a18a73ade98
fetch https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%2B20261215-aarch64-apple-darwin-pgo%2Blto-full.tar.zst pyfull.tar.zst 048c169011966390a1532ff083434b22a8e2fbbf8d70d8a315f4ed1b65152ba2
work=$(mktemp -d "$cache/stage.XXXXXX")
trap 'rm -rf "$work"' EXIT
tar xf spark.tar.xz -C "$work" Sparkle.framework LICENSE bin
tar xf pyfull.tar.zst -C "$work" python/install python/licenses
cd ../..
mkdir -p "$work/disk" dist
app="$work/disk/OpenCode Desk Community.app"
export MACOSX_DEPLOYMENT_TARGET=14.0
DESK_FRAMEWORKS="$work" ./build.sh "$app"
res="$app/Contents/Resources"
runtime="$res/Runtime"
mkdir -p "$runtime"/{bin,lib} "$app/Contents/Frameworks"
ditto "$work/Sparkle.framework" "$app/Contents/Frameworks/Sparkle.framework"
cp "$work/LICENSE" "$res/Sparkle.LICENSE"
ditto "$work/python/licenses" "$runtime/licenses"
cp "$work/python/install/bin/python3.12" "$runtime/bin/python3"
lib="$runtime/lib/python3.12"
ditto "$work/python/install/lib/python3.12" "$lib"
rm -rf "$lib"/{site-packages,test,config-3.12-darwin,ensurepip,idlelib,tkinter}
rm -f "$lib"/lib-dynload/_tkinter*.so(N)
args=(--force --sign -)
if [[ -n "${DEVELOPER_ID:-}" ]]; then
    : "${NOTARY_PROFILE:?Set the notarytool Keychain profile}"
    args=(--force --sign "$DEVELOPER_ID" --options runtime --timestamp)
    framework="$app/Contents/Frameworks/Sparkle.framework"
    root="$framework/Versions/B"
    for nested in "$root"/XPCServices/*.xpc "$root/Autoupdate" "$root/Updater.app" "$framework"; do
        codesign "${args[@]}" "$nested"
    done
fi
for binary in "$runtime/bin/python3" "$lib"/lib-dynload/*.so; do
    codesign "${args[@]}" "$binary" 2>>"$work/sign.log" || { tail "$work/sign.log"; exit 1; }
done
codesign "${args[@]}" "$app"
codesign --verify --deep --strict "$app"
mkdir "$work/home"
HOME="$work/home" "$runtime/bin/python3" -EsB -c 'import sqlite3,pty,fcntl,ssl,sys; assert sys.prefix.endswith("/Runtime")'
if [[ -n "${DEVELOPER_ID:-}" ]]; then
    ditto -c -k --keepParent "$app" "$work/submit.zip"
    xcrun notarytool submit "$work/submit.zip" --keychain-profile "$NOTARY_PROFILE" --wait
    xcrun stapler staple "$app"
    xcrun stapler validate "$app"
fi
cp "docs/Headless Mac setup.txt" "$work/disk/"
cp docs/START.txt "$work/disk/Start Here.txt"
if [[ -z "${DEVELOPER_ID:-}" ]]; then
    echo "Community build. This copy has no Apple Developer ID or Apple notarization." >> "$work/disk/Start Here.txt"
fi
ln -s /Applications "$work/disk/Applications"
dmg=dist/OpenCode-Desk-Mac.dmg
hdiutil create -quiet -ov -volname 'OpenCode Desk' -srcfolder "$work/disk" -format UDZO -fs HFS+ "$dmg"
if [[ -n "${DEVELOPER_ID:-}" ]]; then
    codesign --sign "$DEVELOPER_ID" --timestamp "$dmg"
    xcrun notarytool submit "$dmg" --keychain-profile "$NOTARY_PROFILE" --wait
    xcrun stapler staple "$dmg"
    xcrun stapler validate "$dmg"
fi
[[ "${1:-}" != --build-only ]] || exit 0
account=io.github.randover888.opencodedesk
[[ "$("$work/bin/generate_keys" --account "$account" -p)" == "$(plutil -extract SUPublicEDKey raw Info.plist)" ]]
signer="$work/bin/sign_update"
sig=$("$signer" --account "$account" -p "$dmg")
"$signer" --account "$account" --verify "$dmg" "$sig"
version=$(plutil -extract CFBundleShortVersionString raw Info.plist)
build=$(plutil -extract CFBundleVersion raw Info.plist)
cat > dist/appcast.xml <<XML
<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:sparkle="http://www.andymatuschak.org/xml-namespaces/sparkle">
<channel>
<title>OpenCode Desk</title>
<sparkle:bundleIdentifier>$account</sparkle:bundleIdentifier>
<item>
<title>OpenCode Desk $version</title>
<link>https://github.com/randover888/opencode-desk/releases/tag/v$version</link>
<sparkle:version>$build</sparkle:version>
<sparkle:shortVersionString>$version</sparkle:shortVersionString>
<sparkle:minimumSystemVersion>14.0</sparkle:minimumSystemVersion>
<enclosure url="https://github.com/randover888/opencode-desk/releases/download/v$version/OpenCode-Desk-Mac.dmg" length="$(stat -f%z "$dmg")" type="application/octet-stream" sparkle:edSignature="$sig" />
</item>
</channel>
</rss>
XML
"$signer" --account "$account" dist/appcast.xml
"$signer" --account "$account" --verify dist/appcast.xml
