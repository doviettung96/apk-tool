# Project Instructions for AI Agents

This file provides instructions and context for AI coding agents working on this project.

## Build & Test

Primary build command:

```bash
pyinstaller apk_tool.spec
python apk_tool.py --help
dist\apk_tool.exe --help
```

This repo is a Windows Python CLI utility for pulling installed APK bundles from one Android device and installing them on another.

For later Stage-2 `build-and-test` specialization, require a real connected Android device for end-to-end pull/install verification rather than treating hardware as optional.

## Architecture Overview

- `apk_tool.py` contains the CLI entrypoint and ADB-based pull/install flows
- `apk_tool.spec` packages the script into `dist\apk_tool.exe` and bundles local ADB binaries when available

## Conventions & Patterns

- Keep repo-specific workflow guidance outside the managed Beads block below
- Do not frame this repo as reverse-engineering or generic automation work; it is an APK transfer/install utility

<!-- BEGIN TEMPLATE BD WORKFLOW -->
## Workflow Guide

Use `BEADS_WORKFLOW.md` for the current planner, manual executor, and swarm executor flow. All workflow skills are repo-local: Codex skills live under `.codex/skills/`, Claude skills under `.claude/skills/`.

Preferred entry points are `plan-beads`, `swarm-epic`, and `executor-once`. Use `planner-research` only inside a planner session when `brainstorming` still leaves material factual uncertainty. Use `executor-loop` or `executor-loop-epic` for sequential autonomy when swarm coordination is not needed.

The executor test skill lives at `.codex/skills/build-and-test/SKILL.md`; use it between implementation and final verification.

Use `scripts/windows/workflow-status.ps1` or `scripts/posix/workflow-status.sh` to inspect `.beads/workflow/`, the shared control plane, and Beads backend state. Use `scripts/windows/agent-mail.ps1` or `scripts/posix/agent-mail.sh` for shared epic locks, reservations, and mailbox inspection.

## Issue Tracking With `bd`

- Use `bd` for all issue tracking
- Do not use markdown TODO files, TodoWrite, or alternate trackers
- Live `.beads` state is local-only and should not be committed
- Run one top-level epic executor session at a time in a checkout

## Essential Commands

```bash
bd ready --json
bd show <id> --json
bd create --title="Summary" --description="Details" --type=task|bug|feature|epic --priority=2
bd update <id> --status=in_progress
bd close <id> --reason="Completed"
bd dep add <child-id> <parent-id>
git checkout -b epic/<epic-id>
```

## Notes

- Epics must use `--type=epic`
- Check `bd ready` before asking what to work on next
- `swarm-epic` may coordinate workers inside one epic, but only the coordinator updates bead status during swarm execution
- If the current checkout cannot open the Beads database, inspect `bd where` and run `bd bootstrap --yes` before continuing
<!-- END TEMPLATE BD WORKFLOW -->
