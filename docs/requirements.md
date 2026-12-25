# Yonder: Requirements

**Version 0.2 · 24 December 2026**

Converted from the Journey v2 Requirements (version 0.2, 4 December 2026), once, as agreed in DEC-12. What the app does in detail is in [How It Works](how-it-works.md).

---

## Why

To plan, explore and record the things I want to do, see and achieve, **map first**, without the slow-to-change app Journey v1 became. Small changes stay small and easy to understand (DEC-01).

## Who

| Person | Level | Uses it to |
|---|---|---|
| Me | Owner | Capture places and goals, explore them on the map, record what I did, see progress |
| Family or friends (if invited) | View only | Browse and search; never change anything (HOW-18) |

## The idea in one line

**Plan with Waypoints, record with Activities, work everything else out.** A Waypoint is something I want to do; an Activity is something I did. Whether a Waypoint is done, and later a Challenge's progress, is always worked out from the Activities linked to it, never typed in twice.

---

## Scope

### MVP

Two epics (D-YON-001).

**First: Waypoints on a map** *(yonder alone, on the laptop, sample data)*

- Waypoints with a title, optional description, optional links and an **optional location** (HOW-01 to HOW-05)
- The map: located records as markers, clusters, popups, the same records in a list, filters, and it remembers where I was (HOW-08 to HOW-11)
- Activities: dated records of what I did, with an optional location, linked to none, one or several Waypoints (HOW-06, HOW-07)
- A Waypoint is done when enough Activities are linked to it, with a manual override (HOW-04)

**Second: Ideas and AI** *(after the starter's AI foundation and web page → record)*

- Ideas, captured with a title alone or from a pasted web page link (HOW-13, HOW-14)
- AI that proposes new or changed Waypoints, Ideas and Activities; I confirm every change (HOW-16)

### Next

- Challenges and their progress (HOW-15)
- Nearby search, by a chosen place or my phone's location (HOW-12)
- Photo and reference links on Activities, in order; searching Activity history
- Routes and recorded tracks from GPX files (HOW-20)

### Not now

Moving data from Journey v1 · uploaded photos (links only) · awards or scores for Challenges · AI that searches the web or remembers past conversations · creating records by tapping the map (forms only).

---

## Quality expectations

- Works well on a phone, in the browser; capturing a Waypoint takes a few taps.
- **Location is optional everywhere.** Nothing needs a made-up map point; records without one are still found by search and lists.
- When a location is given it is valid: a missing location and a wrong one are never confused, and wrong coordinates are never saved silently.
- The map has a list alternative for everything it shows, and symbols that don't rely on colour alone.
- Unsaved edits are never lost without a warning.
- Activities are history: removing or archiving a plan never deletes what I actually did.
- The app works fully with the AI switched off.
- Every "done" and every progress figure can be traced back to the Activities behind it.

---

## Traceability

| Journey v2 | Now |
|---|---|
| FR-01, R-P1-01, DOM-05 | HOW-01, HOW-04, HOW-05 |
| LOC-01, DOM-06, R-P1-02 | HOW-02, HOW-03 |
| FR-02, FR-03, FR-06, R-P2-01, R-P2-03 | HOW-08 to HOW-11 |
| R-P2-02, R-P2-04 | HOW-11, HOW-12 |
| FR-04, DOM-02, R-P3-01 | HOW-06, HOW-07 |
| R-P1-03 | HOW-03 (unsaved edits) |
| FR-08, DOM-03, R-P5-01, R-P5-02 | HOW-13, HOW-14 |
| FR-07, DOM-01, DOM-04, R-P4 | HOW-15 |
| AI-01, AI-02, R-P0-05 | HOW-16 |
| FR-05, R-P0-01 | HOW-18 (starter Sign-in) |
| FR-10, R-P0-02, NFR-06 | HOW-19 (starter import/export, Azure backups DEC-93) |
| R-P0-03 | HOW-17 |
| FR-09, R-P6 | HOW-20 |
| NFR-01 to NFR-05, NFR-08, NFR-09 | The starter: architecture, checks, deploy, $100/month budget |
| NFR-07 | Map spike: test with a realistic number of records |
