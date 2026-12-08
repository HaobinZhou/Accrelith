"""Versioned, locally authorized working standards and their content-addressed assets."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
from contextlib import closing, contextmanager
from pathlib import Path

from .human_actions import normalize_authorization
from .registry import default_directory
from .store import FreezeError, atomic_write, file_lock, now, ordinary_file, require_text

KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")
KINDS = {"rule", "preference", "checklist", "protocol", "template", "tool"}
LEVELS = {"required", "default", "advisory"}
MISSING_DRAFT = "工作稿缺失或待同步，已暂停匹配"
CURRENT = """
SELECT r.* FROM revisions r JOIN (
    SELECT id, MAX(version) AS version FROM revisions WHERE state != 'proposed' GROUP BY id
) effective USING(id,version) WHERE r.state='active'
"""
AVAILABLE = "SELECT r.* FROM available_standards r WHERE 1=1"
PENDING = """
SELECT r.* FROM revisions r WHERE state='proposed' AND version=(
    SELECT MAX(version) FROM revisions WHERE id=r.id)
"""


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def key(value):
    if not isinstance(value, str) or not KEY.fullmatch(value):
        raise FreezeError(
            "Expected a stable identifier of up to 80 letters, digits, dots, dashes or underscores"
        )
    return value


def fields(value, allowed, required=()):
    if not isinstance(value, dict) or set(value) - set(allowed) or set(required) - set(value):
        raise FreezeError("Unexpected or missing fields; supported fields: " + ", ".join(sorted(allowed)))


def labels(value):
    if not isinstance(value, list) or len(value) > 100:
        raise FreezeError("Expected a short list of names")
    return sorted({require_text(v, "name", 300).casefold() for v in value})


def normalize(body):
    fields(
        body,
        {
            "title",
            "requirement",
            "kind",
            "strength",
            "when",
            "setting",
            "refs",
            "assets",
            "category",
            "required_check",
        },
        {"title", "requirement"},
    )
    result = {k: require_text(body[k], k, limit) for k, limit in (("title", 240), ("requirement", 4000))}
    result.update(kind=body.get("kind", "rule"), strength=body.get("strength", "default"))
    if not all(isinstance(result[k], str) for k in ("kind", "strength")) or (
        result["kind"] not in KINDS or result["strength"] not in LEVELS
    ):
        raise FreezeError("Unknown standard kind or strength")
    when = body.get("when", {})
    fields(when, {"domain", "methods", "project", "workspace", "kinds", "all_fields"})
    scope = {}
    if "domain" in when:
        if when["domain"] not in ("research", "general"):
            raise FreezeError("Domain must be research or general")
        scope["domain"] = when["domain"]
    for k in ("project", "workspace"):
        if k in when:
            path = Path(require_text(when[k], k, 4096)).expanduser()
            if not path.is_absolute():
                raise FreezeError(k + " must be an absolute path")
            scope[k] = str(path.resolve())
    for k in ("methods", "kinds"):
        if k in when:
            scope[k] = labels(when[k])
    if "all_fields" in when:
        groups = when["all_fields"]
        if not isinstance(groups, list) or not groups or len(groups) > 64:
            raise FreezeError("all_fields requires groups of equivalent output field names")
        scope["all_fields"] = sorted([labels(group) for group in groups])
        if not all(scope["all_fields"]):
            raise FreezeError("Empty field group")
    result["when"] = scope
    if "setting" in body:
        fields(body["setting"], {"name", "value"}, {"name", "value"})
        result["setting"] = {k: require_text(v, k, 500) for k, v in body["setting"].items()}
    if "refs" in body:
        if not isinstance(body["refs"], list):
            raise FreezeError("refs must be a list of existing record references")
        result["refs"] = sorted({require_text(v, "reference", 1000) for v in body["refs"]})
    assets = body.get("assets", {})
    if not isinstance(assets, dict) or len(assets) > 25:
        raise FreezeError("Expected a mapping of named assets")
    result["assets"] = {}
    for name, spec in assets.items():
        key(name)
        fields(spec, {"source", "sha256", "type", "usage"}, {"source", "sha256", "type", "usage"})
        if spec["type"] not in ("python", "file") or not re.fullmatch("[0-9a-f]{64}", str(spec["sha256"])):
            raise FreezeError("Each asset needs its type and exact SHA-256")
        result["assets"][name] = {k: require_text(v, k, 2000) for k, v in spec.items()}
    if "category" in body:
        from .standard_vault import subject_parts

        result["category"] = "/".join(subject_parts(require_text(body["category"], "领域", 240)))
    if "required_check" in body:
        asset = body["required_check"]
        if asset is not None and (
            key(asset) not in result["assets"] or result["assets"][asset]["type"] != "python"
        ):
            raise FreezeError("强制核查需要明确指定已固定版本的可执行核查工具")
        result["required_check"] = asset
    return result


def execution(identifier, body):
    asset = body.get("required_check")
    if "required_check" not in body and identifier == "SCI-001":
        # The originally confirmed pilot explicitly requires its registered numerical check.
        original = body.get("assets", {}).get("check", {})
        if (
            original.get("sha256") == "3fec70f0e5debfac868a19f01ac1205ae3f9651812f74cd9e0148bc93b41ece2"
            and "按已登记工具的接口接入结果与原始估计" in body["requirement"]
        ):
            asset = "check"
    return {"mode": "required_check", "asset": asset} if asset else {"mode": "text"}


class Standards:
    def __init__(self, directory=None, *, vault=None):
        from .standard_vault import Vault

        checkout = Path(__file__).resolve().parents[2]
        base = checkout if (checkout / "skills/accrelith").is_dir() else default_directory()
        isolated = (
            directory
            or os.environ.get("ACCRELITH_STANDARDS_DIR")
            or os.environ.get("OPPEN_COUNCIL_STANDARDS_DIR")
        )
        self.directory = Path(isolated or base / "Standards").expanduser().absolute()
        self.path = self.directory / "registry.sqlite3"
        config = self.directory / "vault.local.json"
        self.configured = bool(vault or config.is_file())
        settings = json.loads(ordinary_file(config, 32 * 1024)) if config.is_file() else {}
        self.review_host = settings.get("publish_reviews", False)
        if vault is None and settings:
            vault = settings["vault"]
        self.vault = Vault((Path(vault) if vault else self.directory / "markdown") / "Standards")
        self.isolated = bool(isolated)

    def _catalog(self):
        if self.configured and not self.vault.root.is_dir():
            raise FreezeError("Configured Standards folder is unavailable; check vault sync")
        if not self.configured and not self.isolated and self.path.exists():
            raise FreezeError("Bind the existing registry using standards migrate-vault before use")
        return self.vault.records()

    @contextmanager
    def _indexed_catalog(self):
        from .standard_index import indexed

        rows, issues, witnesses = self._catalog()
        duplicates = set()
        drafts = self.vault.draft_files(duplicates=duplicates)
        effective = {r["id"]: r for r in rows if r["state"] != "proposed"}
        issues.extend(
            (i, effective.get(i, {}).get("when", {}), "有重复工作稿，请核对同步文件") for i in duplicates
        )
        issues.extend(
            (identifier, row["when"], MISSING_DRAFT)
            for identifier, row in effective.items()
            if row["state"] == "active" and identifier not in drafts
        )
        with closing(indexed(self.path, str(self.vault.root), rows, issues, witnesses)) as db:
            yield rows, db

    @contextmanager
    def connect(self, *, bundled=False):
        from .standard_index import include_bundled

        with self._indexed_catalog() as (_, db):
            if bundled:
                include_bundled(db)
            yield db

    def chains(self):
        with self._indexed_catalog() as (rows, db):
            history = {}
            for row in rows:
                history.setdefault(row["id"], []).append(row)
            issues = {}
            for r in db.execute("SELECT DISTINCT id,reason FROM issues ORDER BY id,reason"):
                issues[r["id"]] = " / ".join(filter(None, [issues.get(r["id"]), r["reason"]]))
            return history, issues

    def list(self, query="", *, history=None, proposed=False, bundled=False):
        if history is not None:
            return self._chain(key(history), allow_missing_draft=True)
        with self.connect(bundled=bundled and not proposed) as db:
            command = PENDING if proposed else AVAILABLE if bundled else CURRENT
            db.create_function("fold", 1, str.casefold)
            hits = db.execute(
                command + " AND instr(fold(r.id || r.body),?) AND NOT EXISTS "
                "(SELECT 1 FROM issues i WHERE i.id=r.id) ORDER BY r.id",
                (query.casefold(),),
            )
            return [{**dict(row), "body": json.loads(row["body"])} for row in hits]

    def _chain(self, identifier, catalog=None, *, allow_missing_draft=False):
        chains, issues = self.chains() if catalog is None else catalog
        if identifier in issues and not (allow_missing_draft and issues[identifier] == MISSING_DRAFT):
            raise FreezeError(f"{identifier}: {issues[identifier]}")
        return chains.get(identifier, [])

    @contextmanager
    def writing(self):
        if not self.configured and not self.isolated:
            raise FreezeError("Choose a Council vault before saving standards")
        if self.directory.is_symlink():
            raise FreezeError("Standards cache directory must be local")
        self.directory.mkdir(parents=True, exist_ok=True)
        with file_lock(self.directory / ".vault-write.lock"):
            yield

    def _pin_assets(self, body, base):
        for name, spec in body["assets"].items():
            digest = spec["sha256"]
            if self.vault.asset_path(digest).exists():
                self.vault.asset(digest)
            else:
                data = ordinary_file(Path(base) / spec["source"], 4 * 1024 * 1024)
                if data is None:
                    raise FreezeError("Pinned asset source missing: " + spec["source"])
                self.vault.pin(digest, data, f"{body['title']} · {name} 工具")

    def _save(self, identifier, chain, state, body, raw, authority, request_id, fingerprint, target=None,
              proposal_review=None):
        previous = chain[-1] if chain else None
        version = previous["version"] + 1 if previous else 1
        event = {
            "id": identifier,
            "version": version,
            "state": state,
            "created": now(),
            "authority": authority,
            "parent": previous["revision_sha256"] if previous else None,
            "merged_into": target,
            "request_id": request_id,
            "request_fingerprint": fingerprint,
            "content_sha256": sha(raw),
            "when": body["when"],
        }
        if proposal_review is not None:
            event["proposal_review"] = proposal_review
        revision = self.vault.publish(event, raw)
        return {
            "id": identifier,
            "version": version,
            "state": state,
            "changed": True,
            "content_sha256": event["content_sha256"],
            "revision_sha256": revision,
        }

    def change(self, request, *, base):
        from .evidence_contracts import layer
        from .standard_catalog import move
        from .standard_human_note import enabled, write_note
        from .standard_properties import render
        from .standard_vault import RETIRED

        fields(
            request,
            {
                "id",
                "expected",
                "action",
                "request_id",
                "body",
                "authorization",
                "into",
                "into_version",
                "update",
                "proposal_review",
            },
            {"id", "expected", "action", "request_id"},
        )
        identifier, expected, action = key(request["id"]), request["expected"], request["action"]
        if (
            type(expected) is not int
            or expected < 0
            or action not in ("propose", "adopt", "retire", "merge", "maintain-tool")
        ):
            raise FreezeError("Invalid operation or expected revision")
        request_id = require_text(request["request_id"], "request_id", 300)
        authority = normalize_authorization(request.get("authorization"), "user")
        if (authority is None) != (action in {"propose", "maintain-tool"}):
            raise FreezeError(
                "Binding changes require the actual human instruction; AI suggestions use propose"
            )
        if set(request) & {"into", "into_version"} != (
            {"into", "into_version"} if action == "merge" else set()
        ):
            raise FreezeError("A merge requires the reviewed destination ID and version")
        if ("update" in request) != (action == "maintain-tool") or (
            action == "maintain-tool" and "body" in request
        ):
            raise FreezeError("Technical maintenance accepts only a replacement tool and its test evidence")
        fingerprint = sha(encode(request).encode())
        with self.writing():
            stored = ordinary_file(self.vault.receipt(request_id), 64000)
            if stored:
                record = json.loads(stored)
                if record["fingerprint"] != fingerprint:
                    raise FreezeError("Request ID already used for another change")
                receipt = record["receipt"]
                if not any(
                    r["version"] == receipt["version"] and r["state"] == receipt["state"]
                    for r in self._chain(receipt["id"], allow_missing_draft=True)
                ):
                    raise FreezeError(
                        "Request receipt has arrived before its confirmed Markdown; wait for sync"
                    )
                return receipt
            chain = self._chain(identifier, allow_missing_draft=True)
            latest = chain[-1] if chain else None
            version = latest["version"] if latest else 0
            # Recover a published event after interruption before its convenience receipt was written.
            replay = next((r for r in chain if r["request_id"] == request_id), None)
            if replay:
                if replay["request_fingerprint"] != fingerprint:
                    raise FreezeError("Request ID already used for another change")
                result = {
                    k: replay[k] for k in ("id", "version", "state", "content_sha256", "revision_sha256")
                }
                if replay == latest and replay["state"] in {"active", "proposed"}:
                    body = replay["body"]
                    draft = self.vault.draft(identifier, body["title"], body=body)
                    if not draft.exists():
                        draft.parent.mkdir(parents=True, exist_ok=True)
                        atomic_write(
                            draft,
                            write_note(self.vault, identifier, body, base_digest=replay["content_sha256"]),
                        )
                return self.vault.remember(request_id, fingerprint, {**result, "changed": True})
            if (
                latest
                and latest["state"] == "active"
                and action in {"propose", "adopt", "maintain-tool"}
                and not self.vault.draft(identifier).exists()
            ):
                raise FreezeError(MISSING_DRAFT)
            if expected != version:
                raise FreezeError(f"Revision changed; expected {expected}, current {version}")
            state = {"propose": "proposed", "adopt": "active", "maintain-tool": "active",
                     "retire": "retired", "merge": "merged"}[action]
            if action in {"merge", "retire"} and (not latest or "body" in request):
                raise FreezeError("Retirement and merge reference an existing revision")
            if "body" not in request and not latest:
                raise FreezeError("A new standard requires content")
            body = normalize(request["body"]) if "body" in request else latest["body"]
            proposal_review = None
            current = next((r for r in reversed(chain) if r["state"] != "proposed"), None)
            global_scope = layer(body["when"]) < 3 or (current and layer(current["when"]) < 3)
            if action == "propose" and global_scope:
                evidence = request.get("proposal_review")
                if not isinstance(evidence, dict):
                    raise FreezeError("Global proposals require proposal_review with gap and impact")
                fields(evidence, {"gap", "impact"}, {"gap", "impact"})
                proposal_review = {k: require_text(evidence[k], k, 2000) for k in ("gap", "impact")}
            elif "proposal_review" in request:
                raise FreezeError("proposal_review applies only to global proposals")
            if action == "maintain-tool":
                update = request["update"]
                fields(update, {"asset", "source", "sha256", "tests", "verification"},
                       {"asset", "source", "sha256", "tests", "verification"})
                old = body["assets"].get(update["asset"])
                working, working_body, _ = self.vault.working(identifier)
                if (latest["state"] != "active" or not old or old["type"] != "python" or
                        working_body != body or not enabled(working, True)):
                    raise FreezeError("Maintain an existing active Python check with no pending changes")
                tests = ordinary_file(Path(base) / update["tests"], 4 * 1024 * 1024)
                if not tests:
                    raise FreezeError("Identify the actual regression test evidence for the tool change")
                authority = {"source": "tool_maintenance", "by": "codex",
                             "verification": require_text(update["verification"], "regression verification"),
                             "tests_sha256": sha(tests)}
                self.vault.pin(authority["tests_sha256"], tests, f"{body['title']} · 工具回归验证")
                body = copy.deepcopy(body)
                required = execution(identifier, body)
                body["assets"][update["asset"]].update(source=update["source"], sha256=update["sha256"])
                if execution(identifier, body) != required:
                    body["required_check"] = required["asset"]
                body = normalize(body)
            target = None
            if action == "merge":
                dest = key(request["into"])
                current = next((r for r in self.list() if r["id"] == dest), None)
                if (
                    dest == identifier
                    or not current
                    or type(request["into_version"]) is not int
                    or current["version"] != request["into_version"]
                ):
                    raise FreezeError("Merge destination must be a distinct, current active revision")
                target = {"id": dest, "version": current["version"]}
            duplicates = self.list() if action in {"adopt", "propose"} else []
            if action == "propose":
                duplicates += self.list(proposed=True)
            for row in duplicates:
                if row["body"] == body:
                    if latest and row["id"] != identifier:
                        raise FreezeError("Same content exists under another ID; review a merge")
                    if not latest or action == "propose" or latest["state"] == "active":
                        result = {k: row[k] for k in ("id", "version", "state")}
                        return self.vault.remember(request_id, fingerprint, {**result, "changed": False})
            if latest and (latest["state"], latest["body"], latest["merged_into"]) == (state, body, target):
                result = {"id": identifier, "version": version, "state": state, "changed": False}
            else:
                self._pin_assets(body, base)
                raw = (
                    render(body, identifier)
                    if "body" in request or action == "maintain-tool"
                    else self.vault.snapshot(identifier, latest["content_sha256"]).read_bytes()
                )
                draft = self.vault.draft(identifier, body["title"], body=body)
                old = ordinary_file(draft, 2 * 1024 * 1024)
                previous_enabled = latest is not None and latest["state"] in {"active", "proposed"}
                result = self._save(
                    identifier, chain, state, body, raw, authority, request_id, fingerprint,
                    target, proposal_review,
                )
                if state in {"active", "proposed"} and (
                    old is None
                    or (
                        latest
                        and self.vault.working(identifier)[1] == latest["body"]
                        and enabled(old, previous_enabled) == previous_enabled
                    )
                ):
                    draft.parent.mkdir(parents=True, exist_ok=True)
                    atomic_write(
                        draft,
                        write_note(
                            self.vault,
                            identifier,
                            body,
                            base_digest=result["content_sha256"],
                            extra=self.vault.working(identifier)[2] if old else None,
                        ),
                    )
                retired_directory = self.vault.technical(RETIRED)
                category = self.vault.category(identifier, body)
                if state == "active" and draft.is_relative_to(retired_directory):
                    move(
                        draft,
                        self.vault.placement(category, body["title"], identifier, level=layer(body["when"])),
                    )
                elif (
                    state in {"retired", "merged"}
                    and old is not None
                    and not draft.is_relative_to(retired_directory)
                ):
                    existing, working_body, extra = self.vault.working(identifier)
                    if existing == old:
                        atomic_write(
                            draft, write_note(self.vault, identifier, working_body, active=False, extra=extra)
                        )
                    move(draft, retired_directory / category / draft.name, vault=self.vault)
            return self.vault.remember(request_id, fingerprint, result)

    def preview(self, identifier, *, catalog=None):
        from .standard_human_note import enabled
        from .standard_vault import describe

        chain = self._chain(key(identifier), catalog)
        head = chain[-1]["revision_sha256"] if chain else None
        current = next((r for r in reversed(chain) if r["state"] != "proposed"), None)
        stored, body, _ = self.vault.working(identifier)
        raw = self.vault.draft_contents(identifier)
        snapshot = self.vault.snapshot(identifier, current["content_sha256"]) if current else None
        was_active = bool(current and current["state"] == "active")
        requested = enabled(stored, was_active if current else True)
        same = current and current["body"] == body
        digest = current["content_sha256"] if same else sha(raw)
        token = sha(encode([identifier, sha(stored), digest, head]).encode())
        return {
            "id": identifier,
            "token": token,
            "draft_sha256": digest,
            "draft": body,
            "proposal_review": (
                chain[-1].get("proposal_review") if chain and chain[-1]["state"] == "proposed"
                and chain[-1]["body"] == body else None
            ),
            "editor_sha256": sha(stored),
            "current": current,
            "scope": describe(body["when"]),
            "next_version": chain[-1]["version"] + 1 if chain else 1,
            "draft_path": self.vault.draft(identifier).relative_to(self.vault.root.parent).as_posix(),
            "snapshot": snapshot.relative_to(self.vault.root.parent).as_posix() if snapshot else None,
            "enabled": requested,
            "category": self.vault.category(identifier, body),
            "confirmed_category": self.vault.category(identifier, current["body"]) if current else None,
            "modified": not same or requested != was_active,
        }

    def confirm(self, identifier, token, *, via="在 Obsidian 审阅页勾选确认眼前这一版"):
        with self.writing():
            preview = self.preview(identifier)
            if preview["token"] != token:
                raise FreezeError("草稿或已确认版本已改变，请重新查看差异后确认")
            from .evidence_contracts import layer
            from .standard_catalog import move
            from .standard_human_note import write_note
            from .standard_vault import RETIRED

            current = preview["current"]
            if current and current["state"] == "merged":
                raise FreezeError("此规范已合并，请审阅目标规范")
            if not current and not preview["enabled"]:
                raise FreezeError("工作稿尚未启用")
            if not preview["modified"]:
                return {"id": identifier, "version": preview["current"]["version"], "changed": False}
            raw = (
                self.vault.snapshot(identifier, current["content_sha256"]).read_bytes()
                if current and current["body"] == preview["draft"]
                else self.vault.draft_contents(identifier)
            )
            chain = self._chain(identifier)
            if sha(raw) != preview["draft_sha256"] or self.preview(identifier)["token"] != token:
                raise FreezeError("草稿或生效版本在预览后发生变化")
            self._pin_assets(preview["draft"], self.vault.root)
            authority = {
                "source": "obsidian",
                "instruction": via,
                "review_token": token,
            }
            body = preview["draft"]
            active = preview["enabled"]
            source = self.vault.draft(identifier)
            category = self.vault.category(identifier, body)
            target = (
                self.vault.placement(category, body["title"], identifier, level=layer(body["when"]))
                if active
                else self.vault.technical(RETIRED) / category / source.name
            )
            if target != source and target.exists():
                raise FreezeError("目标规范文件名已存在，请核对")
            result = self._save(
                identifier,
                chain,
                "active" if active else "retired",
                body,
                raw,
                authority,
                "obsidian-" + token,
                token,
            )
            stored, _, extra = self.vault.working(identifier)
            if sha(stored) == preview["editor_sha256"]:
                atomic_write(
                    source,
                    write_note(
                        self.vault,
                        identifier,
                        body,
                        active=active,
                        base_digest=result["content_sha256"],
                        extra=extra,
                    ),
                )
                move(source, target, vault=self.vault)
            return result

    def asset(self, identifier, version, name, *, pin=None):
        chain = self._chain(key(identifier), allow_missing_draft=not pin)
        row = next((r for r in chain if r["version"] == version and r["state"] == "active"), None)
        if not row:
            raise FreezeError("A pinned, human-adopted standard revision is required")
        if pin:
            current = next((r for r in reversed(chain) if r["state"] != "proposed"), None)
            if pin != row["revision_sha256"] or current != row:
                raise FreezeError("Resolved revision changed. Resolve the output again before delivery.")
        spec = row["body"]["assets"].get(name)
        if not spec:
            raise FreezeError("Pinned asset unavailable")
        return spec, self.vault.asset(spec["sha256"])
