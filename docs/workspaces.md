# OpenUltron Workspaces for Windows

This preview adds live Pilot controls, read-only guidance, a disposable Windows desktop and model selection to the [OpenUltron fork](https://github.com/AIMRAN-ai/OpenUltron/tree/feat/ultron-workspaces). The older Windows x64 Preview 1 installer predates these changes.

![Ultron's top-of-screen indicator cycles through listening, looking, typing, paused and done](../assets/ultron-workspaces.gif)

## Install and verify

Use an Intel or AMD x64 PC with Windows 10 or 11, an internet connection and several GB of free space. The bootstrapper contains the compiled interface, Ultron source, guides and uv. It downloads Python 3.12 and the locked desktop, voice and browser dependencies. Model files and the Codex CLI are separate.

1. Obtain the Workspaces executable, SHA-256 checksum and public PEM certificate. Compare the hash with the value from a trusted copy of the distribution notes. In the download folder, run the PowerShell checks below.
2. Stop if the file hash differs or the signature is missing. This test certificate is self-signed, has no trusted timestamp and does not establish a trusted Windows publisher. SmartScreen may warn or block it. Keep Windows security enabled and leave the certificate out of trusted roots.
3. Quit any previous Ultron instance from the tray. Run the verified installer once as your normal user. Leave the console open and follow the prompts. If your policy requires a trusted publisher, wait for a CA-signed build.
4. Reopen from the Desktop or Start menu shortcut. To find the installed app folder, inspect the shortcut target under `%LOCALAPPDATA%\OpenUltron\build-*\app`. Run the remaining commands from that folder.

```powershell
$file = ".\OpenUltron-workspaces-x64.exe"
$expected = (Get-Content "$file.sha256" -Raw).Split(" ")[0]
if ((Get-FileHash $file -Algorithm SHA256).Hash -ne $expected) { throw "File mismatch" }
$sig = Get-AuthenticodeSignature $file
if (!$sig.SignerCertificate) { throw "Missing signer" }
$sig | Format-List Status,StatusMessage,SignerCertificate
```

For cryptographic verification with the supplied public certificate, use `osslsigncode verify -CAfile OpenUltron-workspaces.pem -in OpenUltron-workspaces-x64.exe`. This trusts that certificate only for the verification command. The signature covers the installer and embedded payload. It cannot cover later downloads.

## Try a task

| What you want | How to do it |
| --- | --- |
| Set up two apps | Say or type “Open Notepad and Paint side by side”. The local command reuses eligible windows, opens missing apps when supported, checks placement and tries to undo partial moves. “Arrange” requires both apps to be open. |
| Learn an app | Turn on Pilot and ask “Guide me through changing the font in Notepad” or “Show me how to use Calculator”. Pilot reads the active window. It can draw a marker over one unique, unchanged named control. It cannot click, type or open another app in this mode. |
| Delegate several steps | With Pilot on, try “Open Calculator and add 12 and 30.” Watch the result. A planner can wait for a named control locally and stop when the expected control never appears. |
| Change direction | Press **F8** to pause before moving the mouse. In the desktop task panel, choose **One step** or **Resume**, or type a new instruction and choose **Change goal**. A changed goal resumes from a fresh observation and drops pending commands. A guidance task stays read-only. |
| Stop | Press **Escape twice** within one second, click **Stop**, or turn Pilot off. Windows may still finish an operation already in progress. Stopping cannot undo a completed action. |

The animated Ultron symbol appears at the top of the desktop during Pilot activity and when the desktop voice widget listens, thinks or speaks. It lets clicks pass through. The desktop task panel shows command counts and the last few action types. A completion message from a model is a claim to check. Verify important outcomes in the destination app.

Each Pilot request allows up to 24 commands, eight planning turns and 120 seconds including pauses. The command parser can dispatch several actions from one streamed reply. Opening an app, changing direction or hitting the six-command batch limit triggers another observation. See [Pilot limits](pilot-controls.md) and [native commands](windows-native.md).

## Choose a model

Quit Ultron from the tray. In PowerShell run `& ".\Start Ultron.cmd" --setup`. Select one provider at a time. At the model prompt, type `?` for up to 40 IDs, `?free` or `?oss` to filter by name, then enter a number or an exact model ID. Enter keeps a saved choice and `-` clears it. The provider decides which IDs are available, how much requests cost and which models support chat, streaming or tools. A name containing “free” is no guarantee of price or quota.

- **ChatGPT via Codex CLI** uses [OpenAI's official CLI](https://github.com/openai/codex). Install Node.js and run `npm install -g @openai/codex`, reopen the terminal, run setup and choose **ChatGPT via Codex CLI**. Complete **Sign in with ChatGPT** in the official browser flow. The CLI owns the account session. No OpenAI API key is required for this route. Use `codex login status` to check and `codex logout` to sign out. The CLI lists visible model IDs where supported. Leaving the model blank uses the CLI default. Some CLI versions or plans may expose different models.
- **Codex planning** is a separate opt-in during setup. It sends the request, UI text and prior action results to Codex. Ultron asks for commands in an ephemeral read-only CLI session with shell execution disabled. Ultron checks and executes commands locally. Each CLI turn waits for a complete reply. The shortcut `& ".\Start Ultron.cmd" --codex` selects chat and turns off Codex planning. Pilot then needs Ollama for planning. Local instant commands remain available. ChatGPT conversation history, every ChatGPT model and voice or image entitlements do not carry over.
- **Hosted models** include OpenRouter, NVIDIA, Groq, Together AI, Hugging Face Inference Providers, Gemini, DeepSeek, GLM, Claude and the separately billed OpenAI API. Use the provider's own key at the hidden prompt. The catalog calls the chosen service's models endpoint. If it is unsupported, enter an ID from that provider. For another OpenAI-compatible service use its trusted base URL, generally ending in `/v1`. Use HTTPS for remote services. Changing the custom endpoint clears its previous key.
- **Ollama** routes chat and Pilot directly to the selected Ollama host, even if OmniRoute is installed. Select a model you have pulled and keep the address on localhost for local inference. A remote Ollama host receives your inputs. Existing profiles with a blank provider may still select OmniRoute. Rerun setup and explicitly select Ollama. Voice, vision, web tools and connected services have independent network settings.

## Use a disposable desktop

Windows Sandbox requires a supported Windows Pro, Enterprise or Education installation with virtualization and the Windows Sandbox feature enabled. Restart after enabling it. Use the installed Workspaces host copy. A checkout or a folder created with `--extract` lacks the dedicated installer folder.

1. Choose **New Windows Sandbox…** from the tray, or run `& ".\Start Ultron.cmd" --sandbox` and confirm.
2. The guest runs its own installer. Allow enough time and space for another dependency download. Complete setup inside the guest, then type a task in its own Ultron window. The guest needs a separate provider or local model installation. Its microphone is disconnected.
3. Close the guest to discard its files, accounts and settings. Work completed through an online service can persist outside the guest.

Ultron requests 6144 MB of memory, maps one installer-only folder read-only and disables clipboard redirection, audio input, camera, printers and virtual GPU. It leaves networking enabled for downloads and hosted models, including possible access to your LAN. It shares no host task, profile, documents, cookies or saved provider credentials. The host does not remotely drive the guest. Check [Microsoft's configuration reference](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-configure-using-wsb-file) before using it with sensitive workloads.

## Protect private information

Use hidden local setup prompts for provider keys. On Windows, settings use current-user DPAPI protection at rest. Run `& ".\Start Ultron.cmd" --protect-settings` for existing plaintext settings. Other processes running as your user may still access decrypted values. Stop Pilot, screen sharing and listening before entering a password, payment detail or one-time code directly in the trusted app. Keep secrets out of voice, chat and task goals. Detection is best effort. Visible screen contents can be sent to the selected planner.

## Test and troubleshoot

- Run `& ".\Start Ultron.cmd" --test-windows` in an unlocked interactive session. The smoke test creates two disposable windows, verifies single and paired placements and removes both windows. Real apps may impose minimum sizes or expose ambiguous titles.
- If the indicator is missing, check the desktop widget and Pilot switch. If a highlight is absent, the app may have changed or failed to expose a unique Windows UI Automation control. Guidance can still describe the next step.
- If setup cannot find Codex, open a new terminal and check `codex --version`. Confirm account access and usage limits before trying another model. If Sandbox fails to start, check the Windows edition and feature, then reinstall if the installer-only folder was modified.
- To roll back, quit from the tray and run the older build's shortcut command with `--shortcut`. To remove a build, quit first, disable its startup entry and remove its shortcuts and corresponding build folder. Per-user settings, uv caches, downloaded Python and models may be shared across installations.

## Design and evidence

| Public reference | What influenced this preview |
| --- | --- |
| [Skydive announcement](https://openai.com/index/meet-skydive/), [OpenDive](https://github.com/Alezander9/OpenDive), [Open Skydive](https://github.com/Anil-matcha/open-skydive) | Visible activity, typed or spoken requests, in-task redirection and a read-only walkthrough. |
| [NVIDIA NOCA](https://github.com/NVIDIA/NOCA), [Cua](https://github.com/trycua/cua) | Explicit task limits, observable actions and a separate desktop with restricted sharing. |
| [Browser Use](https://github.com/browser-use/browser-use), [Windows Agent Arena](https://github.com/microsoft/WindowsAgentArena) | Check observable UI state, stop on missing prerequisites and test reproducible Windows tasks. |

The [Windows workflow](https://github.com/AIMRAN-ai/OpenUltron/actions/runs/52709852624) exercises disposable native windows, the indicator renderer, configuration generation and simulated keyboard input. It does not boot a guest or test a live provider account. For a repeatable transport check in a source checkout with desktop dependencies installed, close Ultron and run `python scripts/benchmark_desktop.py`. It uses a loopback mock server. It measures HTTP and discovery overhead. On one Linux development host, 31 requests used one connection, the median of 30 warm mock replies was 1.54 ms and the median of five empty HUD scans was 0.32 ms. Real model latency and Windows task completion need separate measurements.

For an end-to-end comparison, use the same Windows 11 image, hardware, starting windows, prompts and network conditions. Repeat each task from a clean state. Record verified outcomes, incorrect actions, user interventions, elapsed time and provider cost. Include cold startup and failed trials. No head-to-head speed or accuracy result has been established.
