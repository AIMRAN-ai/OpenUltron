# Windows x64 installer

Run OpenUltron-x64.exe as your normal Windows user. It extracts a fresh
build into %LOCALAPPDATA%\OpenUltron, downloads managed Python 3.12 and
the desktop, browser and voice dependencies with uv, creates shortcuts
and opens setup. Allow several GB for dependencies and model caches.
The build is unsigned. Verify the SHA-256 against the download before use.

Use the Ultron shortcut for subsequent starts. Re-running the installer
creates another build and updates the shortcuts. Quit from the tray before
upgrading. To remove a build, quit Ultron, remove its shortcuts and delete
that build's folder. User settings, uv caches and downloaded models stay
separate. To unpack without installing, pass --extract NEW_FOLDER.

The bundled web UI shares the API's IPv4 loopback port. Node and Vite
are unnecessary for the UI. Codex text chat needs a separately installed
Codex CLI and an eligible account. Local inference needs a running backend
and model. Voice and browser features can require extra models, browser
binaries or services. Choose offline speech for private content. Never paste
credentials or payment data into chat.

## Build

Use a clean checkout, Go 1.27, Python 3.12, Node 22+ and npm. Run
`npm ci` and `npm run build` inside frontend. From the repository root run

```sh
python -m pip download --no-deps --only-binary=:all: --platform win_amd64 uv==0.14.0
python packaging/windows/build.py uv-0.14.0-py3-none-win_amd64.whl OpenUltron-x64.exe
```

The builder checks the uv wheel hash before embedding it with the app.
Setting CHECK_EXTRACTION=1 also runs the extractor on the build host.
Test on a clean Windows machine before distributing a signed release.
Check first-run setup, shortcut relaunch, a second app holding port 8000,
microphone permissions and cancellation with a double Escape.

The interruptible waits were informed by
[OpenDive](https://github.com/Alezander9/OpenDive/blob/225d0c7/command/command.go)
and [Skydive's public description](https://openai.com/index/meet-skydive/).
No continuous screenshot upload is required for this change.
