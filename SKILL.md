---
name: save-chat
description: Save this chat's exact words and checked notes so it can carry on after /compact. Use when the person says "save this chat", "save the chat before I compact", "finish the save", or asks to save before a compact or a break (also just after a compact). Not when they are only talking about saving.
allowed-tools: Read, Write, Edit, Agent, Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/save_chat.py" *)
---

# save-chat

THIS chat carries on afterwards. You save what the person said, what you replied, and notes that have been tested.

If python3 is missing or the script fails, stop and show the person the error. Never write a save by hand.

Run the script only in this form, with no redirects or pipes: `python3 "${CLAUDE_SKILL_DIR}/scripts/save_chat.py" <cmd> --session ${CLAUDE_SESSION_ID}`

## Always
- Never compact for the person. Never restart, re-send or kill a running job.
- Change files with Read, Write and Edit only: no shell commands for that and no git commands. The script says what git does.
- Saved words are private: never copy them into a file git tracks, a message to anyone, or a helper brief (give paths).
- What the person wants comes from their words, never from a reply. "Done" only where a file or a message proves it. Times come from the clock or the script, never guessed.
- "could", "might", "maybe", "I think" means `LEAN` or `OPEN`.
- Labels, from the person's own words only. `DECIDED` needs their quote and their yes on the same line. Otherwise `LEAN` or `OPEN`. "For now" or "just this run" is `NOW-ONLY`, with when it ends. Your own ideas are marked "chat's idea" until they agree. Keep every option that is still alive.
- After a compact already happened, this still works: the transcript holds the words. If this chat has no finished save yet, add `--since 2020-01-01` to `pack` to take the whole chat, or give a later start time. If it has one, leave `--since` out.

## Steps, in this order
Start every helper below with `model: "sonnet"` and `run_in_background: false`, and wait for its result in the same reply. Without a model named, a helper runs on this chat's model, which can cost about twice as much. A background helper ends your turn, and this skill's permission ends with it, so every later step would ask the person.

1. `check`. On `STALE`, stop and say so. If it shows an unfinished save of this chat, finish that one first, from its first step not done, and do not run `start`. It stays this chat's even if another chat set it aside. If it belongs to another chat, say so and ASK the person before setting it aside; only on their yes, run `start --set-aside` in step 2 (exit code 7 from `pack` or `finish` means the same). If the size says "due", say so, carry on with this save, and offer another at each natural pause after it. If it says "cannot wait", tell the person that now.
2. `start`. It makes the next numbered folder with `notes.md`, carried forward from the last save. Never edit an older folder. Leave line 2 (IN PROGRESS) alone.
3. Write `notes.md`, 80 lines at most, under its headings, BEFORE `pack`. Delete the `<!-- -->` comment under each heading you fill. Include what only you can still see: facts seen only in tool output (ids, paths, settings, numbers and what they were measured on), why a call was made, limits set for a run, jobs running or finished, and what a helper's report did not cover.
4. `pack`. Keep every path it prints (big files continue in `-part2`), and its `covers` and `UTC to` times.
5. Read every words part in full with Read (if a file comes in pages, read on with `offset` to the end). Go ask by ask: done, running or open. Complete the notes. If there is an older save, compare with its `notes.md`: every line that went must be done or moved, not dropped.
6. Census. Run `transcript --out-dir "{save folder}/talk"`, then start a FRESH helper with this brief and real absolute paths:
   > Use only Read, Write and Edit. Read every one of these files in full with Read (if a file comes in pages, read on with offset): {talk files}. Number EVERY ask, question, decision, idea, dislike, correction and promise, each with its line id, a short exact quote, whose it was, its status (DECIDED, LEAN, OPEN, DONE, REJECTED) and the answer given. Also list things the person has not been told, and results only helpers saw. Write that list to {folder}/census.md.
   > Then, from the talk, write 10 questions to {folder}/questions.md and their answers to {folder}/key.md. Favour status, reasons, limits, open options and corrections.
   > Only now open {folder}/notes.md. Return what is missing, stale, contradictory, or stated with more certainty, fewer options or another owner than the person's words.
7. Read `census.md` back. Fix every miss, in the person's words and no surer than they were.
8. Test. Start another FRESH helper:
   > Use only Read, Write and Edit. Read ONLY {folder}/notes.md and {folder}/questions.md. Write an answer to all 10 in {folder}/test.md ("not in the notes" beats a guess). Only then open {folder}/key.md, mark each answer in test.md, and return the score and the missed question numbers.
9. If anything was missed, fix the notes, then start a SECOND fresh helper. You never mark your own fixes.
   > Use only Read, Write and Edit. Read ONLY {folder}/notes.md and {folder}/questions.md. Answer only questions {numbers} in {folder}/retest.md. Only then open {folder}/key.md, mark them, and return which are right.
10. Pass is 10 of 10. If still short, fix and use a new helper again, three rounds at most: then stop, name the questions that still fail, and ask the person. Log the real score with `gate --score "first 8/10, re-test 10/10"` (or `"first 10/10"`). It writes the line into `notes.md`; never type it. Re-test means right out of all 10. If helpers cannot start, say so, write no score, do not claim a pass: the save stays unfinished, and any resume prompt you give says "notes not tested".
11. `gate`. Fix every FAIL and run it again; if the notes changed, a fresh helper tests before `gate --score`. Then `finish`.
12. Report, short: size (the script's figure, with its "counted at the last reply" meaning: anything read since is not in it), time span covered, how many of their messages were saved and the time of the last, score before and after, asks done / running / open (name each open one), anything unsure. Then the two blocks below. Last line, always: "Paste the /compact before you step away: a big chat left for about an hour costs extra to come back to."

## The two paste blocks
```
/compact Keep: the paths of notes.md and every words and replies file in {folder}, every decision in my words, key results, what I said not to do. Drop tool output, diffs, listings and helper reports.
```
Resume prompt. This text may be gone after the compact, so the prompt must stand alone: fill every `{...}` with real values and absolute paths (`{project folder}` is the folder that holds `.save-chat/`), one path per line, and write both commands out in full with the real script path and session id. Look both blocks over before you print them: no `{...}` or `${...}` may be left.
```
Resume after compact (save {NNN}). In order, before answering:
0. Run: python3 "${CLAUDE_SKILL_DIR}/scripts/save_chat.py" late {number} --session ${CLAUDE_SESSION_ID} --project "{project folder}"
   It should end "end of late messages". If the output is cut, run the same script with: transcript --since {UTC to} --out-dir "{folder}/late" --session ${CLAUDE_SESSION_ID} --project "{project folder}" , then Read each file it lists.
1. Read each of these IN FULL with Read, not with shell commands (if a file comes in pages, read on with offset to the end): {folder}/notes.md, {every words part}, {every replies part}, {folder}/census.md
2. Check that every running job is really alive. If it had a timer, look whether that timer is still set, and set it again only if it is gone. Read the result of any that ended. Do not start one again.
3. Check the live facts in the notes again before repeating them or starting a run.
4. If sources differ: the transcript beats all, then my own words, then the newest note. Tell me about the difference. Search the transcript copy or run transcript before saying "I don't know".
5. Tell me in 5 lines: where we are, what is running, what I asked for that is still open, the time of my last message before this one, the context size now, taken from this command and not guessed: python3 "${CLAUDE_SKILL_DIR}/scripts/save_chat.py" check --session ${CLAUDE_SESSION_ID} --project "{project folder}"
Then stop and wait for my go before the next steps.
Must not do: {list}
Nothing paid, destructive or sent without my yes.
```
If `/compact` fails with an error, try the same resume prompt in a new chat.
