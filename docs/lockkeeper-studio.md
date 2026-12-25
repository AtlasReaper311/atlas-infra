# Lockkeeper studio view

A read-only canal page over real estate state. It is a viewer only: no write route, no merge or deploy authority, and no token that can write.

## What is real

| Element | Source |
|---|---|
| Weather (fair, storm, fog) | atlas-notify `GET /notify/status` |
| Boats | Open pull requests by AtlasReaper311, placed in a lock from GitHub check runs |
| Drawer | atlas-notify `GET /notify/drawer`, fixed entries hidden |
| Recent events | atlas-notify `GET /notify/recent` |
| Deploys | The same atlas-notify feed, filtered to deploy events. A deploy notify never saw is missing |
| Incidents | atlas-blackbox `GET /blackbox/incidents` |
| Model promotion coverage | `policy/model-promotion-coverage.json` on atlas-infra main: declared eval case files and promotion records per capability. Not test results |

A source that cannot be read becomes fog, never a failure.

## What is not connected

Night Shift crew status (no engine repo or feed exists), model eval run results (the eval harness is private with no public feed), and deploy workflow runs (deploys come from the notify feed). The page lists these under "Not connected yet". Nothing is drawn for them.

## Run it on SPECULAR-CORE

```
python3 scripts/lockkeeper/server.py --host <tailscale-ip> --port 8787
```

Binding every interface is refused unless `--allow-any-interface` is given. Open `http://<tailscale-ip>:8787/` from a device on the tailnet.

Optional environment:

- To pick up a new version, pull atlas-infra main in the checkout and restart the scheduled task that runs `server.py`. Nothing else changes.
- `LOCKKEEPER_GITHUB_TOKEN`: a read-only fine-grained token so private repositories show. Without it only public repositories appear. Enter it interactively, never in a file in the repository.
- `LOCKKEEPER_NOTIFY_BASE`: overrides `https://api.atlas-systems.uk`.

## Tests

```
cd scripts/tests
python3 -m unittest test_lockkeeper_studio
```

## Location decision

The code lives in atlas-infra under `scripts/lockkeeper/` so it needs no new repository. It can move to its own repository once the crew feed exists. The page is served from Core over Tailscale, not from the public site.

## Night Canal page (v3)

The page is a night scene with one plain sentence on top ("All good. One thing is waiting for you."). Anything that needs a person is a glowing card. Words are everyday ones: "being checked" for CI, "failed jobs" for the drawer, "changes" for pull requests.

Busy days:

- Changes that need you, or have a failed check, stay full size at the front.
- Routine updates (Dependabot, "Bump ..." titles) group into one barge per lock, such as "12 routine". Tap it for the list.
- Each lock draws at most three named boats. The rest are small lights with a plain "+N more waiting here" that opens a list.
- Shipped boats fade over 24 hours.

GitHub budget: unauthenticated GitHub allows 60 core calls an hour. Without a token the page spends at most 36 per hour, checks people's changes before routine ones, and shows "Checks have not been looked at yet" for the rest. It never guesses green or red. With `LOCKKEEPER_GITHUB_TOKEN` it looks at everything every two minutes and sees private repositories.

Try the scenarios without any server: open `index.html` with `#demoquiet`, `#demonormal`, `#demobusy`, `#demoempty`, `#demofog` or `#demostorm`. Example mode is labelled on screen.

## GitHub token (optional, read only)

Fine-grained tokens do not offer a "Checks" permission on the token page, so the page reads check state from Actions runs and commit statuses instead.

1. GitHub, profile photo, Settings, Developer settings, Personal access tokens, Fine-grained tokens, Generate new token.
2. Name: `lockkeeper-read`. Resource owner: AtlasReaper311. Expiration: 90 days.
3. Repository access: All repositories (so private and new repositories appear).
4. Repository permissions, set to Read-only: Pull requests, Actions, Commit statuses. Metadata (read) is added automatically. Leave everything else at No access.
5. Generate token, then enter it on Core through a hidden prompt, never into a file in the repository or into chat.

Where the page cannot see check runs (private repositories), it uses Actions workflow runs for the head commit plus the combined commit status, and says on the boat that checks from outside apps (for example CodeQL default setup) are not seen. Nothing seen at all is shown as unknown, never green. Public repositories still use check runs directly.

The search call needs no extra permission beyond access to the repositories. When the token expires or is revoked the page shows fog with the reason ("The GitHub token was rejected. It has probably expired or been revoked.") instead of guessing.

## Canal Reporter (read-only, not scheduled)

