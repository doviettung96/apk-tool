This repo is a Windows Python CLI utility for pulling installed APK bundles from one Android device and installing them on another.

Build/smoke commands to prefer in plans:

```bash
pyinstaller apk_tool.spec
python apk_tool.py --help
dist\apk_tool.exe --help
```

When the repo-local `build-and-test` skill is later specialized, require a real connected Android device for full end-to-end verification.

<!-- BEGIN TEMPLATE BD WORKFLOW -->
This repo uses `bd` for issue tracking. Use `bd`, not markdown TODO files or alternate trackers.

Live `.beads` state is local-only and should not be committed. Use one top-level epic executor session at a time in a checkout.

Preferred workflow entry points are `plan-beads`, `swarm-epic`, and `executor-once`. Use `planner-research` only inside planner sessions, and keep `writing-plans` executor-only.

Useful commands:

```bash
bd ready --json
bd show <id> --json
bd update <id> --status=in_progress
bd close <id> --reason="Completed"
bd dep add <child-id> <parent-id>
```
<!-- END TEMPLATE BD WORKFLOW -->
