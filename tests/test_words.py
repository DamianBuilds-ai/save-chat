import gzip
import os
import re
import stat

from fake_chat import SID, SID2, Case, Transcript


class Words(Case):
    def pack(self, transcript, *extra, **kw):
        self.put(transcript)
        self.run_tool("start", "--session", transcript.sid)
        return self.run_tool("pack", "--session", transcript.sid, *extra, **kw)

    def words(self, number=1):
        return self.read(self.folder(number), "words.md")

    def test_plain_chat(self):
        r = self.pack(self.plain())
        words = self.words()
        self.assertIn("Please build a birdhouse with a green roof.\n", words)
        self.assertIn("yes, go ahead\n   [chat said before: ...I will build it. The roof will be green.]", words)
        self.assertRegex(words, r"\nL1 aaaaaaaa \d{4}-\d\d-\d\d \d\d:\d\d\n")
        replies = self.read(self.folder(), "replies.md")
        self.assertIn("I will build it. The roof will be green.\n", replies)
        self.assertIn("Done in 2 steps.\n", replies)
        self.assertIn("messages from you: 2 (plus 0 drafts), 0 typed while the chat was working; replies: 2", r.stdout)

    def test_files_are_private(self):
        self.pack(self.plain())
        self.assertEqual(stat.S_IMODE(os.stat(self.folder()).st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(self.folder())).st_mode), 0o700)
        for name in os.listdir(self.folder()):
            self.assertEqual(stat.S_IMODE(os.stat(os.path.join(self.folder(), name)).st_mode), 0o600, name)
        self.assertEqual(self.read(self.project, ".save-chat", ".gitignore"), "*\n")

    def test_local_time(self):
        t = Transcript()
        t.user(1, "what time is it")
        stamp = t.entries[0]["timestamp"]
        self.pack(t)
        hour = (int(stamp[11:13]) + 5) % 24  # the tests run at UTC+5
        self.assertRegex(self.words(), r"L1 aaaaaaaa \d{4}-\d\d-\d\d %02d:%s\n" % (hour, stamp[14:16]))

    def test_typed_while_working(self):
        t = self.plain()
        t.queued(1.5, "also make the door round")
        r = self.pack(t)
        self.assertIn("(typed while the chat was working)\nalso make the door round\n", self.words())
        self.assertEqual(self.words().count("also make the door round\n"), 1)
        self.assertIn("messages from you: 3 (plus 0 drafts), 1 typed while the chat was working", r.stdout)

    def test_queued_and_never_delivered(self):
        t = self.plain()
        t.add(1, {"type": "queue-operation", "operation": "enqueue", "content": "one more thing about paint"})
        self.pack(t)
        self.assertIn("(queued, never delivered)\none more thing about paint\n", self.words())

    def test_answers_to_questions(self):
        t = self.plain()
        t.question(1.5, "Which colour for the door?", "blue, but darker")
        self.pack(t)
        self.assertIn("(answer to a question)\nblue, but darker\n   [chat asked: Which colour for the door?]", self.words())

    def test_declined_tool_reply(self):
        t = self.plain()
        t.declined(1, "no, do not delete the plans")
        self.pack(t)
        self.assertIn("(reply when a tool use was declined)\nno, do not delete the plans\n", self.words())

    def test_noise_is_not_your_words(self):
        t = self.plain()
        t.user(1.5, "<task-notification>helper finished</task-notification>")
        t.user(1.4, "<system-reminder>be nice</system-reminder>")
        t.user(1.3, "hidden meta", isMeta=True)
        t.user(1.2, "side chain words", isSidechain=True)
        t.add(1.1, {"type": "system", "subtype": "scheduled_task_fire", "prompt": "check the oven"})
        t.add(1.1, {"type": "queue-operation", "operation": "enqueue", "content": "check the oven"})
        r = self.pack(t)
        for noise in ("helper finished", "be nice", "hidden meta", "side chain words", "check the oven"):
            self.assertNotIn(noise, self.words())
        self.assertIn("messages from you: 2 (plus 0 drafts)", r.stdout)

    def test_draft_sent_again_is_kept(self):
        t = Transcript()
        t.user(3, "please paint the whole fence")
        t.user(2, "please paint the whole fence in white today")
        r = self.pack(t)
        self.assertIn("(draft, sent again longer as L2 aaaaaaaa; its text is inside that one)", self.words())
        self.assertIn("messages from you: 1 (plus 1 drafts)", r.stdout)

    def test_long_paste_is_shortened_but_saved_in_the_copy(self):
        t = Transcript()
        t.user(1, 'look <pasted_content id="1">%s</pasted_content> please' % ("z" * 2000))
        self.pack(t)
        self.assertIn("z" * 200 + " [+1800 chars pasted, full text at line 1 of the transcript copy] please", self.words())
        talk = self.run_tool("transcript", "--session", SID).stdout
        self.assertIn("z" * 2000, talk)

    def test_reopened_copy(self):
        old = self.plain()
        self.put(old)
        new = Transcript(SID2, "2")
        new.entries = [dict(e, forkedFrom={"sessionId": SID}) for e in old.entries]
        new.user(1, "words said only in the copy")
        new.reply(0.5, "Reply said only in the copy.", tokens=4000)
        self.put(new)
        r = self.run_tool("check", "--session", SID)
        self.assertIn("Followed an older id aaaaaaaa to the newest copy bbbbbbbb (reopening can sometimes make a copy).",
                      r.stdout)
        self.assertIn("session: %s (copies, oldest first: aaaaaaaa > bbbbbbbb)" % SID2, r.stdout)
        self.run_tool("start", "--session", SID)
        self.run_tool("pack", "--session", SID)
        words = self.words()
        self.assertIn("words said only in the copy", words)
        self.assertEqual(words.count("Please build a birdhouse with a green roof.\n"), 1)

    def test_both_copies_went_on(self):
        old = self.plain()
        new = Transcript(SID2, "2")
        new.entries = [dict(e, forkedFrom={"sessionId": SID}) for e in old.entries]
        new.user(1, "words only in the new copy")
        old.user(1.5, "words only in the old copy")
        self.put(old)
        self.put(new)
        self.run_tool("start", "--session", SID)
        r = self.run_tool("pack", "--session", SID)
        self.assertIn("note: copies aaaaaaaa and bbbbbbbb both went on", r.stdout)
        self.assertIn("words only in the new copy", self.words())
        self.assertIn("words only in the old copy", self.words())
        with gzip.open(os.path.join(self.folder(), "transcript-aaaaaaaa.jsonl.gz"), "rt") as f:
            self.assertEqual(f.read(), old.text())

    def compacted(self):
        t = Transcript()
        t.user(30, "before the compact: use oak wood")
        t.reply(29, "Oak it is.", tokens=800000)
        t.compact(20)
        t.user(5, "after the compact: add a perch")
        t.reply(4, "Perch added.", tokens=30000)
        return t

    def test_compact_in_the_middle(self):
        r = self.pack(self.compacted())
        self.assertIn("after the compact: add a perch", self.words())
        self.assertNotIn("before the compact", self.words())
        self.assertNotIn("continued from a summary", self.words())
        self.assertIn("starts at the last compact, use --since for earlier", r.stdout)
        self.assertIn("size: 30000 tokens, 3% of a 1000000 window - ok", r.stdout)

    def test_since_after_a_compact(self):
        t = self.compacted()
        since = t.entries[0]["timestamp"]
        self.pack(t, "--since", since)
        self.assertIn("before the compact: use oak wood", self.words())
        self.assertIn("after the compact: add a perch", self.words())
        self.assertIn("Oak it is.", self.read(self.folder(), "replies.md"))

    def test_late_messages(self):
        t = self.compacted()
        self.pack(t)
        saved_to = t.entries[-1]["timestamp"]
        t.user(2, "late: also a tiny chimney")
        t.reply(1, "Chimney noted.")
        t.compact(0.5)
        t.user(0.2, "resume please")
        self.put(t)
        r = self.run_tool("late", "--session", SID, "--replies")
        self.assertIn("Said by you after save 001: 2", r.stdout)
        self.assertIn("late: also a tiny chimney", r.stdout)
        self.assertIn("resume please", r.stdout)
        self.assertIn("Chimney noted.", r.stdout)
        self.assertIn("end of late messages (2)", r.stdout)
        self.assertNotIn("add a perch\n   [", r.stdout)
        by_folder = self.run_tool("late", self.folder(), "--session", SID).stdout
        self.assertIn("late: also a tiny chimney", by_folder)
        by_time = self.run_tool("late", saved_to, "--session", SID).stdout
        self.assertIn("late: also a tiny chimney", by_time)
        self.assertNotIn("Chimney noted.\n", by_time.split("late: also")[0])

    def test_big_chat_split_in_parts(self):
        t = Transcript()
        for i in range(300):
            t.user(8 - i * 0.02, "message number %04d %s" % (i, "word " * 200))
            t.reply(8 - i * 0.02 - 0.01, "reply number %04d %s" % (i, "text " * 200))
        self.pack(t)
        for stem, kind in (("words", "message"), ("replies", "reply")):
            names = sorted((n for n in os.listdir(self.folder()) if n.startswith(stem)),
                           key=lambda n: int((re.findall(r"part(\d+)", n) or [1])[0]))
            self.assertGreater(len(names), 2, names)
            joined = "".join(self.read(self.folder(), n) for n in names)
            found = re.findall(r"^%s number (\d{4}) " % kind, joined, re.M)
            self.assertEqual(found, ["%04d" % i for i in range(300)])
            self.assertIn("- continued in: %s" % ", ".join(names[1:]), self.read(self.folder(), stem + ".md"))
            for n in names:
                self.assertLess(os.path.getsize(os.path.join(self.folder(), n)), 90 * 1024)

    def test_second_pack_removes_old_parts(self):
        t = Transcript()
        for i in range(100):
            t.user(8 - i * 0.02, "message %04d %s" % (i, "word " * 300))
        self.pack(t)
        self.assertIn("words-part2.md", os.listdir(self.folder()))
        self.put(self.plain())
        self.run_tool("pack", "--session", SID)
        self.assertNotIn("words-part2.md", os.listdir(self.folder()))

    def test_gz_copy_equals_the_source(self):
        t = self.plain()
        self.pack(t)
        with open(self.chat_path(), "rb") as f:
            source = f.read()
        with gzip.open(os.path.join(self.folder(), "transcript.jsonl.gz")) as f:
            self.assertEqual(f.read(), source)

    def test_transcript(self):
        t = self.plain()
        t.queued(1.5, "typed during work")
        t.question(1.2, "Which colour?", "blue")
        t.reply(1, "", blocks=[{"type": "tool_use", "id": "a", "name": "Agent", "input": {"description": "count nails"}}])
        self.put(t)
        out = self.run_tool("transcript", "--session", SID).stdout
        self.assertRegex(out, r"L1 aaaaaaaa \d{4}-\d\d-\d\d \d\d:\d\d:\d\d USER: Please build a birdhouse")
        for line in ("ASSISTANT: I will build it.", "USER: typed during work", "USER (answer): blue",
                     "ASSISTANT: [asked: Which colour? | options: red / blue]",
                     "ASSISTANT: [started a helper: count nails]"):
            self.assertIn(line, out)
        dest = os.path.join(self.tmp, "windows")
        r = self.run_tool("transcript", "--session", SID, "--out-dir", dest, "--part-bytes", "150")
        self.assertIn("talk-02.txt lines=", r.stdout)
        joined = "".join(self.read(dest, n) for n in sorted(os.listdir(dest)))
        self.assertEqual(joined, out)
        cut = self.run_tool("transcript", "--session", SID, "--reply-chars", "6").stdout
        self.assertIn("ASSISTANT: I will ...", cut)
