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
