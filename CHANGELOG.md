# Changelog

## 1.0.1 - 2026-12-28

- A message typed after a save and before a compact is now in the next save.
- A test score no longer counts after the notes changed; gate --score writes it.
- Comment marks in your own words no longer hide lines from the DECIDED check.
- Temp files left by a stopped run are now cleaned up when you save or resume.
- The page for reporting a problem links to the known limits first.

## 1.0.0 - 2026-12-25

- First version. Saves your exact words, the chat's replies, your notes and a copy of the transcript before /compact.
- Notes are kept in numbered folders inside the project, under .save-chat, readable only by you and kept out of git.
- Prints what you said after a save, and the talk as readable lines.
- A small check on the notes before a save counts as finished.
- A half-done save keeps its first start and belongs to the chat that started it.
- The size line says it was counted at the last reply, so anything read since is not in it.
- Starting a save says whether git ignores its folder, or the project is not a git project.
- The skill's instructions ask helpers and the chat to use only Read, Write and Edit for files, and to wait for the person's go after a resume.
- A later save starts at the last compact, so saves do not keep growing.
- Messages are only marked "typed while the chat was working" when they really waited.
- Helpers run on Sonnet, whatever model the chat runs on.
- After a compact, a timer is set again only if it is gone.
- The report ends with a reminder to compact before a break.
- A typed message is never dropped because it starts like machine text, for example "Caveat: ...".
