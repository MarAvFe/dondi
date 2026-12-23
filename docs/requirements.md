# Requirements

Style: ASD-STE100. Words: [glossary](glossary.md). Each ID has a release tag:
**v1** (milestones M1–M4), **v2** (M5–M7), or **later** (needs a custom phone app).
Each acceptance criterion has an ID (`LOC-01.1`). Tests use that ID in their name.

"The server" is this project. "The phone app" is OwnTracks for Android, unless an ID says otherwise.
Marks: **[new]** = an ID that Phase 1 added to close a gap. **[changed]** = text changed from the brief.

## Principles (apply to every ID)

- P-1 Default deny. A user sees no data of a subject without a share from its owner.
- P-2 The server makes no call to an external service without an approval in `docs/DECISIONS.md`. No third-party telemetry. Self-hosted telemetry can come later, off by default.
- P-3 The server keeps the minimum data. It drops `SSID` and `BSSID`.
- P-4 The server stores all times in UTC. It shows times in `America/Costa_Rica`.
- P-5 Text for the family is in Costa Rican Spanish. Internal text is in English.

## Location (LOC)

### LOC-01 — v1
Show the live location of each subject that the user can see.
- `LOC-01.1` The map shows the most recent accepted point of each visible subject.
- `LOC-01.2` The map shows the age of each point, for example "hace 3 min".
- `LOC-01.3` The map updates within 10 s after the server accepts a new point.
- `LOC-01.4` The phone app of each user shows the subjects that the user can see. The POST response carries them.

### LOC-02 — v1
Show the direction and speed of each subject.
- `LOC-02.1` The map shows speed in km/h when the point has a speed.
- `LOC-02.2` The map shows direction as an arrow when the point has a course.
- `LOC-02.3` The map shows no speed when the point is older than 5 min.

### LOC-03 — v1
Keep a location history. Show past routes and places.
- `LOC-03.1` The user selects a subject and a date range. The map shows the route for that range.
- `LOC-03.2` The route excludes points with an accuracy worse than 100 m.
- `LOC-03.3` The history shows the stays and visits in the range (from M5).
- `LOC-03.4` After a purge, the route uses the kept ride lines (DAT-05).
- `LOC-03.5` The history opens on the last 30 days. Buttons select 1 month, 1 week, 1 day or a custom range. **[new]**
- `LOC-03.6` The history opens on the user's own subject. **[new]**
- `LOC-03.7` The route does not join two points more than 2 min and 250 m apart with a full line. It shows a thin broken line. **[new]**
- `LOC-03.8` The history first shows a summary with one point per 10 s. Then it shows all points. **[new]**
- `LOC-03.9` A change of person, period or date loads the history at once. There is no button to load it. **[new]**

### LOC-04 — v1 [changed]
Make heatmaps from the location history. Moved from v2 after the pilot (2026-12-05).
- `LOC-04.1` The user selects a subject and a period. The map shows a heatmap of the time spent.
- `LOC-04.2` The heatmap uses aggregates. It works for periods older than the purge limit (from M6).

### LOC-05 — v1
Send an alert when a subject arrives at a place or leaves it.
- `LOC-05.1` The server finds arrivals and departures from points. It does not depend on the phone.
- `LOC-05.2` One crossing makes one alert. Points that move near the border do not make more alerts.
- `LOC-05.3` A point older than 10 min makes no alert. It updates the state only (DAT-02).
- `LOC-05.4` The server sends places to the phone as phone regions with `setWaypoints`.

### LOC-06 — v2
Send an alert when a subject does not arrive at the expected time.
- `LOC-06.1` A rule has a place, days of the week, and a latest time.
- `LOC-06.2` The server sends the alert at the latest time if no visit started.
- `LOC-06.3` If the last point is older than 30 min, the alert tells this.

### LOC-07 — v1
Send an alert when a subject goes out of a safe zone. A safe zone is a polygon or a circle. **[changed]**
- `LOC-07.1` The user draws a polygon on the map, or sets a center and a radius.
- `LOC-07.2` The server sends the alert when 2 accepted points in a row are outside.
- `LOC-07.3` A rule can have active hours, for example school days 07:00–14:00.
- `LOC-07.4` When a place is less than 12 px from its center to its border on the screen, the map shows a pin of
  fixed size at its center instead of the shape. **[new]**

