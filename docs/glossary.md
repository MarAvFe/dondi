# Glossary and controlled words

All requirement and design documents use these words with these meanings only.
STE (ASD-STE100) lets a project add "technical names" and "technical verbs". The words below marked
**not STE?** are probably not approved words in the STE dictionary. I did not check the licensed
dictionary. The cheapest check: ask ASD for the free copy of the specification (asd-ste100.org).

## Words to use

| Word | Meaning | STE status |
|---|---|---|
| user | A person with an account on the server | STE |
| group | The set of users that can share with each other (the family) | STE |
| admin | The user that manages the server. The admin has no special right to see locations | not STE? (technical name) |
| subject | A person or a thing whose location the server keeps. A user is a subject. A car or a pet tracker is a subject | technical name |
| device | A phone or a tracker that sends points for one subject | STE |
| point | One location report from a device: time, position, accuracy, speed, battery | STE |
| location | The position of a subject. "Live location" is the most recent accepted point | STE |
| place | A named area: a circle (center and radius) or a polygon | STE |
| safe zone | A place with an "outside" alert. LOC-07 uses it | technical name |
| share | A permission from one user (the owner) to another user. It has a scope and a time limit | STE (verb); noun is a technical name |
| scope | The kind of data a share permits: `live`, `history`, `statistics`, `alerts` | technical name |
| stay | A period in which a subject stays within 100 m for 15 min or more. Each user can change both values (DRV-05) | technical name |
| visit | A stay inside a saved place | STE |
| ride | The movement of a subject from one stop to the next stop, by any means | STE |
| vehicle type | The type of a ride: on foot, bicycle, driver, passenger, motorcycle, other, unknown (DRV-04) | technical name |
| stop | A period of 5 min or more within 100 m. It ends a ride (DRV-08.2). A stay is a long stop | STE |
| average moving speed | The distance of a ride divided by its time in movement. Parts slower than 3 km/h do not count | technical name |
| car ride | A ride with an average moving speed of 21 km/h or more. Its type comes from the profile (DRV-04.3) | technical name |
| rule | The condition for an alert, for example "Ana leaves School" | STE |
| alert | A message that the server sends when a rule becomes true | not STE? |
| channel | A path for alerts: ntfy, webhook, OwnTracks app | not STE? (technical name) |
| statistics | Values that the server calculates from points, stays and rides | not STE? (technical name) |
| aggregate | A statistic that the server keeps after it removes the points | not STE? |
| purge | To remove old points after the aggregates exist | not STE? (use "remove" in instructions) |
| function | A thing the system can do | STE |
| dashboard | The web pages of each user | not STE? (technical name) |
| token | A secret that identifies one API consumer | not STE? (technical name) |
| consumer | A program that reads the API, for example Home Assistant | not STE? |
| webhook | An HTTP message that the server sends to a consumer | not STE? (technical name) |
| heatmap | A map that shows where a subject spent time, by color | not STE? (technical name) |
| polygon | A closed area with straight sides | technical name |
| ingest | To receive, check and keep points from devices | not STE? (use "receive" in instructions) |
| tailnet | The private Tailscale network | not STE? (technical name) |
| gap | A period with no points when the server expects points | STE |

## Words not to use

| Do not use | Use |
|---|---|
| trip, journey, drive (noun) | ride |
| insight(s) | statistics |
| feature(s) | function |
| geofence | place |
| circle (for the family) | group |
| fix, position report, sample | point |
| bubble | approximate share |
| friend | user in the group |
| hidden point | A point that its owner hid. The server keeps it, but the route, heatmap and latest location skip it (DAT-06) | not STE? ("hide" may not be an approved verb) |
| move mode | OwnTracks monitoring mode 2: a point each 10 s. Used during a ride (DRV-07) | not STE? (app term) |
| significant mode | OwnTracks monitoring mode 1: a point after 500 m or each 15 min | not STE? (app term) |
