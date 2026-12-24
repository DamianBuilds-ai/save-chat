"""Compact boundaries in both key orders, and queue echoes labelled only when the delivery was really late.
All chats are made up."""
import datetime

from fake_chat import SID, Case, Transcript


def iso(when):
    return when.strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (when.microsecond // 1000)


class CompactOrder(Case):
    """The boundary line is found whichever order its keys come in, and a second save starts there."""

    def chat(self, old_order):
        t = Transcript()
        t.user(9, "before the compact: use oak wood")
        t.reply(8.5, "Oak it is.")
        t.compact(7, old_order=old_order)
        t.user(5, "after the compact: add a perch")
        t.reply(4, "Perch added.")
        self.put(t)
        return t

    def check_second_save(self, old_order):
        self.chat(old_order)
        self.run_tool("start", "--session", SID)
        r = self.run_tool("pack", "--session", SID)
        words = self.read(self.folder(), "words.md")
        self.assertIn("after the compact: add a perch", words)
        self.assertNotIn("before the compact", words)
        self.assertIn("starts at the last compact", r.stdout)

    def test_real_key_order_boundary_starts_the_next_save(self):
        self.check_second_save(old_order=False)

    def test_older_key_order_boundary_still_starts_the_next_save(self):
        self.check_second_save(old_order=True)


class QueueEcho(Case):
    """A queue entry and its delivery: labelled only when the delivery came 1 second or more later."""

    def chat(self, gap_ms):
        base = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0) - datetime.timedelta(minutes=30)
        t = Transcript()
        t.user(40, "first message about the roof")
        t.reply(39, "Roof noted.")
        for body, when in (
                ({"type": "queue-operation", "operation": "enqueue", "content": "also make the door round"}, base),
                ({"type": "user", "message": {"role": "user", "content": "also make the door round"}},
                 base + datetime.timedelta(milliseconds=gap_ms))):
            t.count += 1
            t.entries.append(dict(body, uuid="%s0000000-0000-4000-8000-%012d" % (t.prefix, t.count),
                                  timestamp=iso(when)))
        t.reply(1, "Door noted.")
        self.put(t)
        self.run_tool("start", "--session", SID)
        self.run_tool("pack", "--session", SID)
        return self.read(self.folder(), "words.md")

    def test_delivery_40_ms_later_is_not_labelled(self):
        words = self.chat(40)
        self.assertIn("also make the door round", words)
        self.assertNotIn("typed while the chat was working", words)

    def test_delivery_5_seconds_later_is_labelled(self):
        words = self.chat(5000)
        self.assertIn("(typed while the chat was working)\nalso make the door round\n", words)
        self.assertEqual(words.count("also make the door round\n"), 1)