### LOC-08 — v2
Send an alert when 2 subjects are near each other.
- `LOC-08.1` The rule has 2 subjects and a distance, or 2 subjects and a place.
- `LOC-08.2` The server uses the most recent points. Both points must be newer than 10 min.
- `LOC-08.3` The server sends no new alert until the subjects separate by 2 × the distance.

### LOC-09 — v2
Show a street-level picture of the location. **[changed]**
- `LOC-09.1` The dashboard shows a link "Ver en Street View" for a point.
- `LOC-09.2` The server makes no call to Google. Only the click of the user opens Google (ADR-008).

### LOC-10 — v2
Receive points from other trackers, for example pet, car and IoT trackers.
- `LOC-10.1` The server receives the OsmAnd protocol (query, form and JSON formats).
- `LOC-10.2` The server receives the OwnTracks protocol from devices that are not phones.
- `LOC-10.3` Each tracker is a device of a subject. A thing subject has an owner user.
- `LOC-10.4` The server keeps unknown fields in `extra`.

### LOC-11 — v2
Import old location history.
- `LOC-11.1` The server imports Google Takeout `Records.json` and the phone Timeline export.
- `LOC-11.2` The server imports GPX files.
- `LOC-11.3` An import is idempotent. A second import of the same file adds no points.
- `LOC-11.4` Imported points make no alerts.


### LOC-12 — v1 [new]
Suggest places that the user goes to often.
- `LOC-12.1` A suggestion needs 3 stops or more of 1 h or more within 150 m, in the last 30 days.
- `LOC-12.2` The server does not suggest a place within 50 m of a saved place of the user.
- `LOC-12.3` The server makes suggestions only from the stops of the user. Shares do not give suggestions.
- `LOC-12.4` The user selects a suggestion. The map shows its circle, and the user gives a name and saves it.
## Device (DEV)

### DEV-01 — v1
Show the battery level of each phone.
- `DEV-01.1` The map shows the battery level and the charge state of the latest point.

### DEV-02 — v1
Send an alert when the battery level is low.
- `DEV-02.1` The default limit is 15 %. The user can change it.
- `DEV-02.2` The server sends 1 alert per discharge. It sends again after the phone charges.

### DEV-03 — v1
Send a battery saver reminder when the server finds gaps between points.
- `DEV-03.1` A gap starts when no point arrives for 45 min (3 missed pings).
- `DEV-03.2` After 3 gaps in 7 days, the server sends a reminder to the owner of the phone.
- `DEV-03.3` The server asks the phone for `status` once each day. The reminder names the cause: battery optimization, power save, or location permission.
- `DEV-03.4` The reminder has a link to the family guide page for that cause.


### DEV-04 — v1 [new]
Let the owner rename a phone.
- `DEV-04.1` The owner changes the name of a phone on the phones page. The phone keeps its OwnTracks device ID and its setup.

### DEV-05 — v1 [new]
Let the owner remove a revoked phone that has no data. Added 2026-12-10.
- `DEV-05.1` The owner deletes a revoked phone that has no points and no transitions. The server refuses all other phones.
- `DEV-05.2` A revoked phone with points stays. The page tells the owner that a deletion would remove its history.
## Driving (DRV)

### DRV-01 — v2
Send an alert when the speed is more than the limit.
- `DRV-01.1` The user sets a limit per subject. Default: 100 km/h.
- `DRV-01.2` The server sends the alert when 2 points in a row in 60 s are more than the limit.
- `DRV-01.3` Points with an accuracy worse than 50 m do not count.
- `DRV-01.4` The alert applies only to rides of type driver or motorcycle, or unknown.

### DRV-02 — v2
Show a driving summary for the group.
- `DRV-02.1` The summary shows each visible subject: rides, distance, driving time, maximum speed, speed alerts.
- `DRV-02.2` It uses only rides of type driver and motorcycle.

