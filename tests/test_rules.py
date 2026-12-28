import os
import shutil
import subprocess
import unittest

from fake_chat import REAL_TEMPLATE, SID, SID2, Case, Transcript


class Finding(Case):
    def test_newest_chat_when_no_session(self):
        older = Transcript(SID2, "2")
        older.user(60, "an old chat")
        self.put(older)
        self.put(self.plain())
        r = self.run_tool("check")
        self.assertIn("No session id given; using the newest chat for this project.", r.stdout)
        self.assertIn("chat: %s" % self.chat_path(), r.stdout)
        self.assertIn("unfinished saves: none", r.stdout)
        self.assertRegex(r.stdout, r"last message: \d{4}-\d\d-\d\d \d\d:\d\d, \d+ min ago")

    def test_session_from_environment(self):
        self.put(self.plain())
        r = self.run_tool("check", env={"CLAUDE_CODE_SESSION_ID": SID})
        self.assertNotIn("No session id given", r.stdout)
        self.assertIn("session: %s" % SID, r.stdout)

    def test_custom_config_folder(self):
        other = os.path.join(self.tmp, "elsewhere")
        self.put(self.plain(), config=other)
        r = self.run_tool("check", env={"CLAUDE_CONFIG_DIR": other})
        self.assertIn("chat: %s" % self.chat_path(config=other), r.stdout)
        self.assertIn("No chat found", self.run_tool("check", code=2).stderr)

    def test_no_chat_found(self):
        r = self.run_tool("check", code=2)
        self.assertIn("No chat found for this project (%s)." % self.project, r.stderr)
        self.assertIn("tested on Claude Code 2.1.358", r.stderr)
        r = self.run_tool("check", "--session", SID, code=2)
        self.assertIn("No chat found for session %s" % SID, r.stderr)

    def test_strange_format(self):
        self.write(self.chat_path(), '{"kind":"something new","words":"hello"}\n')
        for args in (("check",), ("check", "--session", SID), ("transcript", "--session", SID)):
            r = self.run_tool(*args, code=2)
            self.assertIn("The chat file format looks different from what save-chat knows. "
                          "It was tested on Claude Code 2.1.358. Nothing was saved.", r.stderr)

    def test_strange_message_shape_writes_nothing(self):
        t = Transcript()
        t.add(1, {"type": "user", "body": "new shape"})
        self.put(t)
        self.run_tool("start")
        r = self.run_tool("pack", "--session", SID, code=2)
        self.assertIn("No message text could be read.", r.stderr)
        self.assertNotIn("words.md", os.listdir(self.folder()))

    def test_stale(self):
        t = Transcript()
        t.user(45, "a while ago")
        self.put(t)
        r = self.run_tool("check", "--session", SID, code=3)
        self.assertIn("STALE: the last message in this chat file is 45 min old", r.stdout)
        self.run_tool("start")
        r = self.run_tool("pack", "--session", SID, code=3)
        self.assertIn("Nothing was written.", r.stderr)
        self.assertEqual(sorted(os.listdir(self.folder())), ["notes.md", "save.json"])

    def test_size_words(self):
        for tokens, word in ((449999, "44% of a 1000000 window - ok"), (450000, "45% of a 1000000 window - due"),
                             (899999, "89% of a 1000000 window - due"), (900000, "90% of a 1000000 window - cannot wait")):
            t = Transcript()
            t.user(2, "hi")
            t.reply(1, "hello", tokens=tokens)
            self.put(t)
            self.assertIn("size: %d tokens, %s" % (tokens, word), self.run_tool("check").stdout)
        r = self.run_tool("check", "--window", "2000000")
        self.assertIn("45% of a 2000000 window - due", r.stdout)
        r = self.run_tool("check", env={"SAVE_CHAT_WINDOW": "900000"})
        self.assertIn("100% of a 900000 window - cannot wait", r.stdout)
        self.assertIn("whole number of tokens above 0", self.run_tool("check", "--window", "0", code=2).stderr)

    def test_size_unknown_right_after_compact(self):
        t = self.plain()
        t.compact(1)
        self.put(t)
        self.assertIn("size: not known yet (compacted ", self.run_tool("check").stdout)

    def test_size_line_says_when_it_was_counted(self):
        t = Transcript()
        t.user(2, "hi")
        t.reply(1, "hello", tokens=449999)
        self.put(t)
        self.assertIn("size: 449999 tokens, 44% of a 1000000 window - ok (counted at the last reply; "
                      "anything read since then is not in it)", self.run_tool("check").stdout)


