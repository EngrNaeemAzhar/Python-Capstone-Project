# Proposal: Cane Spray Planner (Track B, Product)

**Repository:** https://github.com/EngrNaeemAzhar/Python-Capstone-Project

## 1. Problem
Once sugarcane grows tall, people cannot walk into the field to apply pesticides or fertilizer. Manual spraying becomes slow, hard on workers and uneven. Farmers in Khushab district, Punjab, hire spray operators (they do not own drones). Drone spraying is being promoted in Punjab, but a farmer or operator still has to plan each job: which route, how long it takes, how many tank refills and battery swaps, how much chemical, and what it will cost.

## 2. Evidence (from at least 5 potential users)
Five farmers were interviewed. Answers below are as they gave them.

| # | Who (farmer / operator) | Field size | Current spraying method and cost per acre | Main pain point | Would they use or pay for a planning/quote tool? |
|---|---|---|---|---|---|
| 1 | Farmer | 10 acres, rectangular | Hired labour, Rs 1,200/acre (labour only, chemical not included) | Difficulty of walking into tall cane | Use: yes. Pay: yes, no specific amount yet |
| 2 | Farmer | 15 acres, rectangular | Hired labour, Rs 1,200/acre (labour only, chemical not included) | Slow work and uneven coverage | Use: yes. Pay: maybe |
| 3 | Farmer | 8 acres, rectangular | Hired labour, Rs 1,200/acre (labour only) | Hard to find labour, slow work | Use: yes. Pay: only if free |
| 4 | Farmer | 12 acres, rectangular | Hired labour, Rs 1,200/acre (labour only) | Getting coverage of the full crop | Use: yes. Pay: yes, if it costs less than labour |
| 5 | Farmer | 18 acres, rectangular | Hired labour, Rs 1,200/acre (labour only) | Hard to get labour, labour underperforms, slow work, full coverage issue | Use: maybe. Pay: yes, if it works well |

**What the five conversations show:**
- Field sizes ranged from 8 to 18 acres (average 12.6 acres); all five fields were rectangular.
- All five hire labour for spraying at Rs 1,200 per acre, labour only (chemical cost is extra).
- Pain points named: slow work (3 farmers), coverage that is uneven or incomplete (3), hard to find labour or labour that underperforms (2), difficulty of walking into tall cane (1).
- Four of five said they would use a planning/quote tool; one said maybe.
- On paying: three said yes (one with no amount given, one only if it costs less than labour, one only if it works well), one said maybe, and one said only if free.

**Limitation:** this is a small sample of five, and all five were farmers; no spray operator has been interviewed yet.

Published research also supports the problem: field trials of drone spraying in tall sugarcane report better canopy coverage than manual spraying (to be cited in the final report with full references I have opened).

## 3. Existing solutions and the gap
The three closest existing tools (to be verified and described accurately before submission):
1. DJI agricultural drone apps (mission planning for DJI spray drones)
2. DroneDeploy (field mapping and flight planning)
3. Mission Planner / QGroundControl (open-source survey and polygon flight planning)

**Gap:** these are general-purpose, assume you own or operate the drone, and do not give a farmer a sugarcane-specific plan with a simple job and cost quote. My tool is free, runs in a browser, and is built for farmers hiring operators.

## 4. My product
A web app (Python, Streamlit) where a farmer or operator enters a field outline, row direction, crop height and spray settings, and receives:
- A coverage path for the field (row-aligned sweeps, with the sweep angle chosen to reduce turns)
- A map showing coverage, overlaps and missed strips
- Estimated flight time, tank refills, battery swaps and chemical quantity
- A job cost quote comparing manual spraying with drone spraying, using prices from real users

**Robotics / AI core:** coverage path planning, with comparison of path strategies. Libraries: Shapely, NumPy, Streamlit. Hosted free, no hardware needed. Drone parameters (swath width, speed, tank size) are editable inputs, with defaults taken from published studies.

## 5. Success measures
- Real field shapes from Khushab used for testing
- Path strategies compared on path length, flight time, coverage and overlap
- At least 5 real users tested the live app, with their feedback and time/cost estimates recorded
- Limitation stated clearly: results are planning estimates, not measured spray deposition

## 6. Plan
- **By Fri 4 Dec (prototype):** repository set up with regular commits; field outline input; coverage path generation and map; flight time, refills and battery swaps shown; at least 2 real farmer conversations done.
- **By Fri 18 Dec:** path strategy comparison, cost quote, cane-specific settings, live hosted app, 5 users tested, product report and README (with skills profile link).
- **Smaller fallback:** if the map-drawing input is too slow to build, accept field corner coordinates or a file upload and keep the planner and quote.
