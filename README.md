# Cane Spray Planner 🌾

Hardware-free **Python + Streamlit** web app for **sugarcane drone coverage path planning**, **spray/battery logistics**, and **manual-vs-drone PKR job quoting**—built for sugarcane farmers and spray operators in **Khushab district, Punjab, Pakistan**.

- **GitHub Repository:** https://github.com/EngrNaeemAzhar/Python-Capstone-Project
- **Live App (Streamlit Community Cloud):** https://python-capstone-project-vcawazkeyystuclyappttxa.streamlit.app/
- **Python Skills Profile:** *(Paste HackerRank / Kaggle / Exercism certificate URL here)*

## Key Features
- **Flexible Field Boundaries:** Khushab farmer presets (8–18 ac), rectangular acreage generator, custom `(x, y)` corner coordinates, or **CSV / GeoJSON upload** (auto-projects WGS84 `lon/lat` to local meters).
- **4 Coverage Strategies Compared:** Row-Aligned, Perpendicular, Optimal Sweeps (`0°–175°` angle search minimizing turn count then distance), and **Headland + Optimal**.
- **Exact Coverage Decomposition:** Separately computes and color-codes **1x single-pass**, **2x+ overlap**, and **missed boundary strips**.
- **Grounded Drone Presets:** Published sugarcane trial defaults (*Gatkal et al., 2025/2026*: 3.0 m swath, 3 m/s, 12 L tank, 16.5 L/acre ≈ 40.79 L/ha), **DJI Agras T25** (20 L, 4–7 m swath), and **DJI Agras T40** (40 L, 7 min loaded hover/spray).
- **Crop Height Advisory:** Flags tall/mature sugarcane (`>= 9 ft`) with target `1.5 m` canopy clearance and recommended `3 m/s` / `15%` overlap settings.
- **Job Quote & Cost Break-Even:** Compares manual labour baseline (**Rs 1,200/acre** from 5 Khushab farmer interviews) vs. editable drone operator rates, exporting a **WhatsApp-ready `.txt` quote** and **`.csv` comparison table**.

## Verified Benchmark Results (Computed by `planner.py`)
### Strategy Comparison — Average Across All 8 Test Fields (Gatkal Trial Defaults)
| Strategy | Passes | Turns | Total Dist (m) | Flight (min) | Job Time (min) | Coverage (%) | Overlap (%) | Missed (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Row-Aligned | 73.75 | 72.38 | 19,597.3 | 114.9 | 179.4 | 99.96 | 17.97 | 0.04 |
| Perpendicular | 111.38 | 110.25 | 19,670.2 | 118.5 | 183.0 | 99.95 | 17.72 | 0.05 |
| Optimal Sweeps | 73.50 | 72.25 | 19,599.1 | 114.9 | 179.4 | 99.97 | 17.95 | 0.03 |
| **Headland + Optimal** | **72.50** | **71.25** | **19,592.8** | **114.7** | **179.2** | **99.99** | **18.13** | **0.01** |

### Drone Profile Comparison — Average Interviewed Farm (12.6 acres)
| Drone Profile | Swath (m) | Tank (L) | Passes | Flight (min) | Total Job (min) | Mix (L) | Refills | Swaps | Ground Stops |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gatkal Trial (12 L) | 3.0 | 12.0 | 69 | 117.9 | 185.9 | 207.9 | 17 | 9 | 17 |
| DJI Agras T25 (20 L) | 5.5 | 20.0 | 35 | 37.7 | 65.7 | 151.2 | 7 | 3 | 7 |
| DJI Agras T40 (40 L) | 7.5 | 40.0 | 26 | 28.6 | 48.6 | 151.2 | 3 | 4 | 4 |

*Sanity check vs. published field trial:* 12.6 acres = 5.10 ha. At Gatkal et al.'s published **2.53 ha/h** capacity, expected flight time is `5.10 / 2.53 = 2.02 h` (**120.9 min**), closely matching our geometry engine's **117.9 min** estimate (within 2.5%).

## Project Structure
```
Python-Capstone-Project/
├── app.py                        # Streamlit web application
├── planner.py                    # Core geometry, path optimization & cost engine
├── run_benchmarks.py             # Reproducible 8-field & 3-drone simulation runner
├── requirements.txt              # Python dependencies
├── .streamlit/config.toml        # Clean green agricultural theme
├── PROPOSAL.md                   # Updated capstone proposal
├── PITCH_SCRIPT_AND_QA.md        # 10-min presentation script & code Q&A cheat sheet
├── USER_TEST_LOG_TEMPLATE.csv    # Blank template for future live farmer tests
├── sample_fields/                # Khushab CSV & WGS84 GeoJSON test boundaries
├── tests/test_planner.py         # 15 unit tests (all passed)
└── results/                      # Generated CSVs, PNG charts & test log
```

## Quick Start (Local or Google Colab)
```bash
pip install -r requirements.txt
pytest -v
python run_benchmarks.py
streamlit run app.py
```

## Data Transparency & LLM Disclosure
- **Real discovery data:** 5 Khushab sugarcane farmers' farm sizes (8, 10, 12, 15, 18 acres) and manual labour baseline (**Rs 1,200/acre**) are from `PROPOSAL.md`.
- **Real computed data:** All coverage maps, pass/turn counts, times, refills, battery swaps, and PKR tables in `results/` were executed directly by `planner.py` (15/15 unit tests passing).
- **Synthetic scenario data:** `results/simulated_farmer_scenarios.csv` contains 5 *modeled planning scenarios* matching the 5 interviewed farm sizes and assumed operator rates (Rs 950–1,200/acre)—clearly marked as synthetic simulations rather than live human quotes.
- **LLM assistance:** Built with Gemini assistance for code structuring, optimization, visualizations, synthetic scenario modeling, and documentation drafting.