class Folders(Case):
    def setUp(self):
        super().setUp()
        self.put(self.plain())

    def save(self):
        number = self.run_tool("start", "--session", SID).stdout.split("Started save ")[1][:3]
        self.run_tool("pack", "--session", SID)
        return int(number)

    def test_in_progress_line(self):
        self.run_tool("start")
        second = self.read(self.notes()).split("\n")[1]
        self.assertRegex(second, r"^IN PROGRESS: save 001 started \d{4}-\d\d-\d\d \d\d:\d\d, not finished$")

    def test_unfinished_save_refused(self):
        self.run_tool("start")
        r = self.run_tool("start", code=6)
        self.assertIn("Save 001 is not finished", r.stderr)
        self.assertIn("then run: finish", r.stderr)
        self.assertIn("No new save was started.", r.stderr)
        self.assertFalse(os.path.exists(self.folder(2)))
        self.assertIn("Save 001 is not finished", self.run_tool("check").stdout)

    def test_pack_needs_an_open_save(self):
        r = self.run_tool("pack", "--session", SID, code=2)
        self.assertIn("No save is open. Run start first. Nothing was written.", r.stderr)

    def test_notes_carried_forward_and_old_folder_untouched(self):
        self.save()
        self.write(self.notes(), "\n- LEAN keep the green roof\n", "a")
        self.score()
        self.run_tool("finish")

        def snapshot():
            return {n: (os.stat(os.path.join(self.folder(), n)).st_mtime_ns,
                        open(os.path.join(self.folder(), n), "rb").read()) for n in os.listdir(self.folder())}

        before = snapshot()
        r = self.run_tool("start", "--session", SID)
        self.assertIn("notes carried forward from %s" % self.notes(), r.stdout)
        self.assertNotIn("WARNING", r.stdout)
        new = self.read(self.notes(2))
        self.assertIn("- LEAN keep the green roof", new)
        self.assertIn("IN PROGRESS: save 002", new.split("\n")[1])
        self.assertNotIn("Notes test (save 001)", new)
        self.run_tool("pack", "--session", SID)
        self.assertEqual(snapshot(), before)

    def test_warns_when_notes_come_from_another_chat(self):
        self.save()
        self.score()
        self.run_tool("finish")
        other = Transcript(SID2, "2")
        other.user(1, "a different job")
        self.put(other)
        r = self.run_tool("start", "--session", SID2)
        self.assertIn("WARNING: those notes were saved from a different chat.", r.stdout)

    def test_missing_template(self):
        os.remove(self.template)
        r = self.run_tool("start", code=2)
        self.assertIn("The notes template is missing: %s." % self.template, r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.project, ".save-chat")))

    def test_project_found_from_a_sub_folder(self):
        self.run_tool("start")
        sub = os.path.join(self.project, "src")
        os.makedirs(sub)
        self.assertIn("Save 001 is not finished", self.run_tool("start", cwd=sub, code=6).stderr)


class Gate(Case):
    def setUp(self):
        super().setUp()
        self.put(self.plain())
        self.run_tool("start")
        self.run_tool("pack", "--session", SID)

    def test_all_pass_then_finish(self):
        self.score()
        r = self.run_tool("gate")
        self.assertIn("PASS in-progress line: line 2 starts 'IN PROGRESS: save 001'", r.stdout)
        self.assertIn("PASS test score: a passing score is logged", r.stdout)
        self.assertIn("PASS decided lines: no unsure words in DECIDED lines", r.stdout)
        self.assertIn("gate: PASS", r.stdout)
        self.assertIn("IN PROGRESS", self.read(self.notes()))  # gate alone removes nothing
        self.assertIn("Save 001 is finished: %s" % self.folder(), self.run_tool("finish").stdout)
        self.assertNotIn("IN PROGRESS", self.read(self.notes()))
        self.assertIn("already finished", self.run_tool("finish").stdout)

    def test_first_time_full_marks(self):
        self.score(text="first 10/10")
        self.run_tool("gate")

    def test_in_progress_line_fails(self):
        self.score()
        text = self.read(self.notes())
        self.write(self.notes(), "\n".join(x for x in text.split("\n") if not x.startswith("IN PROGRESS")))
        r = self.run_tool("gate", code=5)
        self.assertIn("FAIL in-progress line: line 2 of notes.md must start 'IN PROGRESS: save 001'", r.stdout)
        self.assertIn("gate: FAIL (1 of 3)", r.stdout)

    def test_score_fails(self):
        for line in ("no score at all", "Notes test (save 001): first 8/10, re-test 9/10",
                     "Notes test (save 001): first 110/10", "Notes test (save 007): first 10/10",
                     "Notes test (save 001): first N/10, re-test N/10"):
            text = self.read(self.notes())
            self.score(line=line)
            r = self.run_tool("finish", code=5)
            self.assertIn("FAIL test score: no passing score.", r.stdout, line)
            self.assertIn("Save 001 is NOT finished.", r.stdout)
            self.write(self.notes(), text)
        self.assertIn("IN PROGRESS", self.read(self.notes()))

    def test_decided_with_unsure_words_fails(self):
        self.score()
        base = self.read(self.notes())
        for line in ("- DECIDED 10:00 paint it, maybe - \"ok\"", "Door: DECIDED for now", "- DECIDED we\u2019ll see"):
            self.write(self.notes(), base + line + "\n")
            r = self.run_tool("gate", code=5)
            number = len((base + line).split("\n"))
            self.assertIn("FAIL decided lines: unsure words in DECIDED lines (make them LEAN, OPEN or NOW-ONLY): "
                          "line %d\n" % number, r.stdout)
        self.write(self.notes(), base + "- LEAN maybe blue\n- DECIDED 10:00 green roof - \"yes\"\n"
                   "<!-- - DECIDED never write maybe here -->\n")
        self.score()  # the notes changed, so the test is done again
        self.run_tool("gate")

    def test_long_notes_get_a_note(self):
        self.write(self.notes(), "line\n" * 90, "a")
        self.score()
        self.assertIn("keep it to 80 at most in the next save. Leave this one as it is", self.run_tool("gate").stdout)
        self.write(self.notes(), "- LEAN more\n", "a")
        self.assertIn("keep it to 80 at most.", self.run_tool("gate", code=5).stdout)

    def test_finish_without_words_refused(self):
        os.remove(os.path.join(self.folder(), "words.md"))
        self.score()
        r = self.run_tool("finish", code=5)
        self.assertIn("FAIL words: no words are saved in this folder yet. Run pack first.", r.stdout)


