"""Clean-room showcase fixtures for the Parley Theme Visualizer.

Produces T3 Code orchestration-v2 snapshots that exercise every visual state
Parley styles: Messenger bubbles, recessed fenced code blocks, Work Log on
demand (reasoning, multi-step tool groups, file edits, command output,
"Worked for ..." pills), errors that stay visible in Messenger, Default Chat
step cards, an active typing/working turn with the softened stop button, and a
populated sidebar with compact provider badges.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

ENV_ID = "environment:parley-demo"
NOW = datetime(2026, 12, 1, 14, 42, 0, tzinfo=timezone.utc)


def iso(offset_seconds: int = 0) -> str:
    dt = NOW + timedelta(seconds=offset_seconds)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")


# Stable IDs matching install.py's Messenger selector targeting
PROJECT_JUNIPER = "proj-juniper"
PROJECT_PARLEY = "proj-parley"
PROJECT_HOMELAB = "proj-homelab"

THREAD_JUNIPER_MAIN = "thr-juniper-main"
THREAD_JUNIPER_LIVE = "thr-juniper-live"
THREAD_JUNIPER_ERROR = "thr-juniper-error"
THREAD_PARLEY_DEV = "thr-parley-dev"
THREAD_PARLEY_LIVE = "thr-parley-live"
THREAD_HOMELAB_DNS = "thr-homelab-dns"


def _creation(actor: str = "user") -> dict[str, Any]:
    return {"createdBy": actor, "creationSource": "web" if actor == "user" else "provider"}


def _base_item(
    item_id: str,
    thread_id: str,
    run_id: str | None,
    ordinal: int,
    status: str,
    title: str | None,
    started_s: int,
    completed_s: int | None,
    *,
    tool_surface: str | None = None,
    tool_icon: str | None = None,
) -> dict[str, Any]:
    _ = (tool_surface, tool_icon)
    item: dict[str, Any] = {
        "id": item_id,
        "threadId": thread_id,
        "runId": run_id,
        "nodeId": None,
        "providerThreadId": f"pthr-{thread_id}",
        "providerTurnId": f"pturn-{run_id}" if run_id else None,
        "nativeItemRef": None,
        "parentItemId": None,
        "ordinal": ordinal,
        "status": status,
        "title": title,
        "startedAt": iso(started_s),
        "completedAt": iso(completed_s) if completed_s is not None else None,
        "updatedAt": iso(completed_s if completed_s is not None else started_s),
    }
    return item


def _project_items(thread_id: str, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "position": idx,
            "visibility": "local",
            "sourceThreadId": thread_id,
            "sourceItemId": item["id"],
            "item": item,
        }
        for idx, item in enumerate(items)
    ]


def _make_run(
    run_id: str,
    thread_id: str,
    ordinal: int,
    instance_id: str,
    model: str,
    user_msg_id: str,
    status: str,
    requested_s: int,
    started_s: int,
    completed_s: int | None,
) -> dict[str, Any]:
    return {
        "id": run_id,
        "threadId": thread_id,
        "ordinal": ordinal,
        "providerInstanceId": instance_id,
        "modelSelection": {"instanceId": instance_id, "model": model},
        "providerThreadId": f"pthr-{thread_id}",
        "userMessageId": user_msg_id,
        "rootNodeId": None,
        "activeAttemptId": f"att-{run_id}" if completed_s is None else None,
        "status": status,
        "requestedAt": iso(requested_s),
        "startedAt": iso(started_s),
        "completedAt": iso(completed_s) if completed_s is not None else None,
        "checkpointId": None,
        "contextHandoffId": None,
        "workStartedAt": iso(started_s),
    }


def _make_attempt(
    run_id: str,
    thread_id: str,
    instance_id: str,
    model: str,
    status: str,
    started_s: int,
    completed_s: int | None,
) -> dict[str, Any]:
    _ = model
    return {
        "id": f"att-{run_id}",
        "runId": run_id,
        "attemptOrdinal": 1,
        "rootNodeId": f"node-{run_id}",
        "providerInstanceId": instance_id,
        "providerThreadId": f"pthr-{thread_id}",
        "providerTurnId": f"pturn-{run_id}",
        "reason": "initial",
        "status": status,
        "startedAt": iso(started_s),
        "completedAt": iso(completed_s) if completed_s is not None else None,
    }


def _conv_msg(
    msg_id: str,
    thread_id: str,
    run_id: str | None,
    role: str,
    text: str,
    at_s: int,
    *,
    streaming: bool = False,
) -> dict[str, Any]:
    return {
        **_creation("user" if role == "user" else "agent"),
        "id": msg_id,
        "threadId": thread_id,
        "runId": run_id,
        "nodeId": None,
        "role": role,
        "text": text,
        "attachments": [],
        "streaming": streaming,
        "createdAt": iso(at_s),
        "updatedAt": iso(at_s),
    }


def _user_item(
    item_id: str,
    msg_id: str,
    thread_id: str,
    run_id: str,
    ordinal: int,
    text: str,
    at_s: int,
) -> dict[str, Any]:
    return {
        **_base_item(item_id, thread_id, run_id, ordinal, "completed", None, at_s, at_s),
        **_creation("user"),
        "type": "user_message",
        "messageId": msg_id,
        "inputIntent": "turn_start",
        "text": text,
        "attachments": [],
    }


def _assistant_item(
    item_id: str,
    msg_id: str,
    thread_id: str,
    run_id: str,
    ordinal: int,
    text: str,
    started_s: int,
    completed_s: int,
    *,
    phase: str = "final_answer",
    streaming: bool = False,
) -> dict[str, Any]:
    return {
        **_base_item(
            item_id,
            thread_id,
            run_id,
            ordinal,
            "running" if streaming else "completed",
            None,
            started_s,
            None if streaming else completed_s,
        ),
        "type": "assistant_message",
        "phase": phase,
        "messageId": msg_id,
        "text": text,
        "attachments": [],
        "streaming": streaming,
    }


def build_environment_descriptor(server_version: str = "0.1.14-nightly") -> dict[str, Any]:
    return {
        "environmentId": ENV_ID,
        "label": "MacBook Pro",
        "platform": {"os": "darwin", "arch": "arm64", "machine": "laptop"},
        "serverVersion": server_version,
        "orchestrationProtocolVersion": 2,
        "capabilities": {
            "repositoryIdentity": False,
            "environmentThemes": True,
            "inlineMessageContext": True,
            "threadSettlement": True,
            "threadPinning": True,
            "threadStop": True,
            "threadVisitedTracking": True,
            "projectSettingsOverrides": True,
        },
    }


def build_auth_descriptor() -> dict[str, Any]:
    return {
        "policy": "unsafe-no-auth",
        "bootstrapMethods": ["desktop-bootstrap"],
        "sessionMethods": ["browser-session-cookie"],
        "sessionCookieName": "t3_demo_session",
    }


def build_auth_session() -> dict[str, Any]:
    scopes = [
        "orchestration:read",
        "orchestration:operate",
        "settings:write",
        "providers:manage",
        "environment:maintain",
        "filesystem:read",
        "filesystem:write",
        "terminal:read",
        "terminal:operate",
    ]
    return {
        "authenticated": True,
        "auth": build_auth_descriptor(),
        "scopes": scopes,
        "permissions": scopes,
        "sessionMethod": "browser-session-cookie",
        "sessionId": "session-parley-demo",
        "expiresAt": iso(86400),
    }


def build_providers() -> list[dict[str, Any]]:
    return [
        {
            "instanceId": "claudeAgent",
            "driver": "claudeAgent",
            "displayName": "Claude Code",
            "enabled": True,
            "installed": True,
            "version": "2.1.40",
            "status": "ready",
            "auth": {"status": "authenticated", "label": "Demo"},
            "checkedAt": iso(-300),
            "availability": "available",
            "models": [
                {
                    "slug": "claude-sonnet-4-6",
                    "name": "Claude Sonnet 4.6",
                    "shortName": "Sonnet 4.6",
                    "isCustom": False,
                    "isDefault": True,
                    "capabilities": None,
                },
                {
                    "slug": "claude-opus-4-6",
                    "name": "Claude Opus 4.6",
                    "shortName": "Opus 4.6",
                    "isCustom": False,
                    "capabilities": None,
                },
            ],
            "slashCommands": [],
            "skills": [],
        },
        {
            "instanceId": "codex",
            "driver": "codex",
            "displayName": "Codex",
            "enabled": True,
            "installed": True,
            "version": "0.118.0",
            "status": "ready",
            "auth": {"status": "authenticated", "label": "Demo"},
            "checkedAt": iso(-300),
            "availability": "available",
            "models": [
                {
                    "slug": "gpt-5.4",
                    "name": "GPT-5.4",
                    "shortName": "GPT-5.4",
                    "isCustom": False,
                    "isDefault": True,
                    "capabilities": None,
                },
            ],
            "slashCommands": [],
            "skills": [],
        },
        {
            "instanceId": "antigravity-work",
            "driver": "antigravity",
            "displayName": "Antigravity Work",
            "badgeLabel": "AW",
            "accentColor": "#22c55e",
            "enabled": True,
            "installed": True,
            "version": "2.0.0",
            "status": "ready",
            "auth": {"status": "authenticated", "label": "Work"},
            "checkedAt": iso(-300),
            "availability": "available",
            "models": [
                {
                    "slug": "gemini-3-pro",
                    "name": "Gemini 3 Pro",
                    "shortName": "Gemini 3",
                    "isCustom": False,
                    "isDefault": True,
                    "capabilities": None,
                },
            ],
            "slashCommands": [],
            "skills": [],
        },
    ]


def build_projects() -> list[dict[str, Any]]:
    return [
        {
            "id": PROJECT_JUNIPER,
            "title": "Juniper",
            "hasCustomTitle": True,
            "workspaceRoot": "/Users/demo/Juniper",
            "repositoryIdentity": None,
            "defaultModelSelection": {
                "instanceId": "claudeAgent",
                "model": "claude-sonnet-4-6",
            },
            "defaultThreadEnvMode": "local",
            "scripts": [],
            "createdAt": iso(-86400 * 14),
            "updatedAt": iso(-60),
        },
        {
            "id": PROJECT_PARLEY,
            "title": "parley",
            "hasCustomTitle": True,
            "workspaceRoot": "/Users/demo/parley",
            "repositoryIdentity": None,
            "defaultModelSelection": {
                "instanceId": "antigravity-work",
                "model": "gemini-3-pro",
            },
            "defaultThreadEnvMode": "local",
            "scripts": [],
            "createdAt": iso(-86400 * 10),
            "updatedAt": iso(-180),
        },
        {
            "id": PROJECT_HOMELAB,
            "title": "Home Lab",
            "hasCustomTitle": True,
            "workspaceRoot": "/Users/demo/homelab",
            "repositoryIdentity": None,
            "defaultModelSelection": {
                "instanceId": "codex",
                "model": "gpt-5.4",
            },
            "defaultThreadEnvMode": "local",
            "scripts": [],
            "createdAt": iso(-86400 * 7),
            "updatedAt": iso(-3600),
        },
    ]


def build_threads_and_projections() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Return (thread_shells, projections_by_thread_id)."""
    shells: list[dict[str, Any]] = []
    projections: dict[str, dict[str, Any]] = {}

    def register(
        thread_id: str,
        project_id: str,
        title: str,
        instance_id: str,
        model: str,
        branch: str | None,
        status: str,
        runs: list[dict[str, Any]],
        attempts: list[dict[str, Any]],
        messages: list[dict[str, Any]],
        items: list[dict[str, Any]],
        created_s: int,
        updated_s: int,
        *,
        active_run_id: str | None = None,
        activity_started_s: int | None = None,
        last_error: str | None = None,
    ) -> None:
        latest_run = runs[-1] if runs else None
        latest_msg = messages[-1] if messages else None
        user_msgs = [m for m in messages if m["role"] == "user"]
        latest_user_at = user_msgs[-1]["createdAt"] if user_msgs else None
        lineage = {
            "parentThreadId": None,
            "relationshipToParent": None,
            "rootThreadId": thread_id,
        }
        app_thread = {
            **_creation("user"),
            "id": thread_id,
            "projectId": project_id,
            "title": title,
            "providerInstanceId": instance_id,
            "modelSelection": {"instanceId": instance_id, "model": model},
            "runtimeMode": "full-access",
            "interactionMode": "default",
            "branch": branch,
            "worktreePath": None,
            "activeProviderThreadId": f"pthr-{thread_id}",
            "lineage": lineage,
            "forkedFrom": None,
            "createdAt": iso(created_s),
            "updatedAt": iso(updated_s),
            "archivedAt": None,
            "settledOverride": None,
            "settledAt": None,
            "lastVisitedAt": iso(updated_s),
            "deletedAt": None,
        }
        shell: dict[str, Any] = {
            **_creation("user"),
            "id": thread_id,
            "projectId": project_id,
            "title": title,
            "providerInstanceId": instance_id,
            "modelSelection": {"instanceId": instance_id, "model": model},
            "runtimeMode": "full-access",
            "interactionMode": "default",
            "branch": branch,
            "worktreePath": None,
            "lineage": lineage,
            "forkedFrom": None,
            "activeProviderThreadId": f"pthr-{thread_id}",
            "latestRunId": latest_run["id"] if latest_run else None,
            "latestRunRequestedAt": latest_run["requestedAt"] if latest_run else None,
            "latestRunStartedAt": latest_run["startedAt"] if latest_run else None,
            "latestRunCompletedAt": latest_run["completedAt"] if latest_run else None,
            "activeRunId": active_run_id,
            "activityRunStartedAt": iso(activity_started_s) if activity_started_s is not None else None,
            "activityRunStatus": "running" if active_run_id else None,
            "status": status,
            "lastError": last_error,
            "pendingRuntimeRequest": None,
            "latestVisibleMessage": (
                {
                    "id": latest_msg["id"],
                    "role": latest_msg["role"],
                    "text": latest_msg["text"][:160],
                    "updatedAt": latest_msg["updatedAt"],
                }
                if latest_msg
                else None
            ),
            "latestUserMessageAt": latest_user_at,
            "latestUserAuthoredMessageAt": latest_user_at,
            "hasActionableProposedPlan": False,
            "pendingBackgroundTasks": [],
            "providerInstanceHistory": [instance_id],
            "itemCount": len(items),
            "visibleItemCount": len(items),
            "createdAt": iso(created_s),
            "updatedAt": iso(updated_s),
            "archivedAt": None,
            "settledOverride": None,
            "settledAt": None,
            "lastVisitedAt": iso(updated_s),
            "deletedAt": None,
        }
        projection = {
            "thread": app_thread,
            "runs": runs,
            "attempts": attempts,
            "nodes": [],
            "subagents": [],
            "providerSessions": [],
            "providerThreads": [],
            "providerTurns": [],
            "runtimeRequests": [],
            "messages": messages,
            "plans": [],
            "turnItems": items,
            "checkpointScopes": [],
            "checkpoints": [],
            "contextHandoffs": [],
            "contextTransfers": [],
            "visibleTurnItems": _project_items(thread_id, items),
            "updatedAt": iso(updated_s),
        }
        shells.append(shell)
        projections[thread_id] = projection

    # ── 1. Juniper (Messenger): Main showcase with rich Work Log & recessed code ──
    u1 = "Can you check the bubble contrast on light themes and smooth out the topographic rings?"
    a1 = (
        "All set — outgoing bubble text now resolves for WCAG AA contrast across every palette "
        "and custom hex accent, and I filtered out the tiny peak loops in the contour generator:\n\n"
        "```css\n"
        "--messenger-me: mix(accent 22%, surface);\n"
        "--messenger-me-text: contrast(accent, bright);\n"
        "```\n\n"
        "All 14 unit tests and the `122/122` selector check pass."
    )
    u2 = "Nice! Does it keep errors visible while the work log is tucked away?"
    a2 = (
        "Always. Tool steps, thoughts, and timing pills stay tucked away while you chat, "
        "and appear in order between bubbles whenever you open **Thread Details**. "
        "Errors, approvals, and usage notices always show right in the conversation."
    )

    j_runs = [
        _make_run("run-j1", THREAD_JUNIPER_MAIN, 1, "claudeAgent", "claude-sonnet-4-6", "msg-ju1", "completed", -480, -479, -461),
        _make_run("run-j2", THREAD_JUNIPER_MAIN, 2, "claudeAgent", "claude-sonnet-4-6", "msg-ju2", "completed", -140, -139, -130),
    ]
    j_attempts = [
        _make_attempt("run-j1", THREAD_JUNIPER_MAIN, "claudeAgent", "claude-sonnet-4-6", "completed", -479, -461),
        _make_attempt("run-j2", THREAD_JUNIPER_MAIN, "claudeAgent", "claude-sonnet-4-6", "completed", -139, -130),
    ]
    j_msgs = [
        _conv_msg("msg-ju1", THREAD_JUNIPER_MAIN, "run-j1", "user", u1, -480),
        _conv_msg("msg-ja1", THREAD_JUNIPER_MAIN, "run-j1", "assistant", a1, -461),
        _conv_msg("msg-ju2", THREAD_JUNIPER_MAIN, "run-j2", "user", u2, -140),
        _conv_msg("msg-ja2", THREAD_JUNIPER_MAIN, "run-j2", "assistant", a2, -130),
    ]
    j_items = [
        _user_item("it-j1", "msg-ju1", THREAD_JUNIPER_MAIN, "run-j1", 0, u1, -480),
        {
            **_base_item("it-j2", THREAD_JUNIPER_MAIN, "run-j1", 1, "completed", "Thinking", -479, -475),
            "type": "reasoning",
            "text": (
                "Checking relative luminance of every light-mode accent against bright text, "
                "and inspecting marching-squares contour loops under 14 vertices in make-textures.py."
            ),
            "streaming": False,
        },
        {
            **_base_item("it-j3", THREAD_JUNIPER_MAIN, "run-j1", 2, "completed", "Search theme tokens", -475, -472, tool_surface="search", tool_icon="search"),
            "type": "file_search",
            "pattern": "me-text|messageForeground",
            "results": [
                {"fileName": "theme/colours.json", "line": 42, "preview": '"messageForeground": "me-text"'},
                {"fileName": "theme/palettes.json", "line": 14, "preview": '"accent": "cyan"'},
            ],
        },
        {
            **_base_item("it-j4", THREAD_JUNIPER_MAIN, "run-j1", 3, "completed", "Edited theme/textures/make-textures.py", -472, -467, tool_surface="files", tool_icon="file-edit"),
            "type": "file_change",
            "fileName": "theme/textures/make-textures.py",
            "additions": 18,
            "deletions": 6,
            "changes": [{"operation": "update", "path": "theme/textures/make-textures.py"}],
        },
        {
            **_base_item("it-j5", THREAD_JUNIPER_MAIN, "run-j1", 4, "completed", "Run unittest & selector check", -467, -462, tool_surface="shell", tool_icon="terminal"),
            "type": "command_execution",
            "input": "python3 -m unittest discover -s tests -v && python3 install.py --check",
            "output": "Ran 14 tests in 0.08s — OK\nAll 122 names found. The theme matches this version of the app.",
            "exitCode": 0,
        },
        _assistant_item("it-j6", "msg-ja1", THREAD_JUNIPER_MAIN, "run-j1", 5, a1, -462, -461),
        _user_item("it-j7", "msg-ju2", THREAD_JUNIPER_MAIN, "run-j2", 6, u2, -140),
        {
            **_base_item("it-j8", THREAD_JUNIPER_MAIN, "run-j2", 7, "completed", "Thinking", -139, -134),
            "type": "reasoning",
            "text": "Confirming work-log visibility exemptions for error, approval_request, and user_input_request items.",
            "streaming": False,
        },
        _assistant_item("it-j9", "msg-ja2", THREAD_JUNIPER_MAIN, "run-j2", 8, a2, -134, -130),
    ]
    register(
        THREAD_JUNIPER_MAIN, PROJECT_JUNIPER, "Contour map & contrast pass",
        "claudeAgent", "claude-sonnet-4-6", "main", "completed",
        j_runs, j_attempts, j_msgs, j_items, -900, -60,
    )

    # ── 2. Juniper (Messenger): Live typing state + softened stop button ──
    jl_u1 = "Draft a short release note for the automatic light/dark palette pairs."
    jl_runs = [
        _make_run("run-jl1", THREAD_JUNIPER_LIVE, 1, "claudeAgent", "claude-sonnet-4-6", "msg-jlu1", "running", -12, -11, None),
    ]
    jl_attempts = [
        _make_attempt("run-jl1", THREAD_JUNIPER_LIVE, "claudeAgent", "claude-sonnet-4-6", "running", -11, None),
    ]
    jl_msgs = [_conv_msg("msg-jlu1", THREAD_JUNIPER_LIVE, "run-jl1", "user", jl_u1, -12)]
    jl_items = [
        _user_item("it-jl1", "msg-jlu1", THREAD_JUNIPER_LIVE, "run-jl1", 0, jl_u1, -12),
        {
            **_base_item("it-jl2", THREAD_JUNIPER_LIVE, "run-jl1", 1, "running", "Inspecting palettes.json", -10, None, tool_surface="shell", tool_icon="terminal"),
            "type": "command_execution",
            "input": "python3 install.py --list-palettes",
            "output": "Solarized Dark <-> Solarized Light, Gruvbox, Tokyo Night, Catppuccin, Rosé Pine",
        },
    ]
    register(
        THREAD_JUNIPER_LIVE, PROJECT_JUNIPER, "Release note draft",
        "claudeAgent", "claude-sonnet-4-6", "main", "running",
        jl_runs, jl_attempts, jl_msgs, jl_items, -120, -2,
        active_run_id="run-jl1", activity_started_s=-11,
    )

    # ── 3. Juniper (Messenger): Error notice stays visible ──
    je_u1 = "Pull the latest palette swatches from the remote API."
    je_runs = [
        _make_run("run-je1", THREAD_JUNIPER_ERROR, 1, "claudeAgent", "claude-sonnet-4-6", "msg-jeu1", "failed", -300, -299, -295),
    ]
    je_attempts = [
        _make_attempt("run-je1", THREAD_JUNIPER_ERROR, "claudeAgent", "claude-sonnet-4-6", "failed", -299, -295),
    ]
    je_msgs = [_conv_msg("msg-jeu1", THREAD_JUNIPER_ERROR, "run-je1", "user", je_u1, -300)]
    je_items = [
        _user_item("it-je1", "msg-jeu1", THREAD_JUNIPER_ERROR, "run-je1", 0, je_u1, -300),
        {
            **_base_item("it-je2", THREAD_JUNIPER_ERROR, "run-je1", 1, "failed", "Usage limit reached", -299, -295),
            "type": "error",
            "failure": {
                "class": "usage_limit",
                "message": "Rate limit reached on this account — resets in 18 minutes.",
                "code": "rate_limit_exceeded",
                "retryable": True,
                "resetAt": iso(1080),
            },
        },
    ]
    register(
        THREAD_JUNIPER_ERROR, PROJECT_JUNIPER, "Palette sync check",
        "claudeAgent", "claude-sonnet-4-6", "main", "failed",
        je_runs, je_attempts, je_msgs, je_items, -7200, -3600,
        last_error="Rate limit reached on this account",
    )

    # ── 4. parley (Default Chat): Developer chat with step cards, diffs & divider ──
    pu1 = "Wire up `--auto` so paired palettes emit light and dark variants into a single theme file."
    pa1 = (
        "Added `--auto` pairing across all five light/dark families — **Solarized**, **Gruvbox**, "
        "**Tokyo Night**, **Catppuccin**, and **Rosé Pine**.\n\n"
        "- `:root` carries the light variant tokens and `:root.dark` overrides `--palette-*` dynamically.\n"
        "- `install.py --check` validates every selector across both variants in one pass."
    )
    pu2 = "Great — also add custom wallpaper support with a scrim so text stays readable."
    pa2 = (
        "Done! Pass `--wallpaper ~/Pictures/bg.jpg` (and optional `--wallpaper-opacity 0.25`). "
        "The image is copied alongside a new `… · Wallpaper` theme and tinted through T3 Code's "
        "native `var(--theme-background-image)`."
    )

    p_runs = [
        _make_run("run-p1", THREAD_PARLEY_DEV, 1, "antigravity-work", "gemini-3-pro", "msg-pu1", "completed", -620, -619, -598),
        _make_run("run-p2", THREAD_PARLEY_DEV, 2, "antigravity-work", "gemini-3-pro", "msg-pu2", "completed", -260, -259, -245),
    ]
    p_attempts = [
        _make_attempt("run-p1", THREAD_PARLEY_DEV, "antigravity-work", "gemini-3-pro", "completed", -619, -598),
        _make_attempt("run-p2", THREAD_PARLEY_DEV, "antigravity-work", "gemini-3-pro", "completed", -259, -245),
    ]
    p_msgs = [
        _conv_msg("msg-pu1", THREAD_PARLEY_DEV, "run-p1", "user", pu1, -620),
        _conv_msg("msg-pa1", THREAD_PARLEY_DEV, "run-p1", "assistant", pa1, -598),
        _conv_msg("msg-pu2", THREAD_PARLEY_DEV, "run-p2", "user", pu2, -260),
        _conv_msg("msg-pa2", THREAD_PARLEY_DEV, "run-p2", "assistant", pa2, -245),
    ]
    p_items = [
        _user_item("it-p1", "msg-pu1", THREAD_PARLEY_DEV, "run-p1", 0, pu1, -620),
        {
            **_base_item("it-p2", THREAD_PARLEY_DEV, "run-p1", 1, "completed", "Edited theme/palettes.json", -618, -612, tool_surface="files", tool_icon="file-edit"),
            "type": "file_change",
            "fileName": "theme/palettes.json",
            "additions": 68,
            "deletions": 4,
            "changes": [{"operation": "update", "path": "theme/palettes.json"}],
        },
        {
            **_base_item("it-p3", THREAD_PARLEY_DEV, "run-p1", 2, "completed", "Edited install.py", -612, -604, tool_surface="files", tool_icon="file-edit"),
            "type": "file_change",
            "fileName": "install.py",
            "additions": 42,
            "deletions": 11,
            "changes": [{"operation": "update", "path": "install.py"}],
        },
        {
            **_base_item("it-p4", THREAD_PARLEY_DEV, "run-p1", 3, "completed", "Run test suite", -604, -599, tool_surface="shell", tool_icon="terminal"),
            "type": "command_execution",
            "input": "python3 -m unittest discover -s tests -v",
            "output": "Ran 14 tests in 0.06s\n\nOK",
            "exitCode": 0,
        },
        _assistant_item("it-p5", "msg-pa1", THREAD_PARLEY_DEV, "run-p1", 4, pa1, -599, -598),
        _user_item("it-p6", "msg-pu2", THREAD_PARLEY_DEV, "run-p2", 5, pu2, -260),
        {
            **_base_item("it-p7", THREAD_PARLEY_DEV, "run-p2", 6, "completed", "Edited theme/theme.css", -258, -248, tool_surface="files", tool_icon="file-edit"),
            "type": "file_change",
            "fileName": "theme/theme.css",
            "additions": 24,
            "deletions": 2,
            "changes": [{"operation": "update", "path": "theme/theme.css"}],
        },
        _assistant_item("it-p8", "msg-pa2", THREAD_PARLEY_DEV, "run-p2", 7, pa2, -248, -245),
    ]
    register(
        THREAD_PARLEY_DEV, PROJECT_PARLEY, "Auto light/dark palette pairs",
        "antigravity-work", "gemini-3-pro", "feat/auto-pairs", "completed",
        p_runs, p_attempts, p_msgs, p_items, -3600, -245,
    )

    # ── 5. Home Lab (Extra sidebar thread with Codex badge) ──
    hu1 = "Check Caddy TLS renewal logs on the reverse proxy."
    ha1 = "All certificates renewed cleanly on schedule — next renewal in 58 days."
    h_runs = [
        _make_run("run-h1", THREAD_HOMELAB_DNS, 1, "codex", "gpt-5.4", "msg-hu1", "completed", -5400, -5399, -5390),
    ]
    h_attempts = [
        _make_attempt("run-h1", THREAD_HOMELAB_DNS, "codex", "gpt-5.4", "completed", -5399, -5390),
    ]
    h_msgs = [
        _conv_msg("msg-hu1", THREAD_HOMELAB_DNS, "run-h1", "user", hu1, -5400),
        _conv_msg("msg-ha1", THREAD_HOMELAB_DNS, "run-h1", "assistant", ha1, -5390),
    ]
    h_items = [
        _user_item("it-h1", "msg-hu1", THREAD_HOMELAB_DNS, "run-h1", 0, hu1, -5400),
        _assistant_item("it-h2", "msg-ha1", THREAD_HOMELAB_DNS, "run-h1", 1, ha1, -5391, -5390),
    ]
    register(
        THREAD_HOMELAB_DNS, PROJECT_HOMELAB, "Caddy TLS renewal check",
        "codex", "gpt-5.4", "main", "completed",
        h_runs, h_attempts, h_msgs, h_items, -7200, -1800,
    )

    return shells, projections
