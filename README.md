# Decision Followthrough

Before you send out meeting notes, check who owns each open action and when it is due. Decision Followthrough reads Markdown checkboxes across one or more notes and returns a dated punch list with source lines.

**Runs offline with Python 3.10+.** Use the standalone CLI or install the included [Agent Skill](skills/decision-followthrough/SKILL.md) in a compatible agent.

## Try it

```sh
python skills/decision-followthrough/scripts/followthrough.py examples/operations.md examples/followup.md --as-of 2026-04-14
```

The sample returns exit code 1. It finds `Confirm venue` without an owner, `Share access guide` without a deadline, and an overdue action with duplicate entries across both notes. A closed action and an action due on the review date produce no alerts.

Add `--format json` for action rows, source locations, grouped duplicates, and the explicit review date. The command reads the notes in place. Keep reports local when notes contain information you cannot share.

## Mark up an action

```md
- [ ] Send the supplier brief | owner=@mira | due=2026-04-14 | id=supplier-brief
- [x] Confirm launch date | owner=@lee | due=2026-04-12 | id=launch-date
```

- Place each action on a single line. Use a Markdown checkbox and a short title.
- Add metadata with spaces around each pipe. `owner` is free text and `due` is an ISO calendar date. Give recurring actions distinct optional `id` values.
- Pass only notes you want to reconcile together. IDs match case-insensitively across notes. Among tasks without IDs, titles match after Unicode normalization, case folding, and whitespace collapse. A duplicate group includes all locations if at least one item is open.
- Open entries require an owner and due date. The review date itself is on time. Blank fields and common placeholders such as `TBD` count as missing.

Coverage includes single-line unordered checkbox syntax with up to three leading spaces. The checker skips fenced code and HTML comments. Convert ordered lists, deeper indentation, or actions embedded in prose to the supported format before auditing. Calendar comparisons use dates you supply.

## Exit codes

| Exit | Meaning |
| --- | --- |
| `0` | At least one action was found and all checked actions are clear. |
| `1` | The report contains findings. |
| `2` | Input is unreadable or invalid, or it contains no supported actions. |

Run the included tests with `python -B -m unittest discover -s tests -v`.
