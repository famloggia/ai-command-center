# Iteration 079 — Next action and manual deadlines

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

The owner approved [#128](https://github.com/famloggia/ai-command-center/pull/128)
at f71f05c5ae8d8db9570db15669c5f7653afde336. The
[technical merge](https://github.com/famloggia/ai-command-center/commit/9c62997a706c53bdbc7b6487c6ef3225a5286513)
matched the approved tree. All 621 tests passed before publication and again
on fetched main. Only the four historical #52 exceptions were found.

## Decisions and limitations

[Implementation](https://github.com/famloggia/ai-command-center/commit/c296adbe43ad09f2606ca658244ab86a0a86ef66)
adds two optional fields to existing revisions. Next actions allow 512 UTF-8
bytes. Dates use DD/MM/YYYY and local Gregorian calendar days. See the
[Italian guide](../GUIDA-MAC.md). No migration or rewrite of previous records.

In scadenza covers today through day six inclusive. Scaduti covers earlier
dates. Both exclude completed, undated and unavailable cards. Saved values
appear below the name. Drafts leave counts unchanged. Date groups can be
narrowed with the existing search and menus. Total clears the group.
The app listens for day, activation and time zone changes. No reminders,
automatic state changes or external calendar integration.

## Reproduction on a Mac desktop

    python3 -m scripts.check_release
    python3 -m unittest discover -s tests -p test_mac_projects.py
    TZ=Europe/Rome /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_card

Five focused tests passed. A synthetic legacy record decoded with empty
new fields. Tests covered invalid dates, leap years, yesterday, today,
days six and seven, completed projects and a simulated day change across
the March daylight saving transition. Actual midnight was not observed.
Native automation entered both fields, saved, checked all nine counters,
reopened the record and verified the draft warning. It passed at default
size and in a separate 620 × 660 probe. [Evidence](evidence/079.json).
Next consider sorting by deadline with undated projects last.

## Reconciliation

Authenticated issue search returned 51 issues with #48, #52 and #90 open.
[Scoped progress](snapshots/079.json) remains 47/48 (97.9%) overall and
5/6 in R7. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, provider pilot, added spend,
data removal, license change, tag or release.
