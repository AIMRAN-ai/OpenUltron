# OpenUltron Windows x64 Preview 1

For the newer Workspaces test build, see the [Workspaces guide](../../docs/workspaces.md). The hashes and signer below apply only to Preview 1.

[Download the prerelease](https://github.com/AIMRAN-ai/OpenUltron/releases/tag/windows-x64-preview.1) from AIMRAN-ai/OpenUltron. This is an independent fork. The executable is a per-user installer for 64-bit Intel and AMD PCs running Windows 10 or 11. It needs internet access and several GB of free space. Use a normal user account. Native ARM64 and 32-bit builds are not included.

## Changes and limitations

- The compiled web interface shares the API's IPv4 loopback port. Launching the interface no longer requires Node, Vite or a second server.
- If no general inference engine is available, the packaged desktop can still open. Features that use a general engine require starting one and restarting Ultron.
- Pilot checks for cancellation in 25 ms increments during scripted waits and window discovery. Press Escape twice within a second. A running external operation can take longer to stop. Cancellation cannot undo completed actions.
- This build uses the source at commit 00aeb6c. The release commit adds documentation and the public certificate. The signed installer covers the embedded application and uv. Python, dependencies and models downloaded later are separate.
- Linux checks covered extraction, local server startup without a model, static assets and rejection of a foreign browser origin. The focused suite passed 262 tests with 34 skips. Native Windows installation, SmartScreen behavior, voice hardware, live sign-in and UI automation remain unverified. No comparative performance benchmark was run.

## Verify before opening

Download OpenUltron-x64.exe, OpenUltron-x64.exe.sha256 and OpenUltron-preview.pem from the same release. The executable has a SHA-256 Authenticode signature from a one-time, self-signed RSA certificate. Windows may show an untrusted publisher or a SmartScreen warning. Do not install the certificate as a trusted root or disable Windows security. If policy requires a trusted publisher, wait for a CA-signed build.

In PowerShell, open the download folder and check the file and embedded signer against these pinned values. Compare with a copy of this guide from a source you trust.

```powershell
$file = ".\OpenUltron-x64.exe"
$expected = "c5a8320eb066e989250fcdd6dc03359b629dc51ff999d94cc345c8e4f4b2bc58"
if ((Get-FileHash $file -Algorithm SHA256).Hash -ne $expected) { throw "File mismatch" }
$sig = Get-AuthenticodeSignature $file
if (!$sig.SignerCertificate) { throw "Missing signer" }
$sha = [System.Security.Cryptography.SHA256]::Create()
$fp = [BitConverter]::ToString($sha.ComputeHash($sig.SignerCertificate.RawData)).Replace("-", "")
$sha.Dispose()
if ($fp -ne "7679CCE32C7499699A36DB0875942D0AF68544DED3817593FA647C86DBB92597") { throw "Signer mismatch" }
$sig | Format-List Status,StatusMessage
```

Stop on a mismatch. Matching hashes identify this file and certificate. Windows can still report an untrusted chain. To verify the signature mathematically with osslsigncode 2.9, use the public certificate only for this command.

```sh
openssl x509 -in OpenUltron-preview.pem -noout -fingerprint -sha256
osslsigncode verify -CAfile OpenUltron-preview.pem -in OpenUltron-x64.exe
```

Expect one verified signature and matching message digests. The certificate expires on 26 December 2027 at 13:22 UTC. There is no trusted timestamp. After expiry, time-based validation may fail. The private signing key was discarded after signing. Future builds require a new certificate.

## Install and configure

1. Run OpenUltron-x64.exe once. Leave the console open. It extracts to a new `%LOCALAPPDATA%\OpenUltron\build-*\app` folder, then uv installs managed Python 3.12 and dependencies from uv.lock. The initial download can be large.
2. Choose a provider in setup. For ChatGPT text chat, separately install the [official Codex CLI](https://developers.openai.com/codex/cli/), choose ChatGPT via Codex and finish sign-in in the browser. An eligible account is required. This path needs no GPT API key. It does not provide general model access for Pilot, vision or voice.
3. For local inference, install Ollama, start it and download a compatible model selected in setup. Browser automation can require separate browser binaries. Speech may require microphone permission, additional voices or downloaded models.
4. Reopen using the Ultron Desktop or Start Menu shortcut. To locate the app directory, inspect the shortcut target. In PowerShell there, use the following commands as needed.

| Command | Purpose |
| --- | --- |
| `& ".\Start Ultron.cmd" --setup` | Change provider or settings |
| `& ".\Start Ultron.cmd" --codex` | Connect ChatGPT for text |
| `& ".\Start Ultron.cmd" --protect-settings` | Protect existing settings with Windows DPAPI |
| `& ".\Start Ultron.cmd" --no-start` | Run setup and checks |
| `& ".\Start Ultron.cmd" --shortcut` | Recreate shortcuts |

To inspect the payload without installing, run `.\OpenUltron-x64.exe --extract .\UltronInspection` in the download directory. The destination must not already exist.

## Privacy and safe use

Use masked setup prompts for API keys. Windows DPAPI protects the settings file at rest for your account. Processes running as you may still access decrypted data. Keep passwords, payment details and one-time codes out of chat, screenshots, voice requests and logs. Stop Pilot before manually entering sensitive information. Review any requested action before approving it. Cloud providers receive submitted content and online speech services may receive text. Choose local models and offline voices when appropriate. Use `codex logout` to end the CLI session.

## Troubleshooting and removal

- If downloads fail, check free space, internet and proxy settings. Copy only the error message after removing sensitive data. Re-running setup creates a new build folder.
- If the UI is missing, quit from the tray, run the checks above and inspect `%USERPROFILE%\.openjarvis\desktop-services.log` under the default configuration. Keep loopback ports 8000–8009 available for automatic selection. Do not expose them to the public internet.
- If speech fails, check the default input/output devices, Windows microphone permission for desktop apps and the selected speech provider. Try text chat separately.
- To upgrade, quit Ultron before running a new verified installer. To roll back, open the previous build and recreate its shortcuts. To uninstall, disable start-at-login, quit, remove the Ultron shortcuts and delete only the relevant build folders. User configuration, uv caches, managed Python and models are separate. Back up settings before removing anything shared.
- [Report an issue](https://github.com/AIMRAN-ai/OpenUltron/issues) with the preview version, Windows version, reproduction steps and redacted errors. Never upload settings files or private conversation history.

## Build

Use a clean checkout, Go 1.27, Python 3.12, Node 22+ and npm. Run
`npm ci` and `npm run build` inside frontend. From the repository root run

```sh
python -m pip download --no-deps --only-binary=:all: --platform win_amd64 uv==0.14.0
python packaging/windows/build.py uv-0.14.0-py3-none-win_amd64.whl OpenUltron-x64.exe
```

The builder checks the uv wheel hash before embedding it with the app.
Setting CHECK_EXTRACTION=1 also runs the extractor on the build host.
The build command produces an unsigned file. Test on a clean Windows machine before a stable release.
Check first-run setup, shortcut relaunch, a second app holding port 8000,
microphone permissions and cancellation with a double Escape.

The interruptible waits were informed by
[OpenDive](https://github.com/Alezander9/OpenDive/blob/225d0c7/command/command.go)
and [Skydive's public description](https://openai.com/index/meet-skydive/).
No continuous screenshot upload is required for this change.