class Git(Case):
    def setUp(self):
        super().setUp()
        if not shutil.which("git"):
            self.skipTest("git is not installed")
        self.put(self.plain())

    def git(self, *args):
        return subprocess.run(["git", "-C", self.project] + list(args), capture_output=True, text=True, check=True,
                              env={"PATH": os.environ["PATH"], "HOME": self.home, "GIT_CONFIG_NOSYSTEM": "1"}).stdout

    def test_no_git(self):
        self.run_tool("start")
        self.run_tool("pack", "--session", SID)
        self.assertTrue(os.path.isfile(os.path.join(self.folder(), "words.md")))

    def test_no_git_program(self):
        empty = os.path.join(self.tmp, "empty-path")
        os.makedirs(empty)
        self.run_tool("start", env={"PATH": empty})
        self.run_tool("pack", "--session", SID, env={"PATH": empty})

    def test_in_git_and_ignored(self):
        self.git("init", "-q")
        self.run_tool("start")
        self.run_tool("pack", "--session", SID)
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=all"), "")

    def test_start_says_git_ignores_the_folder(self):
        self.git("init", "-q")
        r = self.run_tool("start")
        self.assertIn("git: ignores this folder", r.stdout)
        self.assertNotIn("git: not a git project", r.stdout)

    def test_start_says_not_a_git_project(self):
        empty = os.path.join(self.tmp, "empty-path")
        os.makedirs(empty)
        r = self.run_tool("start", env={"PATH": empty})
        self.assertIn("git: not a git project", r.stdout)
        self.assertNotIn("git: ignores this folder", r.stdout)

    def test_git_not_ignoring_refuses_start(self):
        self.git("init", "-q")
        self.write(os.path.join(self.project, ".save-chat", ".gitignore"), "# emptied by hand\n")
        r = self.run_tool("start", code=4)
        self.assertIn("Refused, nothing was written. git would pick up", r.stderr)
        self.assertIn("it is not ignored.", r.stderr)
        self.assertFalse(os.path.exists(self.folder()))

    def test_tracked_file_refuses_pack(self):
        self.git("init", "-q")
        self.run_tool("start")
        self.git("add", "-f", ".save-chat/001/notes.md")
        words = os.path.join(self.folder(), "words.md")
        self.write(words, "old")
        self.git("add", "-f", ".save-chat/001/words.md")
        r = self.run_tool("pack", "--session", SID, code=4)
        self.assertIn("git already tracks %s" % words, r.stderr)
        self.assertEqual(self.read(words), "old")
        self.assertEqual(sorted(os.listdir(self.folder())), ["notes.md", "save.json", "words.md"])

    def test_talk_files_refused_inside_git(self):
        self.git("init", "-q")
        r = self.run_tool("transcript", "--session", SID, "--out-dir", os.path.join(self.project, "out"), code=4)
        self.assertIn("it is not ignored.", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.project, "out")))


class RealTemplate(Case):
    @unittest.skipUnless(os.path.isfile(REAL_TEMPLATE), "templates/notes.md is not written yet")
    def test_shipped_template_can_pass_the_gate(self):
        shutil.copy(REAL_TEMPLATE, self.template)
        self.put(self.plain())
        self.run_tool("start")
        self.run_tool("pack", "--session", SID)
        self.score()
        self.run_tool("finish")
