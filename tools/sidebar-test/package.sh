#!/usr/bin/env bash
# All packaging edits are temporary and confined to this Actions checkout.
set -euo pipefail
if [[ "$(uname -m)" == x86_64 ]]; then
    # Use the checksummed upstream macOS binary on Intel where Homebrew builds from source.
    mkdir -p "$RUNNER_TEMP/packaging"
    curl -fLsS --retry 3 -o "$RUNNER_TEMP/packaging/ldid" "https://github.com/ProcursusTeam/ldid/releases/download/v2.1.5-procursus8/ldid_macosx_x86_64"
    (cd "$RUNNER_TEMP/packaging" && echo 'd15baf446b7908b202210f3d852e8ba794c6fba4d7f83fe55f9db89b2a2ff9f6  ldid' | shasum -a 256 -c -)
    chmod +x "$RUNNER_TEMP/packaging/ldid"
    export PATH="$RUNNER_TEMP/packaging:$PATH"
else
    brew install ldid
fi
python3 - <<'PY'
from pathlib import Path
import plistlib

def replace(path, old, new):
    file = Path(path)
    data = file.read_text()
    assert old in data, path
    file.write_text(data.replace(old, new))

for path in [
    "browser/Reynard.xcodeproj/project.pbxproj",
    "tools/release/create-ipa.sh",
    "browser/Reynard/Entitlements/Reynard.private.entitlements",
    "browser/Helper/Entitlements/Reynard-Helper.private.entitlements",
]:
    replace(path, "com.minh-ton.Reynard", "io.github.aeae1.ReynardSidebarTest")

replace("browser/Configuration/Reynard.xcconfig", "APP_DISPLAY_NAME = Reynard", "APP_DISPLAY_NAME = Sidebar Test")
replace("browser/Reynard/Client/Startup/BrowserUpdates.swift", "        fetchUpdates()", "        // No upstream updates in this test copy.")
info = Path("browser/Reynard/Resources/Info.plist")
plist = plistlib.loads(info.read_bytes())
del plist["CFBundleURLTypes"]
info.write_bytes(plistlib.dumps(plist))
# Omit the duplicate Open In share extension and default browser entitlement.
ent = Path("browser/Reynard/Entitlements/Reynard.private.entitlements")
rights = plistlib.loads(ent.read_bytes())
del rights["com.apple.developer.web-browser"]
ent.write_bytes(plistlib.dumps(rights))
replace("tools/release/create-ipa.sh", 'cd "$WORK_DIR"', 'cd "$WORK_DIR"\nrm -rf "Payload/Reynard.app/PlugIns/OpenIn.appex"')
PY
./tools/release/build-app.sh --no-signing
./tools/release/create-ipa.sh --trollstore > "$RUNNER_TEMP/package.log"
cd dist
mv Reynard-TrollStore.tipa Reynard-Sidebar-Test.tipa
python3 - <<'PY'
import zipfile, plistlib, subprocess
app = "Payload/Reynard.app/"
helper = app + "PlugIns/Reynard Helper.appex/"
bundle = "io.github.aeae1.ReynardSidebarTest"
with zipfile.ZipFile("Reynard-Sidebar-Test.tipa") as z:
    assert z.testzip() is None
    info = plistlib.loads(z.read(app + "Info.plist"))
    assert info["CFBundleDisplayName"] == "Sidebar Test"
    assert not info.get("CFBundleURLTypes")
    assert not any("OpenIn.appex/" in name for name in z.namelist())
    assert z.getinfo(app + "Frameworks/XUL").file_size > 10000000
    assert z.getinfo(app + "ts_ptrace_jit").file_size > 0
    for path, identity in [(app, bundle), (helper, bundle + ".Helper")]:
        data = plistlib.loads(z.read(path + "Info.plist"))
        assert data["CFBundleIdentifier"] == identity
        assert tuple(map(int, data["MinimumOSVersion"].split(".")[:2])) <= (15, 2)
        binary = path + data["CFBundleExecutable"]
        entitlements = plistlib.loads(subprocess.check_output(["ldid", "-e", "Reynard/" + binary]))
        assert entitlements["application-identifier"] == identity
        assert not entitlements.get("com.apple.developer.web-browser")
        print(identity, data["MinimumOSVersion"], data["CFBundleExecutable"])
PY
shasum -a 256 Reynard-Sidebar-Test.tipa | tee Reynard-Sidebar-Test.sha256
