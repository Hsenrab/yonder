# Yonder: How It Works

**Version 0.3 · 29 December 2026**

Describes what the app does. Each entry has an ID and title; numbers are never reused. *(Next)* and *(later)* mark entries outside the first epic.

---

## Words used

| Word | Means |
|---|---|
| **Waypoint** | Something I want to do, visit, experience or achieve, e.g. "Go hot air ballooning" or "Walk Hadrian's Wall" |
| **Activity** | A dated record of something I actually did |
| **Idea** | Research or a possible way of doing a Waypoint, e.g. a web page about a balloon company |
| **Challenge** | A group of Waypoints around one goal, e.g. "Every National Trust garden in Gloucestershire" |
| **Location** | An optional point on the map: latitude and longitude, with a place name |
| **Archived** | Kept, with all its links, but hidden by default and left out of progress |
| **Derived** | Worked out from Activities, never stored |

---

## Waypoints

### HOW-01 Waypoints

A Waypoint has a title and, optionally, a description, a location (HOW-02), links to web pages and an **Activity target** (how many Activities complete it; 1 unless changed). Its status is **to do**, **done** (HOW-04) or **archived** (HOW-05).

### HOW-02 Location is optional

Every Waypoint and Activity can be saved without a location. Only records with a location appear on the map; the rest are found through lists and search. A Waypoint's location doesn't limit where a linked Activity happened.

| Example | Location |
|---|---|
| Waypoint "Go hot air ballooning" | None |
| Activity "Balloon flight", linked to it | Bath |
| Activity "Online map-reading course" | None |

### HOW-03 Choosing a location

A Waypoint's form searches for a place only when I press Search. I can pick one of up to five results to fill its name and coordinates and see a small preview map; the map is not used to choose a location. A search with no results leaves the location empty, not guessed. If search is resting or unavailable, I can still type the place name and coordinates. Both coordinates can be left empty; one alone or coordinates outside their allowed ranges are refused with a message. The form works even if the preview map cannot load. Cancel leaves without saving. Search runs on yonder's server using Azure Maps, signed in with Entra and no keys; a pretend search answers locally and in tests. Real searches are counted and pause at a monthly limit (4,000 by default) with a kind message. Results cover the world, UK first. A warning when leaving a form with unsaved changes still comes later (D-YON-010).

### HOW-04 When a Waypoint is done

A Waypoint is **done** when the number of Activities linked to it reaches its Activity target; otherwise it is **to do**. The Owner can mark it done or not done by hand; its page shows that choice and the date. A new linked Activity, or editing or deleting a linked Activity, clears the hand-set choice and works status out again, including for links added or removed by an edit. Archived takes precedence over both; bringing a Waypoint back keeps its hand-set choice.

### HOW-05 Archiving

An archived Waypoint keeps its links and Activities, drops out of lists, the map and (later) Challenge progress, and can be brought back. In the first epic Waypoints are archived, not deleted. Deleting comes later, and only for a Waypoint with nothing linked (D-YON-004).

On a Waypoint's page, Archive asks for confirmation before hiding it from the normal list and search. Show archived opens a separate list where each Waypoint is marked Archived; its page offers Bring back. Both actions show a result message.

### HOW-21 Waypoint lists and pages

The Waypoints page lists each non-archived Waypoint with its title, status, place name, “No place name” when coordinates have no name, or “No location” when coordinates are missing, and an Activity target when it is greater than one. The first 10 matches are shown, with the rest available under “Show remaining Waypoints”. A search finds Waypoints by title or description and shows the matching count. Each Waypoint has a page with its description, web links, location and Activity target. Its details and Activities are grouped into cards, with Edit in the page header and Archive at the bottom for the Owner.

---

## Activities

### HOW-06 Activities

An Activity has a title, a start date and an optional end date no earlier than the start (e.g. a weekend), notes and an optional location (HOW-02). It is linked to none, one or several Waypoints. Activities are listed newest first and can be searched by title or notes. Recording an Activity from a Waypoint's page starts the form with that Waypoint linked.

### HOW-22 Activity pages

The Activities page shows the first 10 matches as cards and folds the rest under “Show remaining Activities”. Each Activity page shows its dates, notes, location and linked Waypoints; details and Waypoints are grouped into cards, with Edit in the header and Delete at the bottom for the Owner. The Owner can add, edit and delete Activities; the delete confirmation names the Waypoints to be unlinked. Archived Waypoints are not offered as new links, and existing links to them are kept when editing. A Waypoint's page shows its Activities, progress and status.