`scripts/lockkeeper/reporter.py` writes a short report from the Lockkeeper canal JSON. It counts the facts itself and can ask a local model (default: whatever Ramone's llama-server serves, set with `REPORTER_MODEL_URL` and `REPORTER_MODEL`) to word them. If the model is off, or its wording drops a count, it posts the plain version and says so. Unreadable sources are named, never counted as zero.

It prints by default. `--post` sends to the Discord webhook in `REPORTER_WEBHOOK_URL`, which the operator enters through a hidden prompt on Core. Nothing here is scheduled, and it changes nothing in the estate. Run: `python3 scripts/lockkeeper/reporter.py`. Tests: `cd scripts/tests && python3 -m unittest test_lockkeeper_reporter`.

## The lock house (default page)

`/` is now the lock house: one cut-away house by the water, drawn in SVG. Rooms are jobs and crates are changes on GitHub. On a wide screen the whole house shows at once. On a phone you swipe between five parts of it, or use the buttons above it.

| Room | What it shows | Where it comes from |
| --- | --- | --- |
| Workshop | Drafts, and changes with a failed check | GitHub pull requests and checks |
| Testing bench | Open changes whose checks are running, passed or not yet seen | GitHub checks |
| Kitchen | Crew who are resting, and the morning meeting | the PC reader (below) |
| Atlas's office | Changes that need a yes (checks passed, or waiting for approval to run) | GitHub checks |
| Parcels (Bumper) | Routine dependency updates | GitHub pull requests |
| The boat | Changes merged in the last day (merged, not necessarily live) | GitHub |
| Lookout | A lamp for each part of the estate, and old drafts gathering dust | the estate reading, GitHub |
| Ramone's corner, in his own place on the jetty (Ramone, plus the House alarm lamp) | Estate status, alerts, failed-jobs list | atlas-notify |
| Clock room (Tick), library (Quill), the Claudes | Running scheduled jobs, the Reporter, Claude sessions on the PC | the PC reader (below) |

Rules the page follows:

- Real data only. Example data exists only behind `#demo-...` and carries an on-screen label.
- A source that cannot be read is shown as fog ("cannot see", a grey worker with a "?"), never as empty, resting or fine.
- Without the PC reader, the Claudes, Tick and Quill are greyed out with "Can't see yet". If the reader's file is older than five minutes they show "Can't see, PC may be off".
- Crates move between rooms only when a real change moves between two refreshes: Bumper carries one by the stairs if he is free, otherwise it takes the lift. There is no looping story.
- The morning meeting is built in the page from the last day's facts. It does not need the Reporter.
- The old canal page is still served at `/canal`.

### Crew contract

`/api/canal` carries a `crew` object. `/api/crew` serves the same object on its own.

- `LOCKKEEPER_CREW_FILE`: path to the JSON file the PC reader writes (schema 1: `written_at`, `sessions` with only `state` and `repo`, `jobs` with `total`, `running`, `failed`, and `reporter.state`). Files older than 300 seconds are treated as stale.
- `LOCKKEEPER_CREW_URL`: on Forge, the address of Core's page over Tailscale. Forge reads Core's `/api/crew`. If Core does not answer, the crew shows "Can't see, PC is off".

The page never receives session names, prompts, working directories or file contents. `crew_from_payload` drops anything outside the schema.

### PC reader (crew_feed.py)

`scripts/lockkeeper/crew_feed.py` runs on SPECULAR-CORE (Windows, so it can tell whether a Claude process is alive). Standard library only, no network code, and it writes exactly one file.

It copies only:

- for each live Claude Code session: busy or idle, and the repo folder name (the last folder of the working directory);
- for the Hermes job list: friendly job names that are running or failed, with everything else shown as "a private job", plus a count;
- the Reporter state (`not_scheduled` until it is scheduled).

It never copies session names, prompts, full paths or file contents. If the job list cannot be read, the file says `jobs.known = false` and the page shows Tick as "can't see", not as resting.

Install on Core (PowerShell, as Atlas, after pulling atlas-infra main):

```powershell
# 1. Try it once and read what it wrote. It should show only states, folder names and job names.
python scripts\lockkeeper\crew_feed.py --out "$env:LOCALAPPDATA\lockkeeper\crew.json" --jobs-file "\\wsl.localhost\<distro>\home\<user>\.hermes\cron\jobs.json" --once
Get-Content "$env:LOCALAPPDATA\lockkeeper\crew.json"

# 2. Keep it running from logon (limited rights, no admin needed).
$a = New-ScheduledTaskAction -Execute "python" -Argument "scripts\lockkeeper\crew_feed.py --out `"$env:LOCALAPPDATA\lockkeeper\crew.json`" --jobs-file `"\\wsl.localhost\<distro>\home\<user>\.hermes\cron\jobs.json`"" -WorkingDirectory "<path to atlas-infra>"
Register-ScheduledTask -TaskName "LockkeeperCrewReader" -Action $a -Trigger (New-ScheduledTaskTrigger -AtLogOn) -RunLevel Limited

# 3. Tell the page where the file is, then restart the page task.
$env:LOCKKEEPER_CREW_FILE = "$env:LOCALAPPDATA\lockkeeper\crew.json"
```

On Forge, set `LOCKKEEPER_CREW_URL=http://100.114.117.61:8787` in `/etc/lockkeeper/lockkeeper.env` and restart `lockkeeper.service`. Forge then follows Core's `/api/crew` and shows "Can't see, PC is off" when Core does not answer.

To remove it: `Unregister-ScheduledTask -TaskName LockkeeperCrewReader -Confirm:$false` and delete the file. Nothing else was written.

### Crew voice (crew_voice.py): posting to Discord, off by default

`scripts/lockkeeper/crew_voice.py` lets the crew post to one Discord channel (planned name `#lock-house`, in the briefings section under ops desk) through one webhook. Each post goes out under the crew member's own name (Quill, Sparks, Bumper, Tick, House alarm). It does not change anything in the estate.

Rules, all enforced in code and tested: post only when Atlas is needed or something is stuck; once per event (again only after it clears and returns); several new events become one grouped post; at most 5 posts a day; quiet 23:00 to 08:00 London time and while the Gaming Mode flag file exists (held events send afterwards if still true); unreadable sources are skipped, never reported as problems or as fine; text uses only counts, repo names and change numbers (no pull request titles); `@mentions` are switched off; never a text message.

It is off unless `LOCKKEEPER_VOICE_ON=1` and `--post` are both set; otherwise it prints what it would post. The webhook address comes from `LOCKKEEPER_DISCORD_HOOK`, set in memory by the launcher after Core decrypts the saved file. This module never writes, logs or prints it. atlas-notify posts to other channels (one webhook per signal class), so this channel gets no duplicates of its posts.

Core steps (PowerShell, as SPECULAR-CORE\xboxa in a signed-in session, since DPAPI only works there):

1. The webhook is already saved at `C:\Users\xboxa\.ramone\reporter-webhook.dpapi` (`ConvertFrom-SecureString` text). The launcher takes the path as `-HookFile` or `LOCKKEEPER_HOOK_FILE` and uses the same address for the crew and for Quill.
2. Test post first: `scripts\lockkeeper\windows\run-crew-voice.ps1 -Test` posts "Test from the lock house, nothing is wrong." under Quill. It does not use the daily cap or the once-per-event memory.
3. Dry run: `run-crew-voice.ps1` prints what would post and posts nothing.
4. Live, once by hand: `run-crew-voice.ps1 -Post -On`. The first live run records what already exists as seen and posts only what is waiting for Atlas now, in one post.
5. Schedule step 4 every 10 minutes as a scheduled task with `LogonType Interactive`, limited rights, no visible window (S4U, SYSTEM and SSH sessions cannot decrypt). Quill's one line a day goes out from 09:00 London time on the first run after that, also on a quiet day.

Gaming Mode is read from the files Core already writes: `G:\Gaming mode\_state\AI-Stack-Control-state.json` and `L:\ramone-voice\logs\ramone-gaming-mode.lock`. While either exists, nothing is posted; the next run afterwards sends one grouped catch-up. Set `LOCKKEEPER_GAMING_FILES` (separated by `;`) to change them. To switch off: remove the scheduled task.

A failed job is reported with when it failed and when it runs again, for example "Nightly check failed at 03:46, runs again at 03:45", so an old failure does not look current. The reader takes the times from the job list (`last_run_at` and `next_run_at` style fields); if they are missing the text leaves them out.

### "What is this, and is it safe?" crate notes

Each crate sheet has a note built only from facts GitHub gave: who opened it, how big it is (files and lines, from the pull request itself), which branch it targets, whether it comes from a fork, and its check state. No model words it, so there is nothing to label. The title is shown as text and never read for meaning. The note always ends with "This does not show that the code is correct or safe to run", and adds "read it before saying yes" for large changes. If the size cannot be read it says so. File names are not read yet because that costs an extra GitHub call per change.

Crew voice, who speaks: Sparks for failed or waiting checks, Bumper only for a routine update that is stuck, Tick for failed jobs, House alarm (the webhook name only; Ramone is the real assistant and stays in the house) for the failed-jobs drawer, and Quill for the grouped line when several land together and for the one daily line. The greeting follows London time. Each post carries a small picture from `docs/lockkeeper/avatars` in this public repository (nothing private is hosted), drawn from the lock house characters by `scripts/lockkeeper/browser/portraits.mjs`. House alarm is a red lantern, not a person. Discord keeps a copy of a picture by its address, so a changed picture needs a new `AVATAR_VERSION` in `crew_voice.py`. To change or remove the pictures, set `LOCKKEEPER_AVATAR_BASE` to another public folder, or to an empty value for no pictures. The launcher takes the page address as `-PageUrl` or `LOCKKEEPER_CANAL_URL`, because the page listens on the Tailscale address.

### Dusty shelf

The "Dusty shelf" button lists drafts nobody has touched for more than 7 days, oldest first, each with "finish it, or bin it?" and an Open on GitHub button. It only suggests. It closes and changes nothing, and says it cannot see when GitHub is unreadable, never "empty".

Crew voice, colours: each post is a Discord embed. The bar is the member's coat colour in the lock house (Quill purple, Sparks blue, Bumper green, Tick yellow, House alarm amber), with the member's picture and name. Red is kept for something stuck, and every post also carries a word label (`STUCK`, `NEEDS YOU`, `DAILY LINE`, `TEST`, `SAMPLE`) so colour is never the only signal. `run-crew-voice.ps1 -Samples` posts six clearly labelled samples (one per member, plus the red stuck ones) side by side and touches no state.

### Ramone in the house (real signals only)

Ramone's character and room show the real assistant. The reader writes one more block, `ramone`, with only three fields: `running` (true, false or unknown), `state` (busy, idle or unknown) and `gaming` (true, false or unknown). Where they come from:

- `gaming`: whether any `--gaming-file` marker file exists (only existence is checked; the file is never opened). With none configured it is unknown.
- `running` and `state`: an optional `--ramone-file` JSON that Core writes with `written_at`, `running` (true or false) and `state` (busy or idle). Every other key is dropped, and a file with no `written_at`, or one older than 3 minutes, is ignored so an old file never looks current. Without it they are unknown and Ramone is shown greyed out as "cannot see", never as resting.

Nothing about what he says or to whom is read. The House alarm (estate status and failed-jobs list from atlas-notify) is a lamp in his room, labelled, and the Discord webhook uses the same name so it cannot be mistaken for him.

### Notes for the Claudes (notes_service.py, draft, not installed)

A separate small service, so the page stays GET only. Atlas leaves a note (repo, what to do, what is off limits). A Claude that Atlas opens later reads the open notes. The service can only add a note, list notes and mark one done. It cannot edit or delete, never calls GitHub, never runs or starts anything, and an old note can never wake a Claude.

Rules in code and tests: binds one Tailscale address and refuses every interface; answers only client addresses on `LOCKKEEPER_NOTES_ALLOW` (Atlas's own devices) and refuses to start with an empty list; Host and Origin must match the service, so other websites cannot post; JSON body with a custom header; size caps (text 1000 characters, off-limits 300, body 4 KB, 200 open notes, 20 new notes a day); repo must be a plain name; text is stored as text and shown with `textContent`; append-only log file `lockkeeper-notes.jsonl`.

Run (Core, after review): `LOCKKEEPER_NOTES_ALLOW=<Mac ip>=Mac,<phone ip>=phone python scripts/lockkeeper/notes_service.py --host <tailscale ip> --port 8788`. A Claude reads open notes with `GET /notes?status=open` or by reading the log file. Each note is stamped by the service as "Left from Atlas's <label>" using the real connection address. That proves the device, not the person, so a Claude that reads a note treats it as a request to confirm with Atlas before anything risky, never as approval. `--house-url` adds a "Back to the house" link on the notes page.

### Replay, daylight and Christmas lights

"Replay last night" walks through the real events of the last 14 hours (events from the atlas-notify feed that are not routine housekeeping, and changes merged in that time), at most 12, in about 30 seconds, with the clock time of each. If none can be read it says it cannot tell whether anything happened. Daylight is described under "The sky" below. Christmas lights run along the roof from 1 December to 5 January and stop twinkling when reduced motion is set. `#phase-day`, `#phase-dusk`, `#moon-22`, `#wx-rain` and `#xmas` or `#noxmas` in the address only exist for testing.

The house page can show a "Leave a note" link: start the house server with `--notes-url http://<core tailscale ip>:8788/`. It is a plain link to the notes page. The house page sends nothing and stays GET only.

### One-run test: does an outside start stay inside the project?

`scripts/lockkeeper/windows/fire-routine-test.ps1` sends one start request with the fixed text "test 1" to a scheduled task's API trigger. It asks for the Fire URL and, with a hidden prompt, the task token. Nothing secret is saved: the token stays in memory for that run, is never printed, and no encryption is used, so it works over `ssh -t`. A marker file is written before sending and the script refuses a second start until `-Forget` deletes it. It is not part of the house and nothing schedules it.

### Ramone's notes and the letter on the workshop desk

`LOCKKEEPER_NOTES_RAMONE` (addresses that are also in `LOCKKEEPER_NOTES_ALLOW`) marks those devices as Ramone. The service stamps their notes "Left by Ramone, approved by Atlas in Discord (approval <ref>, as reported by Ramone, not checked here)", or "Left by Ramone, no approval recorded" when no reference is sent. The approval reference is the only field Ramone's request can supply for this, it must be a short plain reference, and the service cannot check it. Ramone's device cannot mark a note done; only Atlas's devices can. An Atlas device cannot set the approval or claim to be Ramone.

The house server reads the same log read only (`LOCKKEEPER_NOTES_FILE`, `/api/notes`, open notes only, at most 50). A letter appears on the workshop wall when notes are waiting, with an amber R when one came from Ramone. Tap the workshop to read them (text only). If the notes list cannot be read the sheet says so and does not claim there are none.

## Estate room and health light (read only)

Two more GET endpoints, with the full contract and example payloads in `docs/lockkeeper/estate-health-contract.md` and `docs/lockkeeper/examples/`.

- `/api/estate`: live sites, services, the PC, Forge and backups. Sources, all already readable today: the public status API (`/v1/stats`), atlas-notify (`/notify/status`), the public PC telemetry feed (`/specular`, only `online` and `last_seen`), the crew reader, and the other lock house's `/api/health`. Anything unreadable, malformed or stale is `unknown` ("can't see"), never fine. No hostnames, addresses, paths, people, health or money values are copied; detail text is built from fixed phrases.
- `/api/health`: the one health light. It combines each source's age and last error (a ledger wrapped around the page's own reads), the crew feed, a disk write test, and a page load through the real server. `/api/canal` also carries `house: {state, label, repairs}`.

Not connected, listed on the payload: **backups**. No backup run records itself anywhere readable (the repository's backup audit is fixture-only), so the Backups group is always `unknown` until one does. Forge is read through its own lock house page, so it needs the peer address below.

### Self-test

The server runs a self-test 20 seconds after start and then once an hour (`--selftest-interval` seconds). It forces a fresh read of every source (this spends a few GitHub calls from the page's existing hourly budget), writes a small probe file in the state folder and reads it back, loads `/` through its own socket, and saves `selftest.json`. Light: `ok`, `warn` (something cannot be seen, or the crew feed is unavailable), `bad` (disk write or page load failed, a source failed three times in a row, or the self-test has not run for three intervals), `unknown` (no self-test finished yet).

Environment:

- `LOCKKEEPER_STATE_DIR`: where `selftest.json` and `repairs.jsonl` live. Default `%LOCALAPPDATA%\lockkeeper` on Windows and `~/.local/state/lockkeeper` elsewhere. Never inside the checkout.
- `LOCKKEEPER_PEER_URL`: the other house, for example `http://100.85.6.55:8787` on Core and `http://100.114.117.61:8787` on Forge. Without it the other house shows as `unknown`, "no peer address configured".
- `LOCKKEEPER_ROLE`: `core` (default) or `forge`. Only changes which group holds this page and which holds the peer.

The crew voice posts when the house itself is `bad` and for each recorded repair, once each, as Tick. A routine restart is labelled REPAIRED, a rollback or refusal is labelled STUCK.

## Lock house file layout (page split)

The lock house page is no longer one file. `scripts/lockkeeper/static/index.html` holds only the markup and script tags. The server serves a fixed whitelist of files under `/static/` (`house.css` and `js/*.js`); any other name returns 404. The content security policy now allows `'self'` for scripts and styles, still with no external hosts.

| File | What it holds |
| --- | --- |
| `house.css` | All styles, including phone, large screen, focus and reduced motion rules |
| `js/core.js` | Helpers and SVG drawing primitives |
| `js/data.js` | Rooms, crew, crates, example data and the fog model |
| `js/sky.js` | Moon phase, daylight and the weather reading |
| `js/layout.js` | Where every room, seat and crate is, and the way between them by the stairs |
| `js/characters.js` | The cloud that stands for cloud sessions, and the crate wrapper |
| `js/crew.js` | The shared crew rig and the crate drawing. Defines `Crew.create` and `Crew.snapshot` |
| `js/ramone.js` | Ramone's own rig, drawn from his own description, and the drawing tools (`Ink`) the other rigs use |
| `js/cast.js` | Claude, Sparks, Bumper, Tick and Quill, one skeleton and set of clothes each |
| `js/posters.js` | Four original posters for the office wall |
| `js/house.js` | The house, sky, moon, boats and signs, as still pictures. Defines `House` |
| `js/weather.js` | The moving outdoors, on one canvas |
| `js/art.js` | Puts the crew on the page: still pictures, live motion, stairs, carrying, the lift |
| `js/home.js` | Lights, music, special days and the cat, from `/api/home` |
| `js/scene.js` | The layers, who is where, signs, phone swipe, keyboard labels |
| `js/words.js` | Headline, facts, and the "what the house can see" list |
| `js/sheets.js` | Side sheets, replay, dusty shelf, focus handling |
| `js/boot.js` | Start up, refresh loop, pills |

Behaviour fixes in the same change: a failed refresh now shows one replaceable line (it no longer grows), phone pills wrap with a "More" button and part buttons above the house, text scales on large screens, rooms, crew and crates can be reached with Tab and opened with Enter or Space, Escape closes a sheet, and the headline says "I cannot see the estate status" when the status is unreadable. A "House sees N of 4" pill lists each source the page can and cannot read, separate from whether the estate is fine.

### The sky: moon, daylight and weather

`js/sky.js` decides, `js/house.js` and `js/weather.js` draw.

- The moon phase is worked out in the page from the date (Meeus, chapter 48, main terms), so it is right with no feed at all. The picture always keeps at least a thin sliver, which is a drawing choice; the words under the headline still say "new". On a phone the moon follows the swipe so it is always on screen.
- Weather comes only from `GET /api/weather`. A missing, unknown or stale reading draws a plain clear sky, and the page then says nothing about the weather. A fresh one is worded with its age ("read 3 min ago"). The page never shows, asks for or receives a location.
- Dawn and dusk are the 40 minutes each side of the reading's sunrise and sunset. Without them, fixed London hours are used (dawn 06 to 08, day 08 to 16, dusk 16 to 18, otherwise night).
- Everything outside that moves is one canvas, clipped to the outdoors, so no weather falls in a room or in Ramone's corner. It runs at about 11 frames a second when calm and 24 in rain, snow or wind, stops while the tab is hidden, and is one still frame with reduced motion. Lightning is a slow glow at most every 16 seconds, never a strobe.
- The still house is redrawn only when something it shows has changed.

### Home: lights, music, Atlas, special days and the cat

`js/home.js` draws what `GET /api/home` says. Unknown, null or stale always means the plain house: no lamp is shown as off, nobody is shown as in or out, and no music plays.

- Lamps: the main light is the office, the floor light is the kitchen, the TV light is the lookout.
- Music: the office speaker plays, with the title when there is one, and Claude at the workbench nods along.
- Atlas: at the desk, gaming with headphones on, or out with the porch light on. About one evening in three, when home and not gaming, they sit with Ramone, unless his alarm is lit. That last part is decoration, decided by the date.
- Ramone's lamp changes colour with `ramone_mood` and never goes out.
- `ramone_activity` (resting, listening, thinking, speaking, using_tool) sets how bright his lamp is and how he sits. Unknown is his calm self, and a lit House alarm comes before all of it. `/api/home` is read every 10 seconds while the page is in view, because this changes quickly.
- The black cat is decoration. It sleeps somewhere different each day.

The drawing of Atlas is not in this repository. Set `LOCKKEEPER_PRIVATE_ART` to the full path of `atlas.js` on the machine that serves the page, and the server adds it. Without it the page says the same things in words and draws nobody.

### Moving the view from another script

`lookAt(id)` in `js/scene.js` moves to a room and `lookAt(null)` shows the whole house. The ids are `workshop`, `testing`, `parcels`, `break` (the kitchen), `office`, `report` (the library), `lookout`, `night` (the clock room), `dock` (the boat) and `ramone`. It swipes on a phone and moves a slow camera on a wide screen. An unknown id returns false.

### How the crew is drawn

`ramone.js` and `cast.js` load after `crew.js` and take over `Crew.create` and `Crew.snapshot` for their own characters, so `art.js` and `scene.js` make the same calls as before. In each rig the feet and hands are placed first and the limbs are solved to reach them. Every shape is recomputed per frame, and a change of pose starts from wherever the body is, so nothing jumps.

Two rules when editing a rig:

- Never put `time * speed` inside `sin()` when the speed can change. The longer the page has been open, the bigger the jump. Give the wave its own clock and add to it each frame.
- Pose is a drawing choice, never a source of facts. Ramone rests in his chair while the House alarm lamp is quiet or unreadable and gets up to touch it while it is lit; both follow the same `alarm` value as the lamp. Tick's clock shows the time on the device viewing the page.

With reduced motion everyone is a still picture in the same pose, and Tick's picture is redrawn when the minute changes at the next refresh.

## Watchdog and updater (runs things, needs Atlas's approval before install)

Two small programs keep the page running and current. They may touch only the house's own page unit or task (the name must start with `lockkeeper`, case-insensitive) and the house's own checkout. No token, no GitHub API, no provider, no estate service.

**Watchdog** (`watchdog.py`, once a minute). Probes `/api/health`. It restarts the page only after 3 failed probes in a row, at most 3 times an hour, at least 3 minutes apart, then stops and records one "needs you" line until the hour has passed, so it cannot loop. After a restart it waits up to 60 seconds for an answer and records whether the page recovered. A page that answers but reports a `warn` or `bad` light is not restarted: a restart would not fix a full disk or a missing source.

**Updater** (`updater.py`, every 15 minutes). `git fetch origin main`, then:

1. Refuses (one "needs you" line per new commit) if the checkout has local changes, is not on `main`, or cannot fast-forward. It never discards anyone's work.
2. Checks the new commit before switching, in a throw-away worktree: every `.py` file compiles, the Lockkeeper tests pass, and a trial copy of the server starts on a spare loopback port and serves `/api/health` and `/`. If any step fails the house stays where it is and that commit is skipped until a newer one arrives.
3. Switches with `git merge --ff-only`, restarts the page, and waits for `/api/health` to report the new commit as its `version`.
4. If the page does not come up on the new commit, it resets to the last commit that was answering, restarts, confirms, and records a rollback. If that also fails it records a loud failure and stops.

Both share one lock, so they never act at the same moment. Both write plain-sentence lines to `repairs.jsonl` in the state folder. The page reads them into `/api/health` (`repairs`) and `/api/canal` (`house.repairs`), and the crew voice posts each once as Tick (a routine restart is labelled REPAIRED; a rollback or refusal is labelled STUCK). Neither program prints command output into the log, so no path or address can reach Discord.

Without `--apply` both only print what they would do and change nothing.

### Forge (systemd)

`scripts/lockkeeper/systemd/install-forge-ops.sh`, run on Forge step by step. It installs a drop-in giving the page a state folder (`/var/lib/lockkeeper`) and the peer address, one sudoers rule (`atlas` may run only `systemctl restart lockkeeper.service` with no password), and two timers. Rollback lines are at the end of that file.

### Core (Windows Task Scheduler)

`scripts/lockkeeper/windows/install-ops.ps1 -ServerTask <task> -TailscaleIp <ip> -Install` creates `LockkeeperWatchdog` (every minute) and `LockkeeperUpdater` (every 15 minutes), both limited rights and hidden. Run without `-Install` first to see exactly what it would create. `-Remove` deletes only those two tasks. The script first checks for Python 3.10 or newer, git and the `tzdata` package (Windows has no time zone database, and without it the updater's own tests fail and every update is refused) and tells you the exact fix, then uses the full path of the `pythonw.exe` next to that Python (Task Scheduler does not see your PATH, so a bare `pythonw.exe` fails with 0x80070002); `-Python <full path>` overrides it. The page's own task name must start with `Lockkeeper`. The task restart is "end task, run task", so the page's start script must stop any older copy first (it already does). Set `LOCKKEEPER_PEER_URL=http://100.85.6.55:8787` in the page's environment on Core.

The page itself starts hidden: `scripts/lockkeeper/windows/install-page.ps1 -PeerUrl http://100.85.6.55:8787 -Install` writes a one-line VBScript launcher (`%USERPROFILE%\.ramone\lockkeeper-start.vbs`) and sets the `LockkeeperStudio` task action to `wscript.exe //B //Nologo <launcher>`, which runs `run-page.ps1` with window style 0. That script waits for the Tailscale address, loads the optional DPAPI-encrypted GitHub token, stops any older server, then starts `server.py` with `pythonw.exe` and `-Wait`. Do not start the page with `python.exe` or `powershell -WindowStyle Hidden` alone: the server prints a line, so python.exe lives in a console, and when the Task Scheduler (or the watchdog's end and run) restarted it a console window appeared on screen on 24 Dec 2026. Run it without `-Install` first to see exactly what it would write; it only changes the task named `Lockkeeper...` and that one launcher file.

### Not tested here

The Python logic is tested against real git repositories and a simulated page (restart limits, cooldown, lock, rollback, refusal, dry run, name allow-list). `systemctl`, `sudo` and `schtasks` were not run from the build environment, so the first install on each machine should be the dry run, then one manual run with `--apply`.

## "Do this next" card

`js/next.js` picks one thing from data the page already holds and says why. Fixed order, shown on the card: unreadable GitHub (says it cannot tell), then stuck things (a failed check, then the failed-jobs drawer), then what waits for Atlas, then drafts untouched for more than the dusty-shelf limit, then "Nothing needs doing". It never guesses a time and never claims "nothing is stuck" when the drawer cannot be read. "Show me" opens the same sheet a tap on the crate or shelf would.

## TV mode

Press **T**, use the "TV mode" pill, or open the page with `#tv`. It goes full screen, enlarges the text, hides the controls, and moves a slow camera toward rooms with real activity (a crew member working or asking, a change waiting for Atlas, a failed check), staying 28 seconds on each and showing the whole house when nothing is active. The page shifts a few pixels every minute and dims slightly so nothing sits on the same pixels. It adds no polling, moves the camera with one slow CSS transform instead of a redraw loop, and asks the browser to keep the screen awake where it can. With reduced motion there is no camera, only the shift. Leave with Escape, T, or a double tap or click.

## Health light and estate room

The small lamp at the bottom left shows the house's own health from the `house` block inside `/api/canal` (green fine, amber "can't see something", red broken, grey "can't see"). A missing block shows grey, never green. The "Estate room" pill opens a sheet built from `/api/estate` (sites, services, PC, Forge, backups, each item with its state, age and source, plus the last repairs). It is fetched only when opened and a failed fetch says "I cannot see the estate". Backups show as "can't see" until a backup feed exists. The contract is `docs/lockkeeper/estate-health-contract.md`. This is a sheet, not a ninth room, so the 4 by 2 house stays as the art thread draws it.

## Tap anyone and ask

Tapping a crew member opens their sheet with a few plain question buttons (what are you doing, how do you know, can I trust what you show, plus role questions such as what is being tested, what updates are you carrying, which jobs are running). `js/ask.js` builds each answer from data the page already holds. It makes no requests, uses no model and invents nothing. When the data is unreadable the answer is "I can't see that right now. That is not the same as nothing happening."

## Today, trophies and fireworks

The "Today" pill opens a sheet counted from what the house can see right now: merged in the last day (yours and routine), what is stuck, what waits for Atlas, and trophies. A trophy shows only while it is true and readable (Busy dock, Update day, Clean sheet, Tidy desk). When GitHub cannot be read the sheet says so and shows no count and no trophies. The page keeps nothing between visits, so "Memories" says it cannot remember past days. If the server ever offers `GET /api/days` (`{"days":[{"date","merged","failed"}]}`), the sheet lists up to 14 past days from it. Building that file means the server writes a small file, which needs its own yes from Atlas. A short firework burst (canvas, 2.4 s, off with reduced motion, never on example data) plays only when a change really moves to merged while the page is open.

## Sound

Off by default and never saved. Press "Sound: off" to turn it on. Everything is made in the browser (no audio files): a soft room tone, a two-note chime when something new waits for Atlas, a three-note rising phrase when a change really merges, and one low gentle note when a check newly fails (never an alarm). Nothing plays from example data, while the tab is hidden, or on first load.

## Memories (daily history, read only)

The server keeps `days.json` in its state folder (the same folder as `selftest.json`): one record per London day of what this house actually read, written only when something changed and replaced atomically. It holds merged and routine merged change ids, failing checks as repository plus check name, changes that waited for Atlas, repairs, drawer alert ids and the worst estate state. It stores no titles, URLs, authors or branch names. The file starts empty when this code is installed and nothing before that day is invented. It keeps 90 days and 256 KB (oldest days go first). A corrupt file is moved to `days.json.corrupt` and the history restarts; a full or read-only disk keeps the history in memory and is reported as `store.state = "unwritable"`. `GET /api/days` serves it (contract in `docs/lockkeeper/estate-health-contract.md`). Merging this does not create the file; it appears on the first read after the page restarts on the new code.

## Browser checks in CI

`scripts/lockkeeper/browser/` holds a small browser test (Playwright 1.63.0, exact pin and lockfile) run by `.github/workflows/lockkeeper-browser.yml`. It starts the house server on localhost and answers every `/api/` call itself, so it never reaches GitHub, the estate or any secret. It checks a phone (no sideways scroll, subtitle visible, pills inside the screen), a 720-high laptop, a 2560 wide screen (text scales up), a failed refresh (one replaceable line that clears on recovery), the keyboard (Tab reaches a room, Enter opens, Escape closes and returns focus) and TV mode under reduced motion. The workflow runs only when `scripts/lockkeeper/**` or itself changes, has read-only permissions, uses actions pinned to commit SHAs, and is not a required check. To run it locally: start `python3 scripts/lockkeeper/server.py --port 8791`, then in `scripts/lockkeeper/browser` run `npm ci` and `npm test`.

The Lockkeeper tests also run on Windows in CI (`.github/workflows/lockkeeper-windows-tests.yml`, informational, only when lock house files change), because some failures only appear there.

## Memories (from /api/days)

The Today sheet and Sparks' "Has anything been failing for days?" answer read `GET /api/days` through `js/memories.js` (one cached fetch a minute, only when asked). Only recorded facts are said: a check failing on 3 or more days in a row, a run of complete days with no failed checks, the busiest complete day, and how often the house repaired itself. Comparisons use complete days only, null is never counted as 0, and with fewer than 3 days kept the sheet says it starts remembering at 3 and nothing else. A failed fetch says "I cannot read the house's history", which is not the same as having none. Nothing is stored in the browser.

### Why the updater must not run its tests under pythonw.exe

The updater runs from a scheduled `pythonw.exe`, which has no console. `CREATE_NO_WINDOW` only hides the console of a console program, so a `pythonw.exe` child still has none, and every console program beneath it (git, the test run) opened its own visible window. On Core that was about two minutes of flashing windows per update. The pre-check now starts its compile, test and trial-page steps with the `python.exe` beside `pythonw.exe` and `CREATE_NO_WINDOW`, which gives them one hidden console that all descendants share. `scripts/tests/test_lockkeeper_console.py` proves this on Windows CI by starting a probe from `pythonw.exe` and checking that the grandchild shares a hidden console.

## Weather

`/api/weather` serves the real weather from Open-Meteo (no key, no account). Each machine fetches for itself every 20 minutes and keeps a small cache file, so the house keeps its weather when the other machine or Home Assistant is down. The reply gives condition, temperature, feels-like, wind and gusts, humidity, rain in the last hour, sunrise and sunset, the time it was read, its age in minutes, a `stale` flag (set after 60 minutes without a good reading) and the moon phase, which is computed from the date and needs no source.

The position comes from one local file named by `LOCKKEEPER_WEATHER_CONFIG`, holding `{"latitude": ..., "longitude": ...}`. It is rounded to one decimal place on load (town level), and it lives outside the repository. It is never logged, never written to the cache and never served. With no file the endpoint reports `{"state": "unknown", "reason": "not_configured"}` and the house makes no request to Open-Meteo. `LOCKKEEPER_WEATHER_CACHE` names the cache file; without it the reading is kept in memory only.

## Following the room Ramone describes (`/api/focus`)

`GET /api/focus` is read only. Ramone's side (the Core thread) writes one small JSON file and sets `LOCKKEEPER_FOCUS_FILE` to its path: `{"room":"<room id>","set_at":"ISO with zone","expires_at":"ISO with zone"}`. Room ids: workshop, testing, parcels, break, office, report, lookout, night, dock, ramone. The server answers `{"schema":1,"configured":bool,"active":bool,"room":...}`. `configured` is false when the variable is not set (Forge reports this). `active` is decided by the server: known room, written within 90 seconds, not past `expires_at`. Any other text in the file, such as a `say` field, is ignored and never passed on. The page checks every 3 seconds when `configured` is true and the tab is visible, every 60 seconds otherwise. It words its own caption from the room name. It calls `lookAt(room)` (the camera in TV mode), but not within 20 seconds of a click, key, touch or wheel, not with a sheet open, not during a replay. When the focus ends it returns to the whole house only if it moved the view. Nothing is stored.

## Morning offer

When the page is opened between 05:00 and 11:59 London time, a small bar offers about 30 seconds of what really happened since 21:00 (`js/morning.js`, reusing the replay in `sheets.js`). It counts real notified events and merges the page already has, says so first ("Since 21:00: 2 things noted, 1 merged"), and has a Skip button and Escape. When nothing happened and the events were readable it says "A quiet night" and goes away by itself. When the events or GitHub could not be read it says it cannot see all of last night, never "quiet". It is offered once per page load, not in TV mode or example mode, and nothing is stored. No history file was needed: the overnight window fits inside the events the house already reads. Crew activity that is only visible live (which job a Claude ran) is not replayed, because the house does not keep it.

## Home view

`/api/home` is read only and tells the page what the real home is doing: whether Atlas is home, whether they are gaming, the main (office), floor and tv lights with their level, whether music is playing with its title and artist (80 characters at most), Ramone's mood, and an occasion. Every field is optional and null means unknown. The house reads one file named by `LOCKKEEPER_HOME_FILE`, which Home Assistant writes through `scripts/lockkeeper/ha/lockkeeper_home_export.yaml` and `.py` (one base64 argument, only known keys written, no token leaves Home Assistant). A missing, unreadable or older than five minutes file means everything is unknown. The birthday lives only in the machine's private settings as `LOCKKEEPER_BIRTHDAY` (MM-DD), never in this repository, and the API only ever says `"birthday"` on the day.

`music.ramones_corner_playing` is true, false or unknown (null): true only while Spotify is playing, Ramone's playlist tool started the playlist in the last 90 minutes and nothing stopped it after. It reads two times from `LOCKKEEPER_CORNER_FILE` (written by his playlist tool on Core, only `started_at` and `stopped_at`), never a track or a name. Unknown if the file is unset, missing or unreadable, which is always the case on Forge because the file lives on Core.

`gaming` is true if either the Xbox (through Home Assistant) or the PC's Gaming Mode says so. The PC side is Sense's mode, read from a small file named by `LOCKKEEPER_SENSE_FILE` (only the mode and the time it was written; stale after five minutes). `ramone_activity` is one word (resting, listening, thinking, speaking, using_tool; anything else is null) from the presence file his app already reads (`LOCKKEEPER_PRESENCE_FILE`); the surface and any tool name in it are dropped, and an old file means unknown. `ramone_mood` is the word Ramone chose himself (calm, happy, thoughtful, tired or annoyed) from `LOCKKEEPER_FEELING_FILE`, shown for six hours and then unknown; only the word is read, never a reason.

### Tour

`/api/tour` (read only, GET) returns a short spoken tour of the house built only from the house's own data: the rooms with something going on, one sentence each, in the room ids the page follows, about 30 seconds in all. Outside text such as pull request titles is never used; song titles are cut to plain characters. A quiet house says so in one room. Whatever speaks it (Home Assistant's voice route) walks the page by writing the focus file; the house itself never speaks or writes.

## Layout and truth pass (25 December)

View-only changes to the page and to what the server counts.

- "Today" means since midnight in London, not the last 24 hours. The server (`github_boats.py`) searches merges from that midnight, reads up to three pages, and passes GitHub's own `total_count` as `merged_today.count`, so the number stays true above 100. The boat sign, the headline, the Today sheet, trophies and the board all use that one meaning. Quill's daily line in `crew_voice.py` still says "in the last day" and is left to the Core thread's change.
- The test bench holds only changes whose checks are really running. A finished change from a person that has no checks (or whose checks could not be read) now waits in Atlas's office and says so, instead of sitting on the bench with nobody testing it. Routine updates with nothing running wait in the parcel room, and Bumper shows as waiting unless one of them is being tested.
- The lookout sign says what it cannot read, for example "4 fine, backups unseen", instead of "4 of 5 fine".
- The page is arranged so the house comes first: a smaller header, a one-line "Do this next", four buttons in view (House sees, Today, What happened, Failed jobs) and one Menu for the rest. The old canal view button is gone (the `/canal` route still exists). Phone and TV mode are unchanged in behaviour.

## Record player and secrets (25 December)

- Ramone's corner has a small record player. It turns only when `/api/home` says `music.ramones_corner_playing` is `true`. `false`, a missing value, text instead of a flag, no music reading and a stale reading all look the same: still, with the arm lifted. The server side (`home.py`) must pass that flag through; the page ignores anything else.
- A few small secrets are hidden in the house (`static/js/secrets.js`). They are not listed on the page or in this document. They work by tap, and by Tab then Enter or Space. They sit above the rooms and below the crew and crates, so a crew member or crate always wins a tap, and a room can still be opened from anywhere outside the small target. They never change a sign, a number, a lamp or the headline, use no warning colours, read and store nothing, name nobody, and make a sound only when sound is on. With reduced motion they show a still picture instead of moving.

## The list in Atlas's office (view only)

Tap the office to see what waits for Atlas. Each change is a card: a colour, a symbol and words together (never colour or bold alone), the title, one facts line ("Checks passed. Only the house page."), the repository and number, and one big button that opens the change on GitHub. Nothing is changed from the page. Ready ones come first, then ones to be careful with, then ones that cannot go in yet.

The suggestion comes only from facts the server read from GitHub, never from the title or description:

| Suggestion | When |
| --- | --- |
| Looks ready for your yes | checks passed, no open review comments, no change requested, not from a fork, not big, and it touches only the house page, docs or tests in atlas-infra |
| Not yet | a check failed, checks wait for Approve and run, a reviewer asked for changes, or review comments are unresolved (stale ones count, GitHub will not merge until they are resolved) |
| Look closely | it touches something that runs or could deploy (workflows, updater, Windows tasks, policy, docker, deployments, the corpus docs) |
| Take care | no checks at all, checks not seen, a fork, or a large change |
| Not sure | the review comments or the file list could not be read, or the change is in another repository (the page does not know what deploys there) |

With the read-only token the server makes two extra reads per waiting change (the file list and one fixed read-only GraphQL query for review threads), cached for five minutes, at most 12 changes per refresh. Without a token everything reads "not sure". The page gets only categories (`review.live` is no, page, maybe or unknown), never file names. `scripts/lockkeeper/review_hints.py` holds the rules and `scripts/tests/test_lockkeeper_waiting.py` and the browser test cover them, including a friendly title that must not change the answer.


## Christmas snow (25 December)

From 1 December to 5 January (the same window as the tree and lights): settled snow on the roofs, the quay and the jetty, and slightly warmer window light. A few slow flakes fall only when the weather reading is known, fresh and dry (clear or cloud). Real rain and storms show the rain, with no settled snow and no falling snow, and real snow keeps its own look. With reduced motion there is one still frame. Ramone's corner is left as it was. The snow ends by itself when the tree comes down.

## Special day (25 December)

When `/api/home` reports an occasion, the house adds a few small extras. The date lives only in the server's private config and is not in this repository. The extras are not described here. They are slow, silent unless sound is on, and stand still with reduced motion.
