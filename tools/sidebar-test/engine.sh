#!/usr/bin/env bash
# Reuse the matching Mozilla engine from the upstream TrollStore release.
set -euo pipefail
base="$PWD/engine/firefox"
dist="$base/obj-aarch64-apple-ios/dist"
inc="$dist/include"
bin="$dist/bin"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$bin" "$inc/GeckoView" "$inc/mozilla" "$base/toolkit/mozapps/extensions"
curl -fLsS --retry 3 -o "$tmp/engine.tipa" https://github.com/minh-ton/reynard-browser/releases/download/0.26.1/Reynard-TrollStore.tipa
(cd "$tmp" && echo 'e0cc40bb53c9a7a5ccafa077f2df5a0f7fc8a0717134eab2ad507bcd7845f5ac  engine.tipa' | shasum -a 256 -c -)
unzip -q "$tmp/engine.tipa" 'Payload/Reynard.app/Frameworks/*' -d "$tmp"
fw="$tmp/Payload/Reynard.app/Frameworks"
cp "$fw/XUL" "$bin/"
for lib in "$fw"/*.dylib; do
    case "$(basename "$lib")" in
        libswift*) continue ;;
    esac
    cp "$lib" "$bin/"
done
cp -R "$fw/GeckoView.framework/Frameworks/." "$bin/"
mv "$bin/default-theme" "$base/toolkit/mozapps/extensions/"
sed -i '' '/^resource default-theme file:default-theme\/$/d' "$bin/chrome.manifest"

# Only the app-facing bridge headers are needed. Use the project's submodule
# revision and apply exactly the header patches from that release.
rev=240969af5975604545e2a230c17bcb3868808f45
test "$(git rev-parse HEAD:engine/firefox)" = "$rev"
for path in toolkit/xre/IOSBootstrap.h widget/uikit/GeckoViewSwiftSupport.h xpcom/base/nsError.h xpcom/base/ErrorList.py mfbt/Likely.h; do
    mkdir -p "$tmp/$(dirname "$path")"
    curl -fLsS --retry 3 -o "$tmp/$path" "https://raw.githubusercontent.com/mozilla-firefox/firefox/$rev/$path"
done
for path in toolkit/xre/IOSBootstrap.h widget/uikit/GeckoViewSwiftSupport.h widget/uikit/GeckoViewRuntimeSupport.h; do
    patch -d "$tmp" -p1 < "patches/$path.patch"
    cp "$tmp/$path" "$inc/GeckoView/"
done
cp "$tmp/xpcom/base/nsError.h" "$inc/"
cp "$tmp/mfbt/Likely.h" "$inc/mozilla/"
echo '#define MOZILLA_VERSION "162.0.2"' > "$inc/mozilla-config.h"
PYTHONPATH="$tmp/xpcom/base" python3 -c 'import ErrorList,sys; ErrorList.error_list_h(sys.stdout)' > "$inc/ErrorList.h"
ls -la "$bin" | head -100 || true
