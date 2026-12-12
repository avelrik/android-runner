#!/usr/bin/env bash
# One session of the persistent cloud phone: restore -> boot -> serve -> sleep -> save -> hand over.
set -uo pipefail
T0=$(date +%s)
say(){ printf '[%s +%ss] %s\n' "$(date -u +%H:%M:%S)" "$(( $(date +%s) - T0 ))" "$*"; }

SDK="${ANDROID_SDK_ROOT:-/usr/local/lib/android/sdk}"
export ANDROID_SDK_ROOT="$SDK"
export PATH="$PATH:$SDK/emulator:$SDK/platform-tools:$SDK/cmdline-tools/latest/bin"
AVD=phone
AVDDIR=$(cat /tmp/avddir 2>/dev/null || echo "$HOME/.android/avd/$AVD.avd")
IMG="$AVDDIR/userdata-qemu.img"
export ANDROID_AVD_HOME="$(dirname "$AVDDIR")"
ASSET="${ASSET:-userdata-qemu.img.gz}"
REPO="${GITHUB_REPOSITORY:-avelrik/android-runner}"
CODE="${CODE:-}"
MINUTES="${MINUTES:-320}"
APK_URL="${APK_URL:-https://avelrik.github.io/download/AvelrikStudio.apk}"
PKG="${PKG:-com.avelrik.studio}"
RUN="${GITHUB_RUN_ID:-local}"
export GH_TOKEN="${GH_TOKEN:-}"

# ---------- state store: one release, one asset ----------
rel_init(){
  gh release view state --repo "$REPO" >/dev/null 2>&1 || \
    gh release create state --repo "$REPO" --title "device state" \
      --notes "Emulator userdata snapshots and session proofs. Written by the phone workflow." >/dev/null 2>&1
}
state_present(){ gh release view state --repo "$REPO" --json assets -q '.assets[].name' 2>/dev/null | grep -qx "$ASSET"; }

restore(){
  rel_init
  if state_present; then
    say "restoring saved state"
    gh release download state --repo "$REPO" -p "$ASSET" -O /tmp/state.gz --clobber 2>&1 | tail -2
    ls -l /tmp/state.gz
    mkdir -p "$AVDDIR"
    gunzip -c /tmp/state.gz > "$IMG"
    ls -l "$IMG"
    say "restored $(du -h "$IMG" | cut -f1) userdata in $(( $(date +%s) - T0 ))s total"
    RESTORED=1
  else
    say "no saved state yet: this is a fresh device"
    RESTORED=0
  fi
}

save(){
  say "saving state"
  adb emu kill >/dev/null 2>&1 || true
  for i in $(seq 1 90); do pgrep -f "qemu-system-x86_64" >/dev/null || break; sleep 1; done
  say "emulator stopped"
  [ -f "$IMG" ] || { say "NO USERDATA IMAGE - nothing to save"; return 1; }
  S1=$(date +%s)
  gzip -1 -c "$IMG" > /tmp/state.gz
  S2=$(date +%s)
  ls -l "$IMG" /tmp/state.gz
  rel_init
  gh release delete-asset state "$ASSET" --repo "$REPO" -y >/dev/null 2>&1 || true
  gh release upload state "/tmp/state.gz#$ASSET" --repo "$REPO" --clobber 2>&1 | tail -2
  say "gz made in $((S2-S1))s, upload done in $(( $(date +%s) - S2 ))s"
}

publish_state(){ # text: a live url, or booting / restarting
  B64=$(printf '%s\n' "$1" | base64 -w0)
  SHA=$(gh api "/repos/$REPO/contents/live.txt" --jq .sha 2>/dev/null || true)
  if [ -n "$SHA" ]; then
    gh api -X PUT "/repos/$REPO/contents/live.txt" -f message="live: $1" -f content="$B64" -f sha="$SHA" -f branch=main >/dev/null 2>&1 \
      && say "published: $1" || say "could not publish: $1"
  else
    gh api -X PUT "/repos/$REPO/contents/live.txt" -f message="live: $1" -f content="$B64" -f branch=main >/dev/null 2>&1 \
      && say "published: $1" || say "could not publish: $1"
  fi
}

upload_shot(){ # name file
  gh release upload state "$2#$1" --repo "$REPO" --clobber >/dev/null 2>&1 && say "uploaded $1" || say "upload failed $1"
}
shot(){ adb exec-out screencap -p > "/tmp/$1" 2>/dev/null; ls -l "/tmp/$1"; }

