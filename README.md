# save-chat

Long Claude Code chats get shortened, by `/compact` or by themselves when they fill up. After that, Claude can lose track of what you said.

save-chat is a small free skill that saves your exact words and checked notes first, so the same chat can carry on.

## What it does

- Saves what you said, word for word, including messages typed while Claude was working.
- Saves Claude's replies, word for word.
- Has Claude write short notes: next steps, what you decided, what is still open, what is running.
- Checks the notes: a fresh helper reads the talk and looks for anything missed, then 10 questions are answered from the notes alone.
- Gives you two things to paste: a `/compact` line, then a resume prompt for afterwards.

It never runs `/compact` for you.

## When it is worth it

For most chats, plain `/compact` is enough. It is cheaper and leaves a smaller chat.

As a rule of thumb, with a window of 1,000,000 tokens, use save-chat **from about 350,000 tokens**, or sooner if you talked a lot, changed your mind a lot, or made early decisions that still matter.

We tested both on copies of the same chats, asked the same questions afterwards, and had them marked without saying which was which:

| Chat | Words said, both sides | save-chat | plain `/compact` |
|---|---|---|---|
| Practice chat, 150,000 tokens | about 7,800 | 15 of 15 | 15 of 15 |
| Practice chat, 311,000 tokens | about 3,700 | 24 of 24 | 22 of 24 |
| Real chat, 308,000 tokens | about 13,900 | 24 of 24 | 18.5 of 24 |
| Real chat, 536,000 tokens | about 13,700 | 24 of 24 | 20 of 24 |
| Real chat, 754,000 tokens | about 48,800 | 24 of 24 | 17 of 24 |

What `/compact` dropped was mostly from the beginning of the chat, and it mostly said "not sure" rather than getting it wrong. It seems to depend more on how much was said than on size: the 311,000 and 308,000 chats are the same size, but far more was said in the second one.

These are few tests: one run each at low effort, made-up people in the practice chats, 15 easier questions for the first chat (with those, the second one was a tie too), one model, and the real chats are all from one person. The 308,000 one is the first part of the 754,000 one.

## Install

You need a Mac or Linux, Claude Code, and Python 3.9 or newer (`python3`). There is nothing else to install.

```
git clone https://github.com/DamianBuilds-ai/save-chat ~/.claude/skills/save-chat
```

Then start a new chat.

No git? On the GitHub page use Code, then Download ZIP, and put the unpacked folder at `~/.claude/skills/save-chat/`. The folder must be named `save-chat`. If you use `CLAUDE_CONFIG_DIR`, put it in the `skills` folder there.

To update later, run `git -C ~/.claude/skills/save-chat pull`, or download it again.

## How to use it

In a chat, say "save this chat" or "save the chat before I compact". When it is done, paste the first block, wait for the compact, then paste the second.

**Going for a break? Save and compact before you go, not when you come back.** After about an hour away, Claude has to load the whole chat again, and in a big chat that alone uses several percent of a five-hour session on a Pro plan.

If a save was stopped halfway, say "finish the save".

Already compacted? You can still save: the transcript keeps the words. A save normally starts at the last compact, or where your last save ended if that was earlier. A half-done save keeps the start it had, even if a compact happens before you finish it. To go further back, ask for it with `--since` and a date or time, for example `--since 2026-01-31`.

Older chats work too, as long as Claude Code still has the transcript. By default it deletes old transcripts after about 30 days.

The size warning assumes a window of 1,000,000 tokens: "due" at 45%, "cannot wait" at 90%. If yours is different, set `SAVE_CHAT_WINDOW`.

If you use `CLAUDE_CONFIG_DIR`, the script looks for transcripts there.

## What it costs

A save is not free. It keeps a lot on purpose, so it is a bit bulky for now: about 25 to 40 steps, and Claude goes back over the whole chat at every step. The longer the chat, the more a save costs.

On a Pro plan, with Sonnet, a save, the compact and reading it back used about:

| Chat | save-chat | plain `/compact` |
|---|---|---|
| 65,000 tokens | 3 to 4% of a five-hour session | not measured |
| 308,000 tokens | 14% | 4% |
| 536,000 tokens | 21% | 8% |
| 754,000 tokens | 30% | 10% |

