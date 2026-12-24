import json
import os
import shutil
import subprocess

from fake_chat import SID, SID2, Case, Transcript


class HalfDone(Case):
    """A save that was stopped halfway is finished later, after a compact."""

    def before(self):
        t = Transcript()
        t.user(9, "before the compact: use oak wood")
        t.reply(8.5, "Oak it is.")
        self.put(t)
        return t

    def after(self, t):
        t.compact(7)
        t.user(5, "after the compact: add a perch")
        t.reply(4, "Perch added.")
        self.put(t)

    def both_saved(self):
        words = self.read(self.folder(), "words.md")
        self.assertIn("before the compact: use oak wood", words)
        self.assertIn("after the compact: add a perch", words)
        self.assertIn("Oak it is.", self.read(self.folder(), "replies.md"))

    def test_second_pack_after_a_compact_keeps_the_earlier_words(self):
        t = self.before()
        self.run_tool("start", "--session", SID)
        self.run_tool("pack", "--session", SID)
        self.after(t)
        self.run_tool("pack", "--session", SID)
        self.both_saved()

    def test_compact_between_start_and_pack(self):
        t = self.before()
        self.run_tool("start", "--session", SID)
        self.after(t)
        self.run_tool("pack", "--session", SID)
        self.both_saved()

    def test_since_can_widen_but_never_narrow(self):
        t = self.before()
        self.after(t)
        self.run_tool("start", "--session", SID)
        self.run_tool("pack", "--session", SID)
        self.assertNotIn("use oak wood", self.read(self.folder(), "words.md"))
        self.run_tool("pack", "--session", SID, "--since", t.entries[0]["timestamp"])
        self.both_saved()
        self.run_tool("pack", "--session", SID, "--since", t.entries[-1]["timestamp"])
        self.both_saved()


class OtherChat(Case):
    def setUp(self):
        super().setUp()
        self.put(self.plain())
        self.run_tool("start", "--session", SID)
        self.run_tool("pack", "--session", SID)
        other = Transcript(SID2, "2")
        other.user(1, "a different job")
        self.put(other)

    def snapshot(self):
        out = {}
        for name in os.listdir(self.folder()):
            with open(os.path.join(self.folder(), name), "rb") as f:
                out[name] = (os.stat(f.name).st_mtime_ns, f.read())
        return out

    def test_pack_and_finish_refused(self):
        self.score()
        before = self.snapshot()
        for command in ("pack", "finish"):
            r = self.run_tool(command, "--session", SID2, code=7)
            self.assertIn("Save 001 belongs to another chat (aaaaaaaa)", r.stderr)
        self.assertEqual(self.snapshot(), before)
        self.run_tool("finish", "--session", SID)

    def test_check_and_start_say_how_to_go_on(self):
        for r, text in ((self.run_tool("check", "--session", SID2), "stdout"),
                        (self.run_tool("start", "--session", SID2, code=6), "stderr")):
            self.assertIn("belongs to another chat (aaaaaaaa)", getattr(r, text))
            self.assertIn("start --set-aside", getattr(r, text))
        self.assertFalse(os.path.exists(self.folder(2)))

    def test_set_aside(self):
        self.write(self.notes(), "\n- LEAN only the first chat's choice\n", "a")
        before = self.snapshot()
        r = self.run_tool("start", "--session", SID2, "--set-aside")
        self.assertIn("Save 001 is set aside", r.stdout)
        self.assertIn("Started save 002", r.stdout)
        self.assertEqual(self.snapshot(), before)
        self.assertNotIn("first chat's choice", self.read(self.notes(2)))
        self.run_tool("pack", "--session", SID2)
        self.assertEqual(self.snapshot(), before)
        self.run_tool("pack", "--session", SID)  # A's own open save comes first even when B set it aside

    def test_set_aside_refused_for_this_chats_own_save(self):
        r = self.run_tool("start", "--session", SID, "--set-aside", code=6)
        self.assertIn("Save 001 is not finished", r.stderr)
        self.assertFalse(os.path.exists(self.folder(2)))

    def test_reopened_copy_is_the_same_chat(self):
        third = "cccccccc-3333-4333-8333-333333333333"
        copy = Transcript(third, "3")
        copy.entries = [dict(e, forkedFrom={"sessionId": SID}) for e in self.plain().entries]
        with open(self.chat_path(), encoding="utf-8") as f:
            original = f.read()
        copy.user(0.5, "said in the reopened copy")
        self.write(self.chat_path(third), original + copy.text().splitlines(True)[-1])
        self.run_tool("pack", "--session", third)
        self.assertIn("said in the reopened copy", self.read(self.folder(), "words.md"))
        self.score()
        self.run_tool("finish", "--session", third)


