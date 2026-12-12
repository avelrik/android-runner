# android-runner

A free cloud Android device, for looking at the app on a real phone-sized screen without
holding a phone.

## What it does

One GitHub Actions job boots a real Android emulator (Pixel 5 profile, Android 11, x86_64
with KVM), installs an APK, launches it, taps it, and uploads the screenshots as the run's
artifact. A run takes about two and a half minutes.

## How to run it

Actions -> android-emulator -> Run workflow. Two inputs, both defaulted to AvelrikStudio:

- `apk` - the APK URL to install (default `https://avelrik.github.io/download/AvelrikStudio.apk`)
- `pkg` - the package id to launch (default `com.avelrik.studio`)

The screenshots arrive on the run page under Artifacts -> `android-screenshots`.

## What it proves, and what it does not

It proves the app installs, launches, and responds to a tap on a real Android. It is a
screenshot per run, not a live view: the job boots, acts, screenshots and exits. A live view
would need a frame pusher and a tunnel, the way the machine runner does it.

The image is a Play Store image, so Play Services are present. Chrome on it stops at its own
first-run welcome screen, so a page opened in Chrome needs one tap before it is worth
shooting. The app itself does not: it carries its own webview.

This repo is public on purpose. Standard-runner minutes are free and unlimited on a public
repo; a private repo would spend the account's 2,000 free minutes a month at about 3 minutes
a run.

## Note for the next lane

Files in this repo cannot be written through the GitHub API with the tokens available to the
assistant in this workspace. Reads work and a workflow can be dispatched, but every write,
this README included, comes back `Resource not accessible by personal access token`. So the
workflow file was committed through a signed-in browser session, and any future edit to it
has to go the same way. Do not spend a turn discovering this again.

## Proving an update fired

The version chip in the header is the only honest signal that the app is running a new
language. A publish that changed files but not the chip has not reached the app.

1. Install the APK that carries the old language and launch it once. The chip reads the
   language inside the APK, for example `lang 1.3.24`.
2. Publish the new `lang.enc` and a `lang-manifest.json` naming its version and sha256, and
   leave the APK alone. The app reads that manifest about a second after launch.
3. Relaunch the app without reinstalling anything. The chip must read the new version, for
   example `lang 1.3.54`.

If the chip does not move, the update did not fire. That is a failed update, not a slow one:
the app compares versions once at launch and never retries. The message line names the reason
(`Update failed: ...`).

## What happens when an update fails

Nothing is lost and the app keeps the language it had. Every gate runs before anything is
written: the download must match the manifest's sha256, must open with the app's key, must
say the version the manifest says, and must not carry fewer models than the app can show. The
write replaces `bundle.avb` through a temp file and a rename, so a failed replace throws
"could not replace the bundle" and leaves the previous bundle in place. The app reboots into
the new language only after a successful write.

The one case that does not fall back is a stored bundle that exists but no longer opens, for
example after a key change: `boot()` shows "language failed to load: <reason>" instead of
using the copy inside the APK, and there is no reset control in the app. Treat the bundle key
as part of the release contract, not a build detail.
