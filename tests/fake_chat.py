"""Builds made-up chats in the shape Claude Code writes them, inside a temporary home folder."""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "save_chat.py")
REAL_TEMPLATE = os.path.join(ROOT, "templates", "notes.md")
STUB_TEMPLATE = "# Notes\nWhat this chat is about.\n\n## Choices\n\n## Open\n"

SID = "aaaaaaaa-1111-4111-8111-111111111111"
SID2 = "bbbbbbbb-2222-4222-8222-222222222222"


class Transcript:
    """Entries of one chat file. `ago` is minutes before now."""

    def __init__(self, sid=SID, prefix="1"):
        self.sid, self.prefix, self.entries, self.count = sid, prefix, [], 0

    def add(self, ago, body, stamp=True):
        self.count += 1
        when = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=ago)
        entry = dict(body)
        if stamp:
            entry["uuid"] = "%s0000000-0000-4000-8000-%012d" % (self.prefix, self.count)
            entry["timestamp"] = when.strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (when.microsecond // 1000)
        self.entries.append(entry)
        return entry

    def user(self, ago, text, **more):
        return self.add(ago, dict({"type": "user", "message": {"role": "user", "content": text}}, **more))

    def reply(self, ago, text, tokens=1000, blocks=None):
        usage = {"input_tokens": tokens, "output_tokens": 0}
        content = blocks or [{"type": "text", "text": text}]
        return self.add(ago, {"type": "assistant", "message": {
            "role": "assistant", "id": "msg_%s_%d" % (self.prefix, self.count), "content": content, "usage": usage}})

    def queued(self, ago, text):
        self.add(ago, {"type": "queue-operation", "operation": "enqueue", "content": text})
        self.add(ago - 0.05, {"type": "attachment", "attachment": {"type": "queued_command", "prompt": text}})

    def question(self, ago, question, answer):
        self.reply(ago, "", blocks=[{"type": "tool_use", "id": "toolu_q", "name": "AskUserQuestion", "input": {
            "questions": [{"question": question, "options": [{"label": "red"}, {"label": "blue"}]}]}}])
        self.user(ago - 0.1, [{"type": "tool_result", "tool_use_id": "toolu_q", "content": answer}])

    def declined(self, ago, said):
        self.user(ago, [{"type": "tool_result", "tool_use_id": "toolu_x", "is_error": True,
                         "content": "The tool use was rejected. To tell you how to proceed, the user said:\n" + said}])

    def compact(self, ago, old_order=False):
        """A compact_boundary line. Default: the key order of Claude Code 2.1.358 (timestamp, uuid, then level).
        old_order=True: the older order (level, compactMetadata, then uuid, timestamp)."""
        meta = {"trigger": "manual", "preTokens": 5,
                "preservedSegment": {"headUuid": "eeee0000-0000-4000-8000-000000000001",
                                     "anchorUuid": "eeee0000-0000-4000-8000-000000000002",
                                     "tailUuid": "eeee0000-0000-4000-8000-000000000003"},
                "preservedMessages": {"uuids": ["eeee0000-0000-4000-8000-000000000004"],
                                      "allUuids": ["eeee0000-0000-4000-8000-000000000005"]},
                "nested": {"uuid": "eeee0000-0000-4000-8000-000000000006",
                           "timestamp": "2001-01-01T00:00:00.000Z"}}
        if old_order:
            body = {"type": "system", "subtype": "compact_boundary", "level": "info", "compactMetadata": meta}
        else:
            body = {"parentUuid": None, "logicalParentUuid": None, "isSidechain": False, "type": "system",
                    "subtype": "compact_boundary", "content": "Conversation compacted", "isMeta": False,
                    "level": "info", "compactMetadata": meta}
        entry = self.add(ago, body)
        if not old_order:  # move the stamped keys to where the real file has them: before level
            uid, ts = entry.pop("uuid"), entry.pop("timestamp")
            ordered = {}
            for k, v in body.items():
                if k == "level":
                    ordered["timestamp"], ordered["uuid"] = ts, uid
                ordered[k] = v
            self.entries[-1] = ordered
        self.user(ago - 0.01, "This session is being continued from a summary.", isCompactSummary=True)

    def text(self):
        return "".join(json.dumps(e, separators=(",", ":")) + "\n" for e in self.entries)


class Case(unittest.TestCase):
    """A temporary home, project and copy of the tool. Nothing outside them is touched."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="savechat-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "home")
        self.project = os.path.join(self.tmp, "my project")
        self.config = os.path.join(self.home, ".claude")
        self.tool = os.path.join(self.tmp, "skill")
        os.makedirs(self.project)
        os.makedirs(os.path.join(self.tool, "scripts"))
        os.makedirs(os.path.join(self.tool, "templates"))
        shutil.copy(SCRIPT, os.path.join(self.tool, "scripts"))
        self.template = os.path.join(self.tool, "templates", "notes.md")
        self.write(self.template, STUB_TEMPLATE)

    def write(self, path, text, mode="w"):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, mode, encoding="utf-8") as f:
            f.write(text)

    def read(self, *parts):
        with open(os.path.join(*parts), encoding="utf-8") as f:
            return f.read()

    def folder(self, number=1):
        return os.path.join(self.project, ".save-chat", "%03d" % number)

    def chat_path(self, sid=SID, config=None, project=None):
        name = re.sub(r"[^A-Za-z0-9]", "-", project or self.project)
        return os.path.join(config or self.config, "projects", name, sid + ".jsonl")

    def put(self, transcript, **where):
        path = self.chat_path(transcript.sid, **where)
        self.write(path, transcript.text())
        return path

    def run_tool(self, *args, env=None, code=0, cwd=None):
        base = {"PATH": os.environ.get("PATH", ""), "HOME": self.home, "TZ": "Etc/GMT-5",
                "PYTHONDONTWRITEBYTECODE": "1", "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CEILING_DIRECTORIES": os.path.dirname(self.tmp)}
        base.update(env or {})
        r = subprocess.run([sys.executable, os.path.join(self.tool, "scripts", "save_chat.py")] + list(args),
                           cwd=cwd or self.project, env=base, capture_output=True, text=True, timeout=60)
        r.all = r.stdout + r.stderr
        self.assertEqual(r.returncode, code, "%s -> %d\n%s" % (args, r.returncode, r.all))
        return r

    def plain(self):
        t = Transcript()
        t.user(5, "Please build a birdhouse with a green roof.")
        t.reply(4, "I will build it. The roof will be green.", tokens=2000)
        t.user(3, "yes, go ahead")
        t.reply(2, "Done in 2 steps.", tokens=3000)
        return t

    def notes(self, number=1):
        return os.path.join(self.folder(number), "notes.md")

    def checked(self, number=1):
        """The files the two helpers leave behind."""
        for name in ("census.md", "questions.md", "key.md", "test.md"):
            self.write(os.path.join(self.folder(number), name), "made up\n")

    def score(self, number=1, line=None, text="first 8/10, re-test 10/10"):
        """The helpers' files, then the score as the chat logs it. `line`: typed into the notes by hand instead."""
        self.checked(number)
        if line:
            self.write(self.notes(number), "\n" + line + "\n", "a")
            return
        sid = json.loads(self.read(self.folder(number), "save.json"))["session"]
        self.run_tool("gate", "--save", str(number), "--session", sid or SID, "--score", text)
