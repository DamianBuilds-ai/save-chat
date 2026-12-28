import os
import unittest

from fake_chat import REAL_TEMPLATE, SID, SID2, Case, Transcript


class Saved(Case):
    """One save with its words packed, not yet tested."""

    def setUp(self):
        super().setUp()
        self.chat = self.plain()
        self.put(self.chat)
        self.save()

    def save(self):
        self.run_tool("start", "--session", SID)
        self.run_tool("pack", "--session", SID)

    def path(self, name, number=1):
        return os.path.join(self.folder(number), name)

    def add(self, line, number=1):
        self.write(self.notes(number), line + "\n", "a")

    def age(self, name, seconds=60):
        """Make a file older, so that "changed after" does not hang on how fine the file clock is."""
        when = os.stat(self.path(name)).st_mtime_ns - seconds * 10 ** 9
        os.utime(self.path(name), ns=(when, when))


class BetweenSaveAndCompact(Saved):
    def second_save(self):
        self.put(self.chat)
        self.save()
        return self.read(self.path("words.md", 2)) + self.read(self.path("words.md", 1))

    def test_typed_between_save_and_compact_is_in_the_next_save_once(self):
        self.score()
        self.run_tool("finish")
        self.chat.user(1.0, "typed before the compact")
        self.chat.compact(0.8)
        self.chat.user(0.5, "typed after it")
        both = self.second_save()
        second = self.read(self.path("words.md", 2))
        self.assertIn("typed before the compact", second)
        self.assertIn("typed after it", second)
        self.assertNotIn("birdhouse with a green roof", second)
        for text in ("birdhouse with a green roof", "yes, go ahead", "typed before the compact", "typed after it"):
            self.assertEqual(both.count("\n" + text if text.startswith("typed") else text), 1, text)

    def test_no_gap_still_starts_at_the_last_compact(self):
        self.score()
        self.run_tool("finish")
        self.chat.compact(0.8)
        self.chat.user(0.5, "typed after it")
        self.second_save()
        second = self.read(self.path("words.md", 2))
        self.assertIn("typed after it", second)
        self.assertNotIn("yes, go ahead", second)

    def test_without_a_compact_nothing_changes(self):
        self.score()
        self.run_tool("finish")
        self.chat.user(0.5, "one more thing")
        self.second_save()
        self.assertIn("yes, go ahead", self.read(self.path("words.md", 2)))

    def test_a_queued_message_already_saved_is_not_saved_again(self):
        self.chat.add(0.5, {"type": "queue-operation", "operation": "enqueue", "content": "queued while saving"})
        self.put(self.chat)
        self.run_tool("pack", "--session", SID)
        self.assertIn("queued while saving", self.read(self.path("words.md")))
        self.score()
        self.run_tool("finish")
        self.chat.compact(0.2)
        self.chat.user(0.1, "typed after it")
        self.second_save()
        self.assertNotIn("queued while saving", self.read(self.path("words.md", 2)))