### DRV-03 — v2
Show a driving report for each subject. The report shows the maximum speed.
- `DRV-03.1` The report lists each ride: start, end, distance, duration, maximum speed, average moving speed.
- `DRV-03.2` The report shows the point of the maximum speed on the map.

### DRV-05 — v2 [new]
Find the stays of each subject.
- `DRV-05.1` A stay needs 15 min within 100 m by default. Each user can change both values.
- `DRV-05.2` A stop shorter than 5 min, for example in traffic, does not end the ride. **[changed]**

### DRV-06 — v2 [new]
The user can merge rides after the rides end.
- `DRV-06.1` The user selects 2 or more rides in a row and merges them into 1 ride.
- `DRV-06.2` The user can split a merged ride again.

### DRV-07 — v1 [new]
Change the phone to move mode during a ride. Added after the pilot (2026-12-05, Q14 option A).
- `DRV-07.1` A phone in significant mode moves at 20 km/h or more. The next response sets move mode.
- `DRV-07.2` A phone in move mode stays within 100 m for 5 min. The next response sets significant mode.
- `DRV-07.3` The server does not change quiet or manual mode. It sends only the `monitoring` key, except for DRV-07.6. **[changed]**
- `DRV-07.4` The setting `AUTO_MOVE_MODE=0` stops this function. The QR code then sets remote configuration off.
- `DRV-07.5` The owner of a phone turns this function off for that phone. A phone in move mode then gets significant mode in the next response. **[new]**
- `DRV-07.6` The owner sets the time between points in move mode: 5, 10, 30 or 60 s. Else the phone keeps its own setting. **[new]**

### DRV-04 — v1 [changed]
Give each ride a type.
- `DRV-04.1` Types: on foot, bicycle, driver, passenger, motorcycle, other, unknown. **[changed]**
- `DRV-04.2` An average moving speed of 21 km/h or more gives a car ride. Less than 12 km/h gives "on foot". Else the type is "unknown". **[changed]**
- `DRV-04.3` Each user sets "driver" or "passenger" in the profile. Each car ride of that user gets this type. Default: driver. **[new]**
- `DRV-04.4` The user or the owner of the subject changes the type after the ride ends. The server keeps a type that a user set. **[changed]**
- `DRV-04.5` (v2) The user can set the type of many rides in one step.
- `DRV-04.6` (v2) Driving statistics use driver and motorcycle only. They show the count of "unknown" rides.

### DRV-08 — v1 [new]
Start and end each ride without an action from the user.
- `DRV-08.1` A ride starts when the subject leaves a circle of 100 m around its last stop. The history shows it within 60 s.
- `DRV-08.2` A ride ends after 5 min within 100 m. It also ends after 15 min without a point.
- `DRV-08.3` A ride must go 250 m from its start and 300 m in total. Else the server ignores it.
- `DRV-08.4` Hidden points and points in a privacy zone are not part of a ride.
- `DRV-08.5` The history shows the start, end, distance, average moving speed and type of each ride. A ride shows no point that the route does not show.
- `DRV-08.6` A tap on a ride shows its duration, distance, average moving speed and top speed. The top speed comes from the points that the route shows. **[new]**

## Communication (COM)

### COM-01 — v1
Do not make an in-app chat. Show direct links to external apps: phone call, WhatsApp, Signal.
- `COM-01.1` Each user sets a phone number. The dashboard shows `tel:`, WhatsApp and Signal links.
- `COM-01.2` The links open the app on the phone. The server makes no call.

### COM-02 — v1
The user can send the current location manually.
- `COM-02.1` The phone app button "publish" sends a point with `t=u`. The server marks it as manual.
- `COM-02.2` The dashboard can ask a phone for a point. The request rides on the next POST response (`reportLocation`).

### COM-03 — later
Examine an SOS trigger on the phone. Record the result in an ADR.
- `COM-03.1` The ADR compares: Traccar Client SOS button, Home Assistant companion app action, 3 manual sends in 60 s, and an automation app with the OwnTracks intent.
- `COM-03.2` The ADR checks each option against the telemetry guardrail.
- `COM-03.3` The server accepts `alarm=sos` (OsmAnd) and makes an SOS alert to all users with an alerts share.