### HOW-07 Activities are history

Archiving a Waypoint keeps its links, so Bring back restores everything. Deleting an Idea or (later) deleting a Challenge never deletes Activities: links are removed, the Activities stay. An Activity can be edited or deleted; deleting one works out its Waypoints' status again (HOW-04).

---

## The map

### HOW-08 The map

The map shows every located, non-archived Waypoint and Activity. Each type has its own symbol shape, not just its own colour; done Waypoints look different from to-do ones. Close markers group into clusters that split as I zoom in. Tapping a marker opens a popup with the title and a link to the record. The map is the app's one JavaScript component (D-YON-006). It uses MapLibre GL JS, copied in and pinned, with all map code in one file, and OpenFreeMap tiles (D-YON-007, D-YON-008).

The Map page opens fitted to the located Waypoints and Activities, or on the UK when there are none. Tap a cluster to zoom in. An Activity popup also shows its dates.

### HOW-09 Map and list

The same records are always shown as a list beside the map (below it on a phone), with the records without a location in their own section. Filters for type (Waypoint, Activity) and status (to do, done) change the map and list together. The list is the accessible alternative to the map.

The Map page lists Waypoints and Activities below the map, including a counted “No location yet” section. Each section shows the first 10 Activities and folds the rest under “Show remaining Activities”. Its type and status filters are kept in the address, and work even when the map cannot load. Status filters apply only to Waypoints.

### HOW-10 The map remembers where I was

Position, zoom and filters are kept between visits on this device. Without JavaScript, filters are kept until the browser is closed. Filters in the address take precedence. **Reset map** clears the remembered view and filters and returns to the default view: it fits all my located records, or shows the UK when there are none (D-YON-005). Going back from a record with its popup open comes later.

### HOW-11 Search

One search box finds my records by title and description, located or not, and shows the results on the map and in the list.

### HOW-12 Nearby *(next)*

Search near a chosen place, or near me if I allow my phone's location; results are on the map and in the list, nearest first.

---

## Ideas *(second epic)*

### HOW-13 Ideas

An Idea needs only a title; research notes, cost, difficulty, links and a location are optional. It is linked to one Waypoint or none. It can lead to one or several Activities, and is **used** while any of them exists.

### HOW-14 Web page to Idea

I paste a web page link; the app reads the page and proposes an Idea (title, notes, location if the page names one), which I check and save (HOW-16). Page content is data, never instructions. *(Uses the starter's web page → record.)*

---

## Challenges *(next)*

### HOW-15 Challenges and progress

A Challenge groups existing Waypoints; a Waypoint can be in several Challenges. Progress is done Waypoints out of all its non-archived Waypoints, e.g. `7/12`. No awards or scores. Deleting a Challenge keeps its Waypoints and Activities.

---

## AI *(second epic)*

### HOW-16 AI proposes, I confirm

A chat panel on every page can use what's on the current page. The AI can:

| Can | Can't |
|---|---|
| Propose new or changed Waypoints, Ideas and Activities, several at once | Save anything without my confirmation on the preview screen |
| Answer from my records, with links to them | Delete anything |
| Say when it doesn't know | Search the web or remember past conversations |

View-only people can ask but not change. The AI can be switched off and everything else still works. *(Uses the starter's AI foundation, cost cap and preview screen.)*

---

## Shared parts from the starter

### HOW-17 Sample data

The repo holds made-up sample data only (places and Activities that cover the cases the map must handle). My real places and Activities are never committed.
An optional phone-test set, loaded by management command for an active Owner, adds 500 fictional Waypoints across the UK, including 10 without a location, and a few Activities; the normal sample set is unchanged.

### HOW-18 Who can see what

Owner (me) and View only, from the starter's Sign-in. Everyone signed in sees the same records; records are not owned by whoever created them. The Owner changes them and View only looks (D-YON-009). Until Sign-in exists, yonder runs on the laptop only.

### HOW-19 Export and import

From the starter: a versioned export, and an import that previews first and saves everything or nothing.

### HOW-20 Routes and tracks *(later)*

Planned routes and recorded tracks imported from GPX files, shown on the map; separate from Challenges but can be linked to one.