The three big ones were opened after a long break, which costs extra. A save took 3 to 4 minutes, plus about a minute for the compact and reading it back.

To keep it low:

- Use it only where it helps (see When it is worth it).
- The helpers run on Sonnet, so they stay cheap when your chat runs on a bigger model.
- Save at a natural pause, before the chat gets huge.
- Save and compact before a break, not after it (see above).

Making a save cheaper is the next thing on the [roadmap](ROADMAP.md).

## What is saved, and where

Everything goes into `.save-chat/` inside your project (the folder the chat was started in), one numbered folder per save:

- `notes.md` - the checked notes
- `words.md` - your words
- `replies.md` - Claude's replies
- `transcript.jsonl.gz` - a compressed copy of the transcript
- the talk in readable form and the files from the check

Large files continue in `-part2` and so on. Each save carries the notes forward and leaves older folders as they were.

These files are private. The folder has its own `.gitignore` so git skips it, and it works without git. If git would still track a file, the script refuses to write it and says why.

## Limits

- The transcript format is internal to Claude Code and can change with any update. If it does, this may stop working.
- `/compact` does the shrinking. This only saves what gets read back in.
- Reading the save back uses room in the chat, because your words are read in full. In our tests the chat was 53,000 to 183,000 tokens afterwards, against 19,000 to 26,000 for plain `/compact`.
- The check uses some of your usage.
- Nothing runs automatically. You ask for each save, and nothing reloads the notes by itself after an automatic compact.
- A passed check means 10 questions could be answered from the notes. It does not prove the notes hold everything.
- Pictures are not saved, only a mark where they were.
- A save adds about 25,000 to 47,000 tokens to the chat before the compact, so do not wait until the chat is full.
- Only git is told to skip the saves. Cloud sync, zips, backups and Docker builds take them along, with anything Claude printed in the chat, passwords and keys included.
- Pasted text over 1500 characters is shortened in `words.md`. The full text stays in the transcript copy.
- Two chats in one project share the save numbers, so save one at a time. An unfinished save can only be continued by the chat that started it, even after another chat has set it aside. Another chat is asked to set it aside first, which leaves its folder as it is.
- Reopening a chat can sometimes make a copy. The script follows it to the newest one.
- Windows is not tested.

## Tested on

Claude Code 2.1.358. The script's tests have run green on macOS (Python 3.9 and 3.15) and on Linux (Python 3.12, and 3.13 in a clean container).

On macOS with Claude Code 2.1.358 and a real `/compact`:

- practice chats of 3 to 49 messages, two of them in a normal chat window, with messages typed while Claude was working, a background job running through the compact, and one chat saved twice
- copies of three real work chats, 308,000 to 754,000 tokens, without a screen

Every typed message was saved in every test. They ran on Sonnet, except one small chat on Opus, where the helpers ran on Sonnet as they should.

Not tested yet: a real chat on Linux, Windows, more than two compacts in a row, and other people's chats.

## Permissions

- When a save starts, Claude Code asks once if it may use the skill. That covers what a save needs: reading and writing its files, helpers (sub-agents), and running its one script with python3. If it asks again during the save, it is safe to say yes to its own files in `.save-chat/` and its own script. You do not need to switch any permission checks off.
- After `/compact` that permission has ended, so Claude Code asks two more times, once for each script call in the resume prompt (`late` and `check`). Say yes to each.

## Run the tests

From this folder:

```
python3 tests/run_tests.py
```

The tests use made-up chats only.

## Remove a save

Delete its numbered folder, for example `.save-chat/001/`. To remove every save from a project, delete `.save-chat/`. To remove the skill, delete `~/.claude/skills/save-chat/`.

## If it breaks

Use the Issues tab on this page. Don't paste your saved chat there: those files hold your private words, and the page is public. Problems are fixed when there is time, with no promised dates.

## Support

As is. Issues are welcome, with no promises. What is planned is in [ROADMAP.md](ROADMAP.md). MIT license.

save-chat works on its own. It comes from [Atlas Method](https://github.com/DamianBuilds-ai/atlas-method), a way to run bigger projects in Claude Code.