## Control (CTL)

### CTL-01 — v1
Each user sets who can see the location.
- `CTL-01.1` A new user shares nothing.
- `CTL-01.2` A share has an owner, a receiver and scopes: live, history, alerts (statistics from v2).
- `CTL-01.3` Every read path checks the share. This includes the dashboard, the API, alerts, webhooks and the POST response.

### CTL-02 — v1
Each user can share the location for a set time.
- `CTL-02.1` The user sets an end time or a duration: 1 h, 8 h, 24 h, or a date.
- `CTL-02.2` At the end time the receiver loses access within 1 min.

### CTL-03 — v1
Each user can stop a share at any time.
- `CTL-03.1` The receiver loses access at the next request.
- `CTL-03.2` The server stops sending the subject in POST responses at once.
- `CTL-03.3` The dashboard tells the owner that the phone app of the receiver can keep the last point. Assumption A7 tests a fix.

### CTL-04 — v1 [new]
Show each user who can see the location now.
- `CTL-04.1` The dashboard lists the active shares of the user, with scopes and end times.

### CTL-05 — v1 [new]
Record each read of the location of a subject by another user or a token. Show the record to the owner.
- `CTL-05.1` The record has time, reader, scope and the period read.
- `CTL-05.2` The owner sees the records of the last 90 days.

### CTL-06 — v2 [new]
Each user can share an approximate location.
- `CTL-06.1` An approximate share shows a 2 km cell, not the point.

### CTL-07 — later [new]
A guardian can manage the shares of a child user. Blocked by question Q7.

## Statistics (STA)

All statistics use the local day (`America/Costa_Rica`). The week starts on Monday.

### STA-01 — v2
Count the home visits per day, week and month.
- `STA-01.1` A home visit is a visit to the place marked "home" of the subject.

### STA-02 — v2
Calculate the average arrival time at home.
- `STA-02.1` The arrival time of a day is the start of the last home visit that starts before 04:00 next day.
- `STA-02.2` The server shows the median and the mean.

### STA-03 — v2
Calculate the average departure time from home.
- `STA-03.1` The departure time of a day is the end of the first home visit that ends after 04:00.

### STA-04 — v2
Calculate the average duration of a ride.
- `STA-04.1` Per vehicle type. Rides shorter than 200 m do not count.

### STA-05 — v2
Calculate the total distance per day, week and month.
- `STA-05.1` Distance is the sum of ride distances. Points with an accuracy worse than 100 m do not count.

### STA-06 — v2
Calculate the time at each saved place.
- `STA-06.1` The server adds the seconds of all visits to each place per day, week and month.

### STA-07 — v2
Show the places with the most visits.
- `STA-07.1` The list includes stays outside saved places, grouped by 150 m clusters.

### STA-08 — v2
Count the rides in each period.
- `STA-08.1` A ride counts in the period of its start time. Rides shorter than 200 m do not count.

### STA-09 — v2
Compare each period with the period before it.
- `STA-09.1` Each statistic shows the change against the previous period of the same length.

## API (API)

### API-01 — v1 (current location) / v2 (history and statistics)
Give read access to the current location, the history and the statistics.
- `API-01.1` Each consumer has its own token. The admin can stop a token.
- `API-01.2` A token reads only what its owner user can see (CTL-01.3).
- `API-01.3` The server keeps only a hash of each token.

### API-02 — v2
Send events for arrivals, departures and alerts.
- `API-02.1` A consumer can read events since a cursor.

### API-03 — v2
Send webhooks to other systems.
- `API-03.1` Each webhook has a signature (HMAC-SHA256) and a delivery ID.
- `API-03.2` The server tries again with backoff for 24 h.
- `API-03.3` A webhook URL needs an approval entry if its host is outside the tailnet (P-2).

### API-04 — v2
Receive data from Home Assistant.
- `API-04.1` Home Assistant sends points with a token that has the scope `ingest`.

