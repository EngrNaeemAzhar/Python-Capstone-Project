# 10-Minute Pitch Script & 5-Minute Code Q&A Sheet

## 10-Minute Presentation Outline (Simple, Direct Delivery)
1. **0:00–1:30 | Problem (Khushab Sugarcane Reality)**
   - Show `architecture_diagram.png` title or slide 1.
   - State real discovery findings: *5 sugarcane farmers in Khushab district (8–18 acres, average 12.6 acres) pay Rs 1,200/acre in labour only for manual backpack spraying.* Tall dense cane (6–12+ ft) makes walking hard, risks sharp-leaf injury, and causes uneven spray coverage.
2. **1:30–3:00 | Existing Tools & Our Gap**
   - Mention 3 verified tools: **DJI SmartFarm** (requires DJI hardware), **DroneDeploy Ag** ($1,908/yr cloud mapping), and **Mission Planner/QGC** (autopilot setup, no refill or PKR quote).
   - **Our product:** Free, hardware-free browser app combining path optimization + overlap map + refill/battery logistics + PKR quote.
3. **3:00–5:30 | Live Demo (or Screenshots + `sample_coverage_map.png` / `irregular_field_demo.png`)**
   - Walk through selecting **Farmer 4 (12 acres)** or **Skewed Canal Plot**, setting crop height to **9 ft** (warning banner triggers), switching drone profile from **Gatkal Trial (12 L)** to **DJI Agras T25 (20 L)**, toggling **overlap (2x+)** vs **missed strips**, and downloading the **WhatsApp-ready quote**.
4. **5:30–7:30 | Real Simulation Results**
   - Show `strategy_comparison.png`: Across 8 fields, **Headland + Optimal** drops turns from **110.25 (Perpendicular) to 71.25 (-35.4%)** and reduces missed boundary area from **0.05% to 0.01%** (and on the 3 irregular plots, **0.13% → 0.02%**).
   - Show `fleet_comparison.png`: On 12.6 acres, **Gatkal trial** needs **117.9 min flight (185.9 min total, 17 refills)** vs. **DJI Agras T25: 37.7 min (65.7 min total, 7 refills)** vs. **T40: 28.6 min (48.6 min total, 4 stops)**. Highlight literature validation: **117.9 min** vs. Gatkal's published **2.53 ha/h = 120.9 min** (2.5% match!).
5. **7:30–9:00 | Cost Break-Even & Business Model**
   - Show `cost_sensitivity.png`: Break-even vs. manual baseline is **Rs 1,200/acre** (Rs 15,120 on 12.6 acres). At Rs 1,000/acre, farmer saves **Rs 2,520 (16.7%)**; at Rs 1,400/acre, manual is cheaper by Rs 2,520.
   - Revenue idea: Free for farmers to estimate/share quotes; optional low-cost listing/lead fee for local Punjab spray operators later.
6. **9:00–10:00 | Limitations, Honesty & Next Steps**
   - Geometric planning estimate only (not live drift/wind trial). Next step: replace placeholder drone rate with 1–2 confirmed local operator quotes and collect 5+ live farmer WhatsApp feedback rows in `USER_TEST_LOG_TEMPLATE.csv`.

## 5-Minute Code Q&A Cheat Sheet (Know These 4 Functions Cold)
- **How does `rotate()` work in `planner.py`?**
  Shapely rotates the polygon by `-angle_deg` around its centroid so arbitrary angled fields become horizontal. Then we draw horizontal lines every `swath * (1 - overlap)` meters, intersect/clip them to the rotated polygon, and rotate the segments back by `+angle_deg`.
- **Why did we add `buffer(-swath/2)` for the headland pass?**
  Insetting the boundary by half a swath creates the exact flight path where the outer spray edge hugs the field border, eliminating missed triangular wedges along angled edges (cutting missed area on irregular plots from ~0.13% down to 0.02%).
- **How are Overlap (2x+) and Missed polygons calculated?**
  Each pass line is buffered by `swath/2` and clipped to the field. Pairwise intersections (with bounding-box pruning for speed) find every patch covered by 2 or more passes (`overlap_poly`). Single-pass = `covered_union.difference(overlap_poly)`. Missed = `field_poly.difference(covered_union)`.
- **How did you make the 0°–175° optimization fast?**
  During angle search, `find_optimal_angle_plan()` passes `compute_layers=False` to skip expensive pairwise overlap polygon intersections across all 36 angles, picks the angle minimizing `(num_turns, total_distance_m)`, and computes exact coverage layers only once for the winner.

## Bonus: 1 Smart Question to Ask a Classmate
- *"What was the hardest edge case or failure mode in your code, and how would you validate your result with real users or data outside your test set?"*
