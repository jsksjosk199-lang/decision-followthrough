---
name: decision-followthrough
description: Check open action items across Markdown meeting notes for missing owners, missing due dates, overdue actions, and duplicate tasks. Use when reviewing meeting follow-up or reconciling task checkboxes before sending minutes.
---

# Decision Followthrough

Run [followthrough.py](scripts/followthrough.py) with Python 3.10 or later on the notes in scope. Pass the user's review date as `--as-of YYYY-MM-DD`. If the user asks for a current check, use today's date in their timezone and state it in the report.

The checker recognizes single-line Markdown checkboxes of the form `- [ ] Title | owner=@person | due=YYYY-MM-DD | id=optional-id` and treats `[x]` as closed. If notes contain prose action items or another checklist format, stage a temporary copy with the supported syntax and keep a mapping to the original source lines. Use the documented assignee and deadline or leave a field unresolved.

Run `python <skill-dir>/scripts/followthrough.py meeting.md next-meeting.md --as-of YYYY-MM-DD --format json`. Exit `1` is a valid findings report. Exit `2` requires correcting inputs or confirming that the notes contain no supported checkboxes.

Report the open items with findings and quote source line numbers. Use the duplicate group locations to distinguish copied items from genuinely separate work. Preserve original assignments and dates unless editing is in scope.