### API-05 — v2
Show each subject in Home Assistant as a device tracker with sensors.
- `API-05.1` Battery level, speed, current place and the age of the point are sensors.

## Accounts and onboarding (ACC) [new]

### ACC-01 — v1
Each user logs in to the dashboard with a personal account.
- `ACC-01.1` Passwords use Argon2. Login has a rate limit.

### ACC-02 — v1
Each device has its own credential.
- `ACC-02.1` The server rejects a POST when `X-Limit-U` and `X-Limit-D` do not match the credential.
- `ACC-02.2` The admin can stop one device. Other devices continue.

### ACC-03 — v1
The dashboard shows a QR code that configures the phone app.
- `ACC-03.1` The QR code holds an `owntracks:///config?inline=` URL with server URL, user, device, password and `tid`.
- `ACC-03.2` The QR code shows once. The dashboard can make a new credential.
- `ACC-03.3` The QR code is also a link to the same URL. On the phone that will run the app, a tap opens OwnTracks. **[new]**

### ACC-04 — v2
Each user can export the personal data.
- `ACC-04.1` The export is GeoJSON and CSV.

### ACC-05 — v2
Each user can delete the personal history.
- `ACC-05.1` The dashboard tells the user that backups keep the data for 3 weeks more.

### ACC-06 — v1 [new]
The admin adds users and phones from the dashboard. Added after the pilot (2026-12-05).
- `ACC-06.1` The admin makes a user on the "Personas" page. The page shows the first password one time.
- `ACC-06.2` The admin makes a phone for another user. The page shows its QR code one time.
- `ACC-06.3` The admin moves an own phone and its points to another user. The server then revokes that phone.
- `ACC-06.4` The "Personas" page shows no location data. Other users get a 404.
- `ACC-06.5` The admin sets a new password for a user. The user sees this reset in the read log.

### ACC-07 — v1 [new]
Each user can select a dark look and a 24-hour clock on the profile page. Added 2026-12-10.
- `ACC-07.1` The profile page has a "Tema oscuro" switch. All pages then show a carbon background.
- `ACC-07.2` The browser keeps the choice. Each phone or computer has its own choice. The server stores nothing.
- `ACC-07.3` The profile page has a "Reloj de 24 horas" switch. All times then show as 14:05, not as 2:05 p. m.

## Data (DAT) [new]

### DAT-01 — v1
Keep each point one time only.
- `DAT-01.1` A repeated message from the same device with the same `tst` adds no point.

### DAT-02 — v1
Keep late points but do not alert on them.
- `DAT-02.1` The server accepts points out of order. Statistics use `tst`, not the arrival time.

### DAT-03 — v1
Mark points that are not plausible.
- `DAT-03.1` A point that needs a speed above 300 km/h from the previous point gets the flag `implausible`.
- `DAT-03.2` A flagged point makes no alert.

### DAT-06 — v1 [new]
The owner hides a wrong point. The server deletes nothing. Added after the pilot (2026-12-05).
- `DAT-06.1` A hidden point is not in the route, the heatmap or the latest location.
- `DAT-06.2` The owner shows a hidden point again. Users with a history share cannot hide points.

### DAT-04 — later [changed]
Remove old points after a set time, only if storage becomes a problem (ADR-009).
- `DAT-04.1` The purge removes a whole month of points per subject.

### DAT-05 — v2
Calculate and keep aggregates before any purge.
- `DAT-05.1` The purge stops if the aggregates for that month are not complete.
- `DAT-05.2` The server keeps ride lines, stays, visits, daily statistics and heatmap cells.

## Privacy zones (PRV) [new]

