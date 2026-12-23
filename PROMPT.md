# How this project was made

An AI coding agent (Claude Opus 5.5, in Claude Code) wrote the foundation of this project in one session on
2026-12-04: discovery, requirements, decisions and design documents. No application code was written in that
session, as the prompt asked. Section 1 is the bootstrap prompt. Section 2 lists the follow-ups that
changed scope.
Host names, addresses, account names, other private projects and details of the maintainer's network were removed
or made generic for publication, so the text below is not word for word. `[Square brackets]` mark most of those places.

## 1. Bootstrap prompt

> hello, new project, sibling to [my other projects]: https://github.com/owntracks/android
>
> for now you will only think and define implementation strategies, close gaps, inspire in existing solutions but don't stick to previous software, we're reengineering this new software from scratch. it'll be compatible with android client of owntracks but the whole server app is brand new, more details below
>
> -----
>
> # Project: [working name] — self-hosted family location server
>
> You are the lead engineer for a new project. Do not write application code in this session. This session produces the project foundation: discovery, decisions, and documents. I approve each phase before you start the next.
>
> ## 1. Context
>
> - I am the only developer. I use Claude Code with a multi-agent flow: orchestrator, thinker, coder, reviewer.
> - The target host is [a small home server], Ubuntu Server. It already runs [other self-hosted services] and Tailscale. Services are reachable only through Tailscale.
> - Other machines: [a second server and a PC].
> - My family uses [a commercial location service] today. This project gives us our own location data on our own hardware.
> - Country: Costa Rica. [Network details.] The host cannot get a port forward.
>
> ## 2. Phase 0 — Discovery
>
> 1. List the sibling projects of this repository for their skills usage. Look in the parent directory. One of them is `ponytail`. Also check my GitHub user `MarAvFe` if the directory does not have them.
> 2. For each sibling project, read these items if they exist:
>    - `CLAUDE.md` and any nested `CLAUDE.md` files.
>    - `.claude/` folder: skills, agents, commands, hooks, settings.
>    - Docs about conventions: README, CONTRIBUTING, ADRs, requirement docs.
>    - Tooling: linters, formatters, test setup, CI workflows, Docker and Compose files, pre-commit hooks.
> 3. Make a table: practice, source project, file path, "reuse as is" / "adapt" / "skip", and why.
> 4. Name the skills and agents that I used before. Propose which to copy or link into this project.
> 5. Read the OwnTracks JSON protocol docs (https://owntracks.org/booklet/tech/json/). List every field of `_type: location`, `transition`, `waypoint`, `lwt`, and `card`. Mark each field as Android, iOS, or both.
> 6. Read the Traccar client protocol (OsmAnd protocol). List its fields.
> 7. Record the results.
>
> ## 3. Guardrails (always apply)
>
> - Write all requirement and design documents in ASD-STE100 style:
>   - Active voice. One instruction per sentence.
>   - Max 20 words in an instruction, 25 in a description.
>   - Same word for the same thing every time. Use "ride", not "trip". Use "statistics", not "insights". Use "function", not "feature".
>   - Tell me when a word is probably not in the STE dictionary.
> - Location data is sensitive. Default to deny. Each user sees only what other users share with them.
> - No third-party telemetry. No analytics SDKs. No calls to external services unless I approve each one.
> - Do not copy code from GeoPulse. Its license (BSL, AGPL after 4 years) has limits. Traccar (Apache 2.0) and OwnTracks code may be read and referenced. Name the license when you reuse anything.
> - Keep the system small. Prefer one service plus one database over many services. Justify each extra container.
> - Before any irreversible action (data deletion, schema migration on real data, public exposure of a port), stop and ask.
> - Each requirement gets an ID (for example `LOC-03`). Each design decision, test, and commit references the IDs it covers.
>
> ## 4. Architecture (decided)
>
> - Version 1 phone client: the OwnTracks Android app. It sends JSON over HTTP or MQTT.
> - The server stays compatible with the OwnTracks protocol. Traccar/OsmAnd input is optional.
> - The server does all calculations, alerts, and integrations.
> - Each user has a web dashboard: share rules, places, polygons, vehicle tags, alert settings.
> - A custom Android app comes later. Start it only after the server operates correctly.
> - Statistics need long history. Calculate and keep aggregates before any purge of raw points.
> - The API exposes everyone's location. Keep it behind Tailscale. Give each API consumer its own token.
>
> ## 5. Open decisions (resolve in Phase 1, with options and a recommendation)
>
> - D1. Scope: full replacement of the commercial service, or a parallel logger that runs next to it? Earlier I said I would keep the commercial service for emergencies. The requirement list below assumes replacement. Ask me.
> - D2. Reachability: family phones must reach the server. Must each family member run Tailscale, or does a small VPS on Tailscale act as a relay? Compare battery cost, failure modes, and exposure.
> - D3. Host: the home server, the second server, or a separate hardened server for location data. Show the risk of a drive that is not encrypted. I have doubts about full-disk encryption. Offer options such as an encrypted database volume or encrypted backups only.
> - D4. Transport: HTTP or MQTT for version 1.
> - D5. Stack: language, framework, database (PostgreSQL with PostGIS is a candidate for polygons and proximity). Prefer what my sibling projects already use, unless it is a bad fit.
> - D6. Backups: how location data joins my existing backup plan (nightly copy between servers, weekly encrypted cloud copy).
> - D7. Alert delivery: ntfy, Home Assistant, or both.
>
> ## 6. Requirements (ASD-STE100)
>
> ### Location (LOC)
> - LOC-01 Show the live location of each user in a group.
> - LOC-02 Show the direction and speed of each user.
> - LOC-03 Keep a location history. Show past routes and places.
> - LOC-04 Make heatmaps from the location history.
> - LOC-05 Send an alert when a user arrives at a place or leaves it.
> - LOC-06 Send an alert when a user does not arrive at the expected time.
> - LOC-07 Send an alert when a user goes out of a safe zone. A safe zone is a polygon.
> - LOC-08 Send an alert when 2 users are near each other. The user sets the distance or a polygon.
> - LOC-09 Show the Street View of the user location.
> - LOC-10 Accept data from other trackers, for example pet, car, and IoT trackers.
> - LOC-11 Import old location history, for example from Google Maps Timeline.
>
> ### Device (DEV)
> - DEV-01 Show the battery level of each phone.
> - DEV-02 Send an alert when the battery level is low.
> - DEV-03 Send a battery saver reminder when the server finds gaps between reports.
>
> ### Driving (DRV)
> - DRV-01 Send an alert when the speed is more than the limit.
> - DRV-02 Show a driving summary for the group.
> - DRV-03 Show a driving report for each user. The report shows the maximum speed.
> - DRV-04 Each user sets the vehicle type for each ride in the dashboard. Types: driver, passenger, motorcycle. Statistics use only the correct type.
>
> ### Communication (COM)
> - COM-01 Do not make an in-app chat. Show direct links to external apps: phone call, WhatsApp, Signal.
> - COM-02 The user can send the current location manually.
> - COM-03 SOS needs a trigger on the phone. Examine Traccar Client and a Home Assistant companion app action.
>
> ### Control (CTL)
> - CTL-01 Each user sets who can see the location.
> - CTL-02 Each user can share the location for a set time.
> - CTL-03 Each user can stop a share at any time.
>
> ### Statistics (STA)
> - STA-01 Count the home visits per day, week, and month.
> - STA-02 Calculate the average arrival time at home.
> - STA-03 Calculate the average departure time from home.
> - STA-04 Calculate the average duration of a ride.
> - STA-05 Calculate the total distance per day, week, and month.
> - STA-06 Calculate the time at each saved place.
> - STA-07 Show the places with the most visits.
> - STA-08 Count the rides in each period.
> - STA-09 Compare each period with the period before it.
>
> ### API (API)
> - API-01 Give read access to the current location, the history, and the statistics.
> - API-02 Send events for arrivals, departures, and alerts.
> - API-03 Send webhooks to other systems.
> - API-04 Accept data from Home Assistant.
> - API-05 Show each user in Home Assistant as a device tracker with sensors.
>
> ### Later: needs a custom phone app (LATER)
> - Crash detection. Fall detection. Walk pattern detection.
> - Phone use while the user drives.
> - Silent SOS, and a panic button that starts a call.
> - Bluetooth tag tracking.
> - Vehicle tag on the phone during the ride.
>
> ### Not in scope
> - Local crime data. Not practical in Costa Rica.
> - Data breach alerts and ID theft monitoring. Not location functions.
>
> ## 7. Phase 1 deliverables
>
> 1. `CLAUDE.md` for this project. Include the guardrails, the reused practices from sibling projects, and the commands to build, test, and run.
> 2. `docs/requirements.md`: the list above, cleaned up. Add acceptance criteria for each ID. Mark each ID as v1, v2, or later.
> 3. `docs/decisions/`: one ADR per open decision D1–D7. Each ADR has options, trade-offs, a recommendation, and a "decided by [maintainer]" field that stays empty until I answer.
> 4. `docs/data-model.md`: tables and fields, mapped to the OwnTracks fields from Phase 0.
> 5. `docs/plan.md`: milestones. Milestone 1 is the smallest useful slice: receive OwnTracks data, keep it, show it on a map for 1 user.
> 6. A list of the questions that block you. Put them at the end of your report.
>
> ## 8. How to report
>
> - First line: the result.
> - Then risks, before the actions they apply to.
> - Then details, only where needed.
> - Last line: the decision you need from me.
>
> the goal of this prompt is a full spec-kit level delivery of the whole project

## 2. Follow-ups that changed scope

1. "don't stop for my approval. keep going through the whole prompt until specs are fully completed." Phase 0 and
   Phase 1 ran in one pass. The ADRs carry recommendations; the "Decided by maintainer" fields stay empty.
2. "this was ponytail https://github.com/DietrichGebert/ponytail": ponytail is a third-party plugin, not a sibling
   repo. Its rules were vendored into the `coder` agent.
3. Latest scope message (2026-12-04):

   > [the similarly named repo] is a server setup log. it's very different from this project. let's just think creative names for
   > this. I was fancying "tracklytics" but can be changed. git will record only code, but all database will be hosted
   > locally. either sqlite or postgres or mongo, whatever but coordinates way away from git. we could limit only
   > family phones to the tracker only but that's away from this project's scope, that server security and it's
   > different. alerts do not use ntfy, correct, must be push or just silent in the app if supported. else silent
   > until smtp or similar approach is defined. did I have a no-telemetry rule? i don't recall, we can change that.
   > keep it low but we can self-host telemetry later as well when enabled, SOS option is not core feature for now
   > anyway until the whole app is resiliency tested in prod. many requirements say "for [maintainer]" or "his family" -
   > depersonalize the reqs. questions: q1: answered before, rename. q2: parallel. q3: yes. q4: no. that should be a
   > setup config in the app, not done now and even less under dev stage. q5: forever, we'll talk aggregation if
   > storage becomes a problem. q6. sure. q7: adults only, android first. q8: not yet, will be on [the same host]. q9. yes.
   > q10: hmm good idea, yes. q11. yes. use mermaid for architecture maps. oh on the definition of ride, allow custom
   > stalling between points; traffic varies and in this country you can be sitting still 10min without arriving and
   > [the commercial service] cuts the trip. or just cut but allow a merge post activity on some gap. i just saw that's stay for 15min
   > on 100m. spec done with this, make your better calls and build the app, go

   Result: renamed to tracklytics, SQLite in a local data folder, the spec updated with the answers, and M1–M4 built.


## Follow-up 2026-12-10: dashboard makeover

   > the ui looks like a wireframe. I think we're at a good spot to do a proper makeover of the frontend page. what
   > would make it friendlier and prettier? I like the brutalist web design of my skimmer project. but idk is that-s
   > the best

   Three mockups were made (soft brutalism, full Skimmer style, calm app look). The maintainer chose:

   > full app soft brutalism, i like it.

   Result: docs/ui-style.md and the new look on every page.