class OldScore(Saved):
    def test_a_score_does_not_count_after_the_notes_changed(self):
        self.score(line="Notes test (save 001): first 10/10")
        self.age("test.md")
        self.add("- LEAN added after the test")
        self.assertIn("FAIL test score", self.run_tool("finish", code=5).stdout)
        self.assertIn("IN PROGRESS", self.read(self.notes()))

    def test_edit_after_gate_wrote_the_score(self):
        self.score()
        self.age("test.md")
        self.age("notes.md", 120)
        self.add("- LEAN added after the test")
        r = self.run_tool("finish", code=5)
        self.assertIn("FAIL test score: the notes changed after the test.", r.stdout)
        self.assertIn("start a fresh helper", r.stdout)
        before = self.read(self.notes())
        r = self.run_tool("gate", "--score", "first 10/10", code=5)
        self.assertIn("No score was written", r.stdout)
        self.assertEqual(self.read(self.notes()), before)

    def test_the_way_out_after_another_check_fails(self):
        self.add("- DECIDED maybe green")
        self.checked()
        r = self.run_tool("gate", "--score", "first 10/10", code=5)
        self.assertIn("gate: FAIL (1 of 3)", r.stdout)
        self.write(self.notes(), self.read(self.notes()).replace("DECIDED maybe", "LEAN maybe"))
        self.age("test.md")
        self.assertIn("then start a fresh helper", self.run_tool("gate", code=5).stdout)
        self.write(self.path("retest.md"), "made up\n")
        self.run_tool("gate", "--score", "first 9/10, re-test 10/10")
        self.run_tool("finish")
        notes = self.read(self.notes())
        self.assertEqual(notes.count("Notes test (save 001):"), 1)
        self.assertIn("\nNotes test (save 001): first 9/10, re-test 10/10\n", notes)

    def test_other_failures_show_when_the_score_is_refused(self):
        self.checked()
        self.age("test.md")
        self.add("- DECIDED maybe green")
        r = self.run_tool("gate", "--score", "first 10/10", code=5)
        self.assertIn("FAIL decided lines", r.stdout)
        self.assertIn("Fix any other FAIL first", r.stdout)

    def test_blank_lines_taken_out_after_the_score_are_fine(self):  # a real chat did this to get under 80 lines
        self.write(self.notes(), "\n\n- LEAN one more\n\n", "a")
        self.score()
        self.age("test.md")
        self.write(self.notes(), "\n".join(x for x in self.read(self.notes()).split("\n") if x.strip()) + "\n")
        self.run_tool("gate")
        self.run_tool("finish")

    def test_a_new_test_in_a_numbered_file_counts(self):  # a real helper could not write over the old test.md
        self.checked()
        self.age("test.md", 60)
        self.age("notes.md", 30)
        self.run_tool("gate", "--score", "first 10/10", code=5)
        self.write(self.path("test2.md"), "a fresh helper, all 10\n")
        self.run_tool("gate", "--score", "first 9/10, re-test 10/10")
        self.run_tool("finish")

    def test_no_result_file(self):
        before = self.read(self.notes())
        r = self.run_tool("gate", "--score", "first 10/10", code=5)
        self.assertIn("there is no test result (test.md is missing or empty)", r.stdout)
        self.assertEqual(self.read(self.notes()), before)

    def test_gate_twice_with_nothing_changed(self):
        self.score()
        self.run_tool("gate")
        self.run_tool("gate", "--score", "first 8/10, re-test 10/10")
        self.run_tool("finish")

    def test_a_low_score_is_written_and_fails(self):
        self.checked()
        self.run_tool("gate", "--score", "first 8/10", code=5)
        self.assertIn("Notes test (save 001): first 8/10", self.read(self.notes()))

    def test_an_unreadable_score_writes_nothing(self):
        self.checked()
        before = self.read(self.notes())
        self.assertIn("I cannot read this score", self.run_tool("gate", "--score", "10/10\nx", code=2).stderr)
        self.assertEqual(self.read(self.notes()), before)

    def test_half_done_save_of_1_0_0(self):
        self.checked()
        self.age("test.md")
        self.add("Notes test (save 001): first 10/10")  # typed by hand after the test, as 1.0.0 did
        r = self.run_tool("finish", code=5)
        self.assertIn('then start a fresh helper as in step 8 (all 10 questions, answers in a new file, test2.md', r.stdout)
        self.write(self.path("retest.md"), "made up\n")
        self.run_tool("gate", "--score", "first 10/10")
        self.run_tool("finish")

    def test_a_typed_line_alone_does_not_pass(self):
        self.add("Notes test (save 001): first 10/10")
        self.age("notes.md")
        self.checked()
        r = self.run_tool("finish", code=5)
        self.assertIn("gate did not write this score line. Now run: gate --score", r.stdout)
        self.run_tool("gate", "--score", "first 10/10")
        self.run_tool("finish")


    def test_a_new_full_test_counts_beside_an_older_retest(self):
        self.checked()
        self.write(self.path("retest.md"), "made up\n")
        for name, seconds in (("test.md", 90), ("retest.md", 60)):
            self.age(name, seconds)
        self.age("notes.md", 30)  # fixed after both
        self.assertIn("the notes changed after the test",
                      self.run_tool("gate", "--score", "first 8/10, re-test 10/10", code=5).all)
        self.write(self.path("test.md"), "a fresh helper, all 10\n")
        self.run_tool("gate", "--score", "first 10/10")
        self.run_tool("finish")


class StartGivenByHand(Saved):
    def test_a_start_given_by_hand_is_kept_when_packed_again(self):
        self.score()
        self.run_tool("finish")
        self.chat.user(1.0, "typed before the compact")
        self.chat.compact(0.8)
        self.chat.user(0.5, "typed after it")
        self.put(self.chat)
        self.run_tool("start", "--session", SID)
        self.run_tool("pack", "--session", SID, "--since", "2030-01-01")
        self.run_tool("pack", "--session", SID)
        self.assertNotIn("typed before the compact", self.read(self.path("words.md", 2)))


