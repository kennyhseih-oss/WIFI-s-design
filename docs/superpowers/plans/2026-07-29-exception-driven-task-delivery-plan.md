# Exception-Driven Task Delivery Implementation Plan

## Amendment v2 (2026-07-29)

- [x] Remove the user-facing two-mode wording; the user may send a command to 00 or a child task.
- [x] Keep single-task self-delivery as the default execution rule.
- [x] Route multi-domain commands misassigned to a child to 00 once for decomposition; the source task exits.
- [x] Treat multiple steps within one ownership domain as one autonomous task.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace routine centralized acceptance with trial-mode child-task self-delivery and 00 exception intervention.

**Architecture:** The governance document is the normative protocol, while the setup guide presents the same behavior in user-facing language. No business code or production data changes are required; enforcement relies on task ownership, Git branch checks, risk gates, and thread routing rules already available in Codex.

**Tech Stack:** Markdown governance, Git branches/worktrees, Codex task messaging, PowerShell verification.

---

### Task 1: Replace centralized routing and acceptance rules

**Files:**
- Modify: `docs/multi-task-development-governance.md`

- [x] **Step 1: Change the role of 00**

State that 00 manages roadmap, progress, exceptions, cross-task work, formal data and releases; ordinary single-task delivery does not require 00 acceptance.

- [x] **Step 2: Make one-hop routing terminal for the source task**

Require the source task to stop after one successful send, remove target acknowledgement and completion callbacks, retain one retry and `route_depth=1` loop protection.

- [x] **Step 3: Add target-task self-delivery gates**

Define proportional tests, task-branch commit, guarded `--no-ff` merge, target smoke verification, direct user delivery and failure escalation.

- [x] **Step 4: Replace full synchronization with lazy synchronization**

Require only the delivering task to align with the new `main`; other tasks update before their next command or at a milestone.

### Task 2: Rewrite the user operating guide

**Files:**
- Modify: `docs/codex-task-setup-guide.md`

- [x] **Step 1: Explain wrong-task routing in plain language**

Show `source routes once and exits -> target completes and replies` without 00 or a return message to the source.

- [x] **Step 2: Replace the two-stage handoff template**

Provide one child-task completion instruction that asks the owning task to verify, commit, integrate when eligible and report directly to the user.

- [x] **Step 3: Explain when to use 00**

List multi-task, unclear ownership, public contracts, formal data, conflicts, failures and milestone releases.

- [x] **Step 4: Mark the protocol as adjustable trial behavior**

Explain that the user can revise the balance after practical use and that efficiency is a first-class success metric.

### Task 3: Persist governance context

**Files:**
- Modify: `handoff.md`
- Modify: `.planning/00-exception-driven-governance-2026-07-29/task_plan.md`
- Modify: `.planning/00-exception-driven-governance-2026-07-29/findings.md`
- Modify: `.planning/00-exception-driven-governance-2026-07-29/progress.md`

- [x] **Step 1: Record the trial protocol in handoff**

Add the effective date, source-task exit rule, target ownership, 00 escalation triggers, lazy synchronization and review trigger.

- [x] **Step 2: Record implementation evidence**

Update scoped planning with exact files, structural checks, Git boundaries and notification status.

### Task 4: Verify and commit the protocol

**Files:**
- Verify: `docs/multi-task-development-governance.md`
- Verify: `docs/codex-task-setup-guide.md`
- Verify: `docs/superpowers/specs/2026-07-29-exception-driven-task-delivery-design.md`
- Verify: `docs/superpowers/plans/2026-07-29-exception-driven-task-delivery-plan.md`

- [x] **Step 1: Scan for obsolete centralized requirements**

Run focused searches for source acknowledgement waits, mandatory 00 re-acceptance, ordinary full regression and ordinary full worktree synchronization. Expected: no active rule requires them for eligible single-task delivery.

- [x] **Step 2: Verify safety invariants**

Confirm formal data, protected paths, dependency changes, public contracts, conflicts, failures and releases still escalate to 00.

- [x] **Step 3: Verify change boundaries**

Run `git diff --check`, inspect changed paths and confirm business code, dependencies and `workspace_data` have zero changes.

- [x] **Step 4: Commit**

Stage only the two governance documents, design, plan, handoff and scoped planning, then commit with `docs: adopt exception-driven task delivery`.

### Task 5: Activate the trial protocol

**Files:**
- No additional tracked files

- [x] **Step 1: Sync task worktrees safely**

Fast-forward Task 10–90 to the new governance commit; protect and restore any pre-existing scoped planning changes before synchronization.

- [x] **Step 2: Notify each child task**

Send one governance message that states its ownership, source-task exit behavior, self-delivery gates, direct user reporting and 00 escalation conditions. The notification itself must not start development.

- [x] **Step 3: Verify activation**

Confirm all nine task branches contain the governance commit, expected pre-existing changes are preserved, and no task began unrelated work.
