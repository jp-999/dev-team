# Office view (local frontend)

A zero-install, pixel-art view of the AI dev team as a living office. The focal point is simple:
**everyone is on the work they've been assigned**. Each person shows their current activity and a
progress fill at their desk, and gets pulled into stand-ups, reviews, chapter syncs and the decision
council. People talk within and across squads, and the activity feed logs it all.

Everything on the floor is a **simulation**: tickets, meetings and shipping are made up as it runs.
With AI replies on, the person you instruct answers through your own Claude (or Hermes). Replies run
in a private temp folder outside your repo: Claude with no tools, Hermes with your own Hermes tool
settings.

## Run it

**Option A: just open the file** (no server, AI replies are off):

```
open office/index.html        # macOS
```

**Option B: local server with real AI replies:**

```
python3 office/server.py
# then open http://localhost:8011/
```

Under **Instruct the team**, open **AI replies** to choose where replies come from: your **Claude
plan** (through Claude Code), a **Claude API key** (billed per message), or **Hermes Agent** (ChatGPT,
Grok, Gemini, ... by plan login or API key), plus the Claude model and thinking level, or the Hermes
provider and model. If the main choice fails, the fallback chain (default: ChatGPT plan → Grok plan →
Gemini) takes over. Defaults come from `office/.env` (copy `office/.env.example`). Full setup: the
main README, section 8. Self-check: `python3 office/test_server.py`.

## What you'll see

- **Six squad rooms:** Leadership, Team Atlas, Team Nova, Team Orion, Platform and Upskilling (L&D),
  each tinted in its squad color, with desks and its own stand-up table. Plus a shared **All-Hands**
  room and the **Cafeteria**.
- **33 people**, each with a name, role, chapter and years of experience. Shirt color = chapter
  (Product, Design, Architecture, Engineering, Quality, Platform, Enablement); the Legend explains
  both color axes.
- **Status pills** above working people, filled with their ticket's progress. Your own requests get a
  blue outline, and a finished ticket flashes green ("done DT-131"). On small screens pills shrink
  to status dots until you zoom in.
- **Meetings:** stand-ups, design and architecture reviews, chapter syncs, lunch, the Upskilling
  research cycle (every 12 sim-hours) and the **decision council**. The room gets an amber outline
  and a chip naming the meeting while it runs.
- **Talk:** envelopes fly between people, a dotted line links the two who are talking, and the feed
  logs the line.
- **Day and night:** the floor darkens in the evening (monitors and room lights glow), and each day
  ends at 23:00 with a recap line.
- **Stats bar:** how many people are working, reviewing, testing, in meetings or on break, and how
  many tickets shipped today.

## Controls

- **Pause / Run** (or Space) freezes everything: motion, message deliveries and AI calls. **Speed**:
  1×, 2× or 4×. The clock shows the day and the sim time.
- **Highlight** a squad or a chapter: everyone else is dimmed, not hidden.
- **Stand-up** calls a stand-up for the squad named on the button (the highlighted squad, else the
  open squad card, else the next in the rotation). **Council** convenes the leadership council.
- **Approvals:** a council decision waits for your sign-off. Click Approvals to approve it; without
  a click it is auto-approved after 2-3 sim-hours. **Improvements** counts the practices the
  simulated Upskilling team has adopted (the real cycle is `scripts/upskill.py`).
- **Zoom** the floor with − / + / Fit, the + − 0 keys, the mouse wheel or a pinch; drag to pan
  while zoomed in, and double-click a room to zoom to it.
- **Inspect:** click anyone or any room, on the floor or in the side panel (Tab and Enter work too).
  Esc or "← Everyone" goes back to the roster. Hovering a name in the roster or the feed rings that
  person on the floor.
- **Activity feed:** filter it to your own lines, decisions, shipped work or meetings.
- **Instruct the team** sits at the bottom of the side panel (right under the floor on narrow
  screens). Pick a squad, a person or everyone, type the instruction and send; it becomes their
  task. If they're already on one of your requests it waits for them, unless you tick **Urgent**,
  which interrupts it. The status line under the input shows delivered → replying → the reply (or
  why it failed, with Retry in the feed). Messages sent while paused wait and go out on Run.
- **AI replies** (below the composer) holds the reply settings; the summary line says what is in use.

## Customize

Everything is data-driven:

- [`data.js`](data.js): `PEOPLE` (names, roles, squads, experience, bios), `CHAPTERS`, `TEAMS`,
  `TASKS_BY_ROLE`, `SAY` (the chatter), `DECISIONS` (the council's questions) and the upskilling
  content.
- [`office.js`](office.js): `ROOMS_DEF` is the floor plan (tile coordinates on a 56×36 grid of
  16 px tiles), `DOORS` the doorways, `ACTIVITIES` the activity words.

> This is a local **simulation** for now. It's structured so it can later be driven by the real
> `.devteam/` blackboard (live task status from actual agent runs) instead of the simulated loop.