### PRV-01 — v1 [new]
Add privacy zones. A privacy zone is an area where the server stores no location. Added 2026-12-06.
- `PRV-01.1` A user marks a place as a privacy zone. The zone is a circle or a polygon.
- `PRV-01.2` The server stores no point from inside a privacy zone. No table holds the coordinates of such a point.
- `PRV-01.3` When a phone enters a zone, the server stores one point on the border. It is the border point nearest to the last stored point.
- `PRV-01.4` When a phone leaves a zone, the server stores one point on the border, nearest to the first point outside. Then it stores that point.
- `PRV-01.5` A point is inside when its distance to the zone is less than its accuracy. The server uses 100 m at most.
- `PRV-01.6` Phones do not receive privacy zones as regions. Rules cannot use them.
- `PRV-01.7` A phone transition inside a zone loses its coordinates.
- `PRV-01.8` A point inside a zone still shows that the phone is alive. The server makes no gap for it.
- `PRV-01.9` The places page tells the user that points stored before the zone are hidden from others and not deleted.
- `PRV-01.10` A privacy zone is no more than 400 m from its center to its farthest point.
- `PRV-01.11` The places form does not let the user set a larger privacy zone. It limits the radius and refuses a
  polygon corner that makes the zone too large. **[new]**

### PRV-02 — v1 [new]
Hide the points that the server stored before a zone existed. The server deletes nothing. Added 2026-12-06.
- `PRV-02.1` When the owner makes a zone, the server hides each stored point inside it from every other user.
- `PRV-02.2` The owner still sees the hidden points. A hidden point is not the latest location of the subject.
- `PRV-02.3` When the owner deletes a zone, the server shows again each point that no other zone covers.
- `PRV-02.4` A border point is never hidden by a zone.

### PRV-03 — v1 [new]
Show a privacy zone to other users as one heat area. Added 2026-12-06.
- `PRV-03.1` The heatmap of another user shows the zone as one even heat area. It has no points inside.
- `PRV-03.2` The heat of the zone is the time that the subject spent inside it in the period.
- `PRV-03.3` The time includes hidden stored points and the time between an entry and an exit border point.
- `PRV-03.4` A zone is never in the route, the live map or the places of another user.

## Operation (OPS) [new]

### OPS-01 — v1 [changed]
Keep all state in one data folder. The setup guide shows how to put it on an encrypted volume.
- `OPS-01.1` The database, the map file and the secrets are in `DATA_DIR`. Nothing else holds state.
- `OPS-01.2` When the database cannot open, the POST returns 503. The phone keeps the points (F7).

### OPS-02 — v1
Make backups each night. Copy them each week to a second site (ADR-006).
- `OPS-02.1` Each night a backup copies the database to a second site.
- `OPS-02.2` Each week a copy goes to a second site. The server keeps 2 weekly copies and 7 daily copies.
- `OPS-02.3` A failed backup sends an alert to the admin.

### OPS-03 — v1
Test a restore each month. Send an alert if the test fails.
- `OPS-03.1` The test restores the latest dump into a temporary database and compares row counts.
- `OPS-03.2` The admin page shows the date of the last passed test.

### OPS-04 — v1
Show server health in a Grafana that the operator already has.
- `OPS-04.1` A metrics page gives points per hour, alert delivery errors and backup age. Only a staff token can read it.

### OPS-05 — v1
Show the server only on the tailnet. Bind no port to the LAN or the internet (ADR-002).
- `OPS-05.1` The compose file binds the app to `127.0.0.1` only.
- `OPS-05.2` A device on the LAN, outside the tailnet, cannot open the server.

### OPS-06 — v1
Run all checks with one command: `./selftest.sh`.
- `OPS-06.1` The command prints `SELFTEST PASS` and exits with 0 only when all checks pass.

## Later: needs a custom phone app

| ID | Function |
|---|---|
| LATER-01 | Crash detection |
| LATER-02 | Fall detection |
| LATER-03 | Walk pattern detection |
| LATER-04 | Phone use while the user drives |
| LATER-05 | Silent SOS, and a panic button that starts a call |
| LATER-06 | Bluetooth tag tracking |
| LATER-07 | Vehicle type set on the phone during the ride |

## Not in scope

- Local crime data. Not practical in Costa Rica.
- Data breach alerts and ID theft monitoring. They are not location functions.
- An in-app chat (COM-01).
- iPhone support in v1. Android comes first. The protocol permits iPhone later.