class SubFolder(Case):
    def sub(self):
        path = os.path.join(self.project, "src", "deep")
        os.makedirs(path)
        return path

    def go(self, t):
        self.put(t)
        sub = self.sub()
        self.run_tool("start", "--session", SID, cwd=sub)
        self.run_tool("pack", "--session", SID, cwd=sub)
        self.assertTrue(os.path.isfile(os.path.join(self.folder(), "words.md")))
        self.assertFalse(os.path.exists(os.path.join(sub, ".save-chat")))
        self.run_tool("gate", "--session", SID, cwd=self.project, code=5)

    def test_start_folder_from_cwd_entries(self):
        t = self.plain()
        for i, e in enumerate(t.entries):
            e["cwd"] = self.project if i < 2 else os.path.join(self.project, "src")
        self.go(t)

    def test_start_folder_from_the_transcript_folder(self):
        self.go(self.plain())


class GitAtFinish(Case):
    def test_tracked_notes_are_not_rewritten(self):
        if not shutil.which("git"):
            self.skipTest("git is not installed")
        env = {"PATH": os.environ["PATH"], "HOME": self.home, "GIT_CONFIG_NOSYSTEM": "1"}
        self.put(self.plain())
        subprocess.run(["git", "-C", self.project, "init", "-q"], check=True, env=env)
        self.run_tool("start")
        self.run_tool("pack", "--session", SID)
        self.score()
        subprocess.run(["git", "-C", self.project, "add", "-f", ".save-chat/001/notes.md"], check=True, env=env)
        text = self.read(self.notes())
        for command in ("gate", "finish"):
            r = self.run_tool(command, code=4)
            self.assertIn("git already tracks %s" % self.notes(), r.stderr)
        self.assertEqual(self.read(self.notes()), text)


class Checks(Case):
    def setUp(self):
        super().setUp()
        self.put(self.plain())
        self.run_tool("start")
        self.run_tool("pack", "--session", SID)

    def test_last_score_counts(self):
        self.score(line="Notes test (save 001): first 10/10, re-test 3/10")
        r = self.run_tool("gate", code=5)
        self.assertIn("FAIL test score", r.stdout)

    def test_finish_needs_the_check_files(self):
        self.score()
        for name in ("census.md", "questions.md", "key.md", "test.md"):
            path = os.path.join(self.folder(), name)
            for broken in (None, ""):
                os.remove(path)
                if broken is not None:
                    self.write(path, broken)
                r = self.run_tool("finish", code=5)
                self.assertIn("FAIL check files: missing or empty in %s: %s" % (self.folder(), name), r.stdout)
                self.write(path, "made up\n")
        self.run_tool("finish")


class Idle(Case):
    def test_late_on_an_idle_chat(self):
        t = Transcript()
        t.user(90, "first words")
        self.put(t)
        r = self.run_tool("late", "2020-01-01", "--session", SID)
        self.assertIn("first words", r.stdout)
        self.assertIn("note: the last message in this chat file is", r.stdout)
        self.assertNotIn("Do not save from it", r.all)


