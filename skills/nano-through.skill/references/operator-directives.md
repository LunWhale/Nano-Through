# Operator directives (non-chat harness)

The WebUI / agent supervisor should expose buttons, not a free-form chat loop:

- **Pause** — stop before next part
- **Resume** — continue
- **Skip** — mark current/named part skipped
- **Stop** — terminal
- **Note** — append human message to `directives.jsonl`

JobRunner persists directives and surfaces status: accepted / rejected / skipped counts.
Agents acting as supervisors should mirror the same state machine when driving `JobRunner` headlessly.
