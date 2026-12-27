#!/bin/zsh
set -eu
cd "${0:A:h}"
app="${1:-$PWD/OpenCode Desk.app}"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp Info.plist "$app/Contents/"
cp LICENSE "$app/Contents/Resources/Desk.LICENSE"
ditto docs "$app/Contents/Resources/Guides"
cp src/*.{py,html,js,css} vendor/*.{js,css,LICENSE} "$app/Contents/Resources/"
ditto src/skills "$app/Contents/Resources/skills"
if [[ -f Desk.icns ]];then cp Desk.icns "$app/Contents/Resources/";fi
flags=()
if [[ -n "${DESK_FRAMEWORKS:-}" ]]; then
    flags=(-D DISTRIBUTION -F "$DESK_FRAMEWORKS" -framework Sparkle -Xlinker -rpath -Xlinker @executable_path/../Frameworks)
fi
/usr/bin/swiftc -swift-version 5 "${flags[@]}" src/Desk.swift -o "$app/Contents/MacOS/Desk" -framework WebKit -framework AppKit
/usr/bin/codesign --force --sign - --identifier io.github.randover888.opencodedesk "$app"
/usr/bin/codesign --verify --deep "$app"