class PartSize(Case):
    def test_every_part_fits_one_read(self):
        t = Transcript()
        for i in range(150):
            t.user(8 - i * 0.02, "message %04d %s" % (i, "word " * 300))
        self.put(t)
        self.run_tool("start")
        self.run_tool("pack", "--session", SID)
        talk = os.path.join(self.tmp, "talk")
        self.run_tool("transcript", "--session", SID, "--out-dir", talk)
        for folder in (self.folder(), talk):
            for name in os.listdir(folder):
                if name.endswith((".md", ".txt")):
                    self.assertLess(os.path.getsize(os.path.join(folder, name)), 62_000, name)


SID3 = "dddddddd-4444-4444-8444-444444444444"


class SetAsideBack(Case):
    """Chat A's open save is still A's after chat B sets it aside."""

    def setUp(self):
        super().setUp()
        self.put(self.plain())
        self.run_tool("start", "--session", SID)
        other = Transcript(SID2, "2")
        other.user(1, "a different job")
        self.put(other)
        self.run_tool("start", "--session", SID2, "--set-aside")

    def snapshot(self, number):
        out = {}
        for name in os.listdir(self.folder(number)):
            path = os.path.join(self.folder(number), name)
            with open(path, "rb") as f:
                out[name] = (os.stat(path).st_mtime_ns, f.read())
        return out

    def finished(self, number):
        return json.loads(self.read(self.folder(number), "save.json")).get("finished")

    def set_finished(self, number, stamp):
        info = json.loads(self.read(self.folder(number), "save.json"))
        info["finished"] = stamp
        self.write(os.path.join(self.folder(number), "save.json"), json.dumps(info))

    def finish_b(self):
        self.run_tool("pack", "--session", SID2)
        self.score(2)
        self.run_tool("finish", "--session", SID2)

    def test_a_comes_back_while_b_is_open(self):
        r = self.run_tool("check", "--session", SID)
        self.assertIn("Save 001 is not finished", r.stdout)
        self.assertNotIn("belongs to another chat", r.stdout)
        self.assertNotIn("set-aside", r.stdout)
        r = self.run_tool("start", "--session", SID, code=6)
        self.assertIn("Save 001 is not finished", r.stderr)
        r = self.run_tool("start", "--session", SID, "--set-aside", code=6)
        self.assertIn("Save 001 is not finished", r.stderr)
        self.assertFalse(os.path.exists(self.folder(3)))
        self.run_tool("pack", "--session", SID)
        self.score(1)
        self.run_tool("finish", "--session", SID)
        self.assertTrue(self.finished(1))

    def test_a_comes_back_after_b_finished(self):
        self.finish_b()
        other = Transcript(SID3, "4")
        other.user(1, "a third job")
        self.put(other)
        r = self.run_tool("check", "--session", SID3)
        self.assertIn("unfinished saves: none", r.stdout)
        r = self.run_tool("check", "--session", SID)
        self.assertIn("Save 001 is not finished", r.stdout)
        self.run_tool("pack", "--session", SID)
        self.score(1)
        self.run_tool("finish", "--session", SID)
        self.assertTrue(self.finished(1))
        self.run_tool("start", "--session", SID3)

    def test_new_save_carries_the_newest_finish_time(self):
        self.finish_b()
        self.run_tool("pack", "--session", SID)
        self.score(1)
        self.run_tool("finish", "--session", SID)
        self.set_finished(2, "2026-12-24T01:00:00.000Z")
        self.set_finished(1, "2026-12-24T02:00:00.000Z")
        other = Transcript(SID3, "4")
        other.user(1, "a third job")
        self.put(other)
        r = self.run_tool("start", "--session", SID3)
        self.assertIn("notes carried forward from %s" % self.notes(1), r.stdout)

    def test_neither_folder_changes_under_the_other(self):
        before_a = self.snapshot(1)
        self.finish_b()
        self.assertEqual(self.snapshot(1), before_a)
        before_b = self.snapshot(2)
        self.run_tool("pack", "--session", SID)
        self.score(1)
        self.run_tool("finish", "--session", SID)
        self.assertEqual(self.snapshot(2), before_b)