class CommentMarks(Saved):
    def test_comment_marks_do_not_hide_a_decided_line(self):
        self.add("- a <!-- x\n- DECIDED maybe green\n- y --> z")
        self.score(line="Notes test (save 001): first 10/10")
        self.assertIn("FAIL decided lines", self.run_tool("gate", code=5).stdout)

    def test_two_comments_on_a_line_do_not_hide_what_is_between(self):
        self.add("<!-- a --> DECIDED maybe green <!-- b -->")
        self.score(line="Notes test (save 001): first 10/10")
        self.assertIn("FAIL decided lines", self.run_tool("gate", code=5).stdout)

    def test_the_templates_own_comments_are_still_skipped(self):
        with open(REAL_TEMPLATE, encoding="utf-8") as f:
            text = f.read().replace("{time} {what}", "maybe {what}")
        self.write(self.template, text)
        start = text.index("<!-- Newest first")
        self.add(text[start:text.index("-->", start) + 3])
        self.score()
        self.assertIn("PASS decided lines", self.run_tool("gate").stdout)


class TempFiles(Saved):
    def leave(self, *parts, mode=0o600):
        path = os.path.join(self.project, ".save-chat", *parts)
        self.write(path, "x\n")
        os.chmod(path, mode)
        return path

    def test_left_by_a_stopped_run_are_removed(self):
        left = [self.leave(".tmp-abc12_de"), self.leave("001", ".tmp-abc12_de"),
                self.leave("001", "talk", ".tmp-zzzzzzzz"), self.leave("001", "late", ".tmp-00000000")]
        self.run_tool("pack", "--session", SID)
        for path in left:
            self.assertFalse(os.path.exists(path), path)

    def test_start_removes_them_too(self):
        self.score()
        self.run_tool("finish")
        left = self.leave(".tmp-abc12_de")
        self.run_tool("start", "--session", SID)
        self.assertFalse(os.path.exists(left))

    def test_every_command_on_the_save_removes_them(self):
        for command, code in (("gate", 5), ("finish", 5)):
            left = self.leave("001", ".tmp-abc12_de")
            self.run_tool(command, code=code)
            self.assertFalse(os.path.exists(left), command)

    def test_a_persons_files_stay(self):
        keep = [self.leave("001", ".tmp-notes.txt"), self.leave("001", ".tmp-short"),
                self.leave("001", "tmp-abcdefgh"), self.leave("001", ".tmp-ABCDEFGH"),
                self.leave("001", ".tmp-abcdefgh", mode=0o644), self.leave("001", "mine", ".tmp-abcdefgh"),
                os.path.join(self.project, ".tmp-abcdefgh")]
        self.write(keep[-1], "x\n")
        os.chmod(keep[-1], 0o600)
        link = os.path.join(self.folder(), ".tmp-linklink")
        os.symlink(keep[-1], link)
        self.run_tool("pack", "--session", SID)
        for path in keep + [link]:
            self.assertTrue(os.path.lexists(path), path)

    def test_resuming_removes_what_a_finished_save_kept(self):
        self.score()
        self.run_tool("finish")
        left = [self.leave("001", ".tmp-abc12_de"), self.leave("001", "late", ".tmp-00000000")]
        self.run_tool("late", "1", "--session", SID)
        for path in left:
            self.assertFalse(os.path.exists(path), path)

    def test_another_chat_leaves_them_alone(self):
        left = self.leave("001", ".tmp-abc12_de")  # this chat may be writing it right now
        other = Transcript(SID2, "2")
        other.user(1.0, "a different chat")
        self.put(other)
        for args, code in ((("gate",), 5), (("late", "1"), 0)):
            self.run_tool(*args, "--session", SID2, code=code)
            self.assertTrue(os.path.exists(left), args)

    @unittest.skipIf(os.name == "nt" or os.geteuid() == 0, "needs file permissions that count")
    def test_a_folder_it_cannot_read_does_not_stop_a_save(self):
        closed = os.path.join(self.folder(), "late")
        os.makedirs(closed, exist_ok=True)
        os.chmod(closed, 0)
        self.addCleanup(os.chmod, closed, 0o700)
        self.run_tool("pack", "--session", SID)
