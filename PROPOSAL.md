# Proposal: Cane Spray Planner (Track B — Product)

**Student:** Naeem Azhar  
**Repository:** https://github.com/EngrNaeemAzhar/Python-Capstone-Project  
**Course / Track:** Python Capstone Project — Track B (Product)  
**Region:** Khushab District, Punjab, Pakistan  

## 1. Problem
Once sugarcane grows tall, workers cannot walk comfortably into the field to apply pesticides or fertilizer. Manual spraying becomes slow, physically taxing, and uneven. Farmers in Khushab district, Punjab, hire spray operators rather than owning drones. Drone spraying is expanding in Punjab, but a farmer or operator still needs to plan each job: which sweep angle and route to use, how long the job takes, how many tank refills and battery swaps are needed, how much spray mix is required, and what it will cost in PKR.

## 2. Evidence (5 Khushab Farmer Discovery Interviews)
Five sugarcane farmers were interviewed before building the tool. Answers below are recorded as given:

| # | Role | Field Size & Shape | Current Method & Rate | Main Pain Point | Would Use / Pay? |
|---|---|---|---|---|---|
| 1 | Farmer | 10 acres, rectangular | Hired labour, Rs 1,200/acre (labour only) | Difficulty of walking into tall cane | Use: yes. Pay: yes (no amount yet) |
| 2 | Farmer | 15 acres, rectangular | Hired labour, Rs 1,200/acre (labour only) | Slow work and uneven coverage | Use: yes. Pay: maybe |
| 3 | Farmer | 8 acres, rectangular | Hired labour, Rs 1,200/acre (labour only) | Hard to find labour, slow work | Use: yes. Pay: only if free |
| 4 | Farmer | 12 acres, rectangular | Hired labour, Rs 1,200/acre (labour only) | Getting coverage of the full crop | Use: yes. Pay: yes (if less than labour) |
| 5 | Farmer | 18 acres, rectangular | Hired labour, Rs 1,200/acre (labour only) | Hard to get labour, underperformance, slow, coverage | Use: maybe. Pay: yes (if it works well) |

**Summary of real discovery findings:**
- Field sizes ranged from **8 to 18 acres** (**average 12.6 acres**); all five plots were rectangular.
- All five pay **Rs 1,200/acre (labour only)** for manual spraying (chemicals excluded).
- Pain points: slow work (3), uneven/incomplete coverage (3), labour shortage or underperformance (2), difficulty walking into tall cane (1).
- Four of five would use a planning/quote tool; one said maybe. Three would pay conditionally, one said maybe, and one only if free.
- **Limitation:** small sample of five farmers; no spray operator quote has been confirmed yet.

## 3. Closest Existing Tools Compared
| Existing Tool | Primary Strength | Gap for Khushab Farmers |
| --- | --- | --- |
| **DJI SmartFarm App / Web** | DJI Agras fleet management, field archiving, NDVI & route sync | Assumes DJI Agras ownership; no hardware-free manual-vs-drone PKR quote |
| **DroneDeploy (Agriculture)** | Cloud aerial mapping, NDVI crop stress, stand counts & VRA zones ($1,908/yr Ag Lite, 2026) | Commercial mapping subscription; not a free browser spray-cost estimator |
| **Mission Planner / QGroundControl** | Open-source MAVLink autopilot ground stations with polygon survey grids | Autopilot setup overhead; lacks refill/battery logistics, overlap maps & PKR quotes |

## 4. Product & Robotics/AI Core
**Cane Spray Planner** is a free browser-based Python/Streamlit web app (no drone hardware required). Farmers or operators enter a field outline (preset, acreage, `(x, y)` corners, CSV, or GeoJSON), row direction, crop height, and drone profile (published trial defaults or DJI Agras T25/T40 specs) and receive:
- An optimal boustrophedon (lawnmower) + headland coverage path minimizing turn count and missed boundary strips.
- A color-coded map separating **1x covered**, **2x+ overlap**, and **missed strip** polygons.
- Estimated flight time, total job time, chemical mix volume (L), tank refills, and battery swaps (coordinated vs. separate stops).
- A PKR cost and break-even quote vs. the **Rs 1,200/acre** manual labour baseline, downloadable as a WhatsApp-ready `.txt` quote and `.csv` comparison table.

**Libraries:** Shapely, NumPy, Matplotlib, Pandas, Streamlit, Pytest.

## 5. Key Engineering References
- Gatkal, N. R., Nalawade, S. M., Shelke, M. S., Sahni, R. K., Bhanage, G. B., More, N. M., Walunj, A. A., Kadam, P. B., & Singh, S. P. (2025/2026). *A Comprehensive Study on Operational Parameters Optimization of Quadcopter Unmanned Aerial Vehicle-Based Spraying System in Sugarcane*. Sugar Tech, 28(2), 445–466. DOI: `10.1007/s12355-025-01586-2`.
- Zhang, P., et al. (2021). *Effects of Spray Parameters on the Effective Spray Width of Single-Rotor Drone in Sugarcane Plant Protection*. Sugar Tech, 23(2), 308–315.
- DJI Official Docs: SmartFarm App (`dji.com/ag-platform`), SmartFarm Web (`ag.dji.com/smartfarm-web`), Agras T25 & T40 Specifications (`dji.com/global/t40/specs`).
- DroneDeploy Agriculture (`dronedeploy.com/solutions/agriculture`) & Yields Logic 2026 pricing comparison.
- ArduPilot Mission Planner & QGroundControl documentation.

## 6. Success Measures & Scope Note
- Tested across 8 field shapes (5 interviewed farm sizes + 3 synthetic irregular plots) and 3 verified drone profiles (`results/`).
- 15/15 unit tests passing (`tests/test_planner.py`).
- Results are geometric planning estimates—not measured spray deposition or drift trials.
- 5 synthetic simulation scenarios matching the interviewed farm sizes (8–18 ac) are saved separately in `results/simulated_farmer_scenarios.csv` and labeled clearly as simulations, not live human quotes.