# ---------- boot ----------
boot(){
  say "starting emulator (avd home $ANDROID_AVD_HOME, avd $AVDDIR)"
  emulator -list-avds || true
  ls -l "$AVDDIR" | head -20
  say "config:"; grep -E 'image|hw.lcd|skin|dataPartition|ramSize|abi|tag' "$AVDDIR/config.ini" || true
  nohup emulator -avd "$AVD" -no-window -no-audio -no-boot-anim -gpu swiftshader_indirect \
        -no-snapshot -camera-back none -camera-front none -netdelay none -netspeed full \
        > /tmp/emu.log 2>&1 &
  adb start-server >/dev/null 2>&1
  if ! timeout 240 adb wait-for-device; then
    say "adb never saw the device"
    say "--- emulator log ---"; cat /tmp/emu.log 2>&1
    say "--- end log ---"; exit 1
  fi
  for i in $(seq 1 240); do
    [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = "1" ] && break
    sleep 2
  done
  say "boot_completed after $(( $(date +%s) - T0 ))s (android $(adb shell getprop ro.build.version.release | tr -d '\r'))"
  adb shell settings put global window_animation_scale 0 >/dev/null 2>&1
  adb shell settings put global transition_animation_scale 0 >/dev/null 2>&1
  adb shell settings put global animator_duration_scale 0 >/dev/null 2>&1
  adb shell input keyevent 82 >/dev/null 2>&1
}

first_run_setup(){
  say "installing $APK_URL"
  curl -sSL --max-time 300 -o /tmp/app.apk "$APK_URL"; ls -l /tmp/app.apk
  adb install -r -g /tmp/app.apk 2>&1 | tail -3
  adb shell pm list packages -3
  adb shell monkey -p "$PKG" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
  sleep 20
  adb shell am force-stop "$PKG"
  # a visible, checkable state change that survives a reboot
  adb shell settings put global device_name "PHONE-SESSION-ONE"
  adb shell mkdir -p /sdcard/Download
  adb shell 'echo "written in session one" > /sdcard/Download/SESSION_ONE.txt'
  adb shell cat /sdcard/Download/SESSION_ONE.txt
  adb shell am start -a android.settings.DEVICE_INFO_SETTINGS >/dev/null 2>&1
  sleep 4
  shot "proof-1-before.png"
  upload_shot "proof-1-before.png" /tmp/proof-1-before.png
  adb shell settings get global device_name
}

after_restore_check(){
  say "checking what survived"
  adb shell pm list packages -3
  adb shell settings get global device_name
  adb shell cat /sdcard/Download/SESSION_ONE.txt 2>&1
  adb shell am start -a android.settings.DEVICE_INFO_SETTINGS >/dev/null 2>&1
  sleep 4
  shot "proof-2-after.png"
  upload_shot "proof-2-after.png" /tmp/proof-2-after.png
  adb shell am start -a android.intent.action.MAIN -c android.intent.category.HOME >/dev/null 2>&1
  sleep 2
  shot "proof-3-home.png"
  upload_shot "proof-3-home.png" /tmp/proof-3-home.png
}

# ---------- viewer + tunnel ----------
serve(){
  [ -z "$CODE" ] && CODE=$(head -c 12 /dev/urandom | od -An -tx1 | tr -d ' \n')
  export CODE
  say "starting viewer"
  nohup python3 viewer.py > /tmp/viewer.log 2>&1 &
  sleep 4
  curl -sS --max-time 5 "http://127.0.0.1:8080/ping?k=$CODE" || say "viewer not answering"
  nohup cloudflared tunnel --url http://127.0.0.1:8080 --no-autoupdate > /tmp/cf.log 2>&1 &
  URL=""
  for i in $(seq 1 40); do
    URL=$(grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' /tmp/cf.log | head -1)
    [ -n "$URL" ] && break
    sleep 2
  done
  if [ -z "$URL" ]; then say "TUNNEL FAILED"; tail -20 /tmp/cf.log; else
    say "LIVE tunnel up: $URL (code not printed)"
    publish_state "$URL"
  fi
}

on_exit(){
  rc=$?
  say "session ending rc=$rc"
  publish_state restarting
  save
  say "state saved, total $(( $(date +%s) - T0 ))s"
  gh release upload state /tmp/session.log#session-$RUN.log --repo "$REPO" --clobber >/dev/null 2>&1
  say "handing over to the next session"
  gh workflow run phone.yml --repo "$REPO" --ref main -f minutes="$MINUTES" 2>&1 | tail -3 || say "dispatch failed"
}
trap on_exit EXIT

restore
publish_state booting
boot
if [ "$RESTORED" = "1" ]; then after_restore_check; else first_run_setup; fi
serve
say "session open for $MINUTES minutes"
sleep $(( MINUTES * 60 ))
