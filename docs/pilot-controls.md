# Windows Pilot task controls

These changes apply to the Windows desktop Pilot in this source branch. The original Windows x64 Preview 1 download predates them.

## Follow a task

Open Pilot in the desktop interface and ask it to do something simple, such as opening Calculator and adding 12 and 30. Hover over the Pilot button or use Tab to focus it. An attempted command does not imply success. For example, opening Calculator directly can cost one action and zero model turns.

| Limit | What happens |
| --- | --- |
| 6 commands per observation | Pilot discards any remaining commands from that response, reads the desktop again and asks for an updated plan. |
| 24 commands per request | A direct open, click, wait, scroll, key combination, pointing action or typing command counts once. A remaining model turn can check the result. |
| 8 model turns | Each planning or completion turn counts once. Internal provider retries and individual tool calls are separate. This is not a billing cap. |
| 120 seconds | Pilot stops accepting new actions and stops waiting for streamed replies. In-flight calls can finish later. |

If two consecutive single-command turns attempt the same operation on identical controls and the next turn begins the same way, Pilot stops before attempt three. Waiting is exempt. Repeated keys in one batch are allowed. UI Automation can miss visual changes and can report irrelevant changes, so this check is a heuristic.

If a newly opened app cannot be found after repeated checks, Pilot stops without reading the unrelated foreground window. Bring the desired window forward, verify its contents and give a fresh instruction. Matching still uses the existing Windows process and title lookup. Two windows with similar titles can be ambiguous.

## Stay in control

Press **F8** to pause before moving the mouse to the task panel. **One step** permits a single Pilot command and pauses again if the task is still running. **Change goal** discards queued commands and resumes with a fresh observation. Waiting for a visible control also counts as a command. Pausing consumes the original time budget.

Press Escape twice within one second or turn Pilot off. Switching it back on does not resume the interrupted task. Cancellation cannot reverse a purchase, a sent message or any other completed action. Keep confirmation prompts enabled and handle private fields manually.

The progress feed keeps only the last six command kinds in memory, plus counts and status. It resets at the next task. It does not add a persistent transcript, screenshots, typed text, control labels or URLs to this history. The planner still receives task context and screen controls. Existing activity logs, providers and operating system permissions remain separate. Keep secrets out of chat and stop Pilot before entering sensitive information.

## Design references

NVIDIA NOCA's [task limits and audit guide](https://github.com/NVIDIA/NOCA/blob/main/agent/docs/guides/budgets-and-audit.md) and [Windows UI Automation provider](https://github.com/NVIDIA/NOCA/blob/main/controllers/computer_controller/docs/windows-uia-semantic-provider.md) informed these controls. OpenUltron implements them locally with no new service, GPU requirement or NOCA code dependency. Pilot operates in its current desktop session. To work inside a fresh guest, [launch Windows Sandbox](workspaces.md#use-a-disposable-desktop) and run Pilot there.
