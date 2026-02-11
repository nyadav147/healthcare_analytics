# US Hospital Readmissions & Spend Analytics

An end-to-end, automated analytics system that analyzes US hospitals across 11 East/West Coast states to identify high-spend vs low-spend facilities and their relationship to readmissions and quality outcomes.

## Overview

This system provides healthcare analysts with tools to:
- 🎯 Target Q4 CRISIS hospitals (high spending AND high readmissions relative to state)
- 📊 Identify efficient benchmark hospitals (Q1 quadrant)
- 🔍 Understand condition-level drivers of readmissions across 6 conditions
- 📈 Compare hospitals within their state (state-specific stratification)
- 🗺️ Analyze performance across 11 states: CA, WA, OR, NY, MA, CT, RI, NH, VT, ME, FL

**All data sources are public CMS datasets. No protected health information (PHI) is used.**

## Key Innovation: State-Specific Stratification

Each hospital is classified based on **its own state's median** spending and readmission rates, not the national median. This accounts for cost of living differences across states while still providing national comparisons.

- **State-specific medians**: Used for quadrant classification
- **National medians**: Included as reference for cross-state comparison

## Quick Start

### 1. Installation

```bash
# Install required dependencies
pip install -r requirements.txt
```

### 2. Run the Complete Pipeline

Execute the agents in order:

```bash
# Step 1: Ingest CMS data (filters to 11 target states)
python agents/ingest.py

# Step 2: Harmonize and clean data (filters to acute care hospitals)
python agents/harmonize.py

# Step 3: Compute analytics and stratification metrics
python agents/analyze.py

# Step 4: Generate narrative insights
python agents/narrate.py

# Step 5: Launch interactive dashboard
streamlit run dashboard/app.py
```

The dashboard will open in your browser at http://localhost:8501

## Project Structure

```
Healthcare Analytics/
├── CLAUDE.md                 # Project specification
├── README.md                 # This file
├── requirements.txt          # Python dependencies
├── INSIGHTS.md              # Generated narrative report (after running agents)
│
├── data_raw/                # Raw data from CMS (after ingestion)
│   ├── readmissions/
│   ├── payments/
│   ├── hospital_info/
│   └── hcahps/
│
├── data_clean/              # Cleaned, harmonized data (after harmonization)
│   ├── hospitals.csv        # 781 acute care hospitals with state column
│   ├── readmissions.csv     # Readmissions data with state column
│   ├── payments.csv         # Payment data with state column
│   └── hcahps.csv          # HCAHPS data with state column
│
├── data_features/           # Computed metrics (after analytics)
│   ├── hospital_metrics.csv                        # Hospital-level metrics (state + national percentiles)
│   ├── condition_metrics.csv                       # Condition-level statistics
│   ├── hospital_stratification.csv                 # Aggregate quadrant classification
│   └── hospital_condition_stratification.csv       # Condition-specific stratification
│
├── agents/                  # Agent-based workflow
│   ├── __init__.py
│   ├── ingest.py           # Data ingestion from CMS (multi-state)
│   ├── harmonize.py        # Data cleaning and acute care filtering
│   ├── analyze.py          # Metrics computation and stratification
│   └── narrate.py          # Insight generation
│
├── dashboard/               # Interactive Streamlit dashboard
│   └── app.py              # Multi-state dashboard with state filters
│
└── logs/                    # Execution logs
```

## Agent-Based Workflow

### Agent 1: Ingestion (`agents/ingest.py`)

**Purpose**: Download and filter CMS public datasets to 11 target states

**Target States**: CA, WA, OR, NY, MA, CT, RI, NH, VT, ME, FL (East/West Coast)

**Data Sources**:
- Hospital Readmissions Reduction Program (2020)
- Medicare Inpatient Provider Utilization & Payments (2023)
- Hospital General Information
- HCAHPS (Patient Experience)

**Outputs**: Raw CSV files in `data_raw/` (1,168 hospitals filtered from national data)

```bash
python agents/ingest.py
```

### Agent 2: Harmonization (`agents/harmonize.py`)

**Purpose**: Clean, normalize, and filter to acute care hospitals

**Key Tasks**:
- Normalize hospital CCN identifiers
- Extract and add state column to all datasets
- Filter out non-acute care facilities (psychiatric, critical access, VA, DoD, children's, rural emergency)
- Handle missing values explicitly
- Align date/year formats

**Outputs**: Clean CSV files in `data_clean/` (781 acute care hospitals)

```bash
python agents/harmonize.py
```

### Agent 3: Analytics (`agents/analyze.py`)

**Purpose**: Compute metrics and implement state-specific stratification

**Quadrant Classification**:
- **Q1: Efficient** (Low Spend, Low Readmission) - Benchmark hospitals
- **Q2: Quality Problem** (Low Spend, High Readmission) - Clinical intervention needed
- **Q3: Cost Problem** (High Spend, Low Readmission) - Efficiency improvements needed
- **Q4: CRISIS** (High Spend, High Readmission) - **PRIORITY TARGETS!**

**Metrics Computed**:
- Total spending per episode
- Excess readmission ratios (ERR) for 6 conditions
- State-specific percentiles (within each state)
- National percentiles (across all states)
- State-specific median thresholds for quadrant classification
- Condition-specific stratification (hospital × condition matrix)

**6 Conditions Analyzed**:
1. Heart Failure (HF)
2. COPD
3. Pneumonia (PN)
4. Acute Myocardial Infarction (AMI)
5. Coronary Artery Bypass Graft (CABG)
6. Hip/Knee Replacement

**Outputs**: Feature CSV files in `data_features/`

```bash
python agents/analyze.py
```

### Agent 4: Narrative (`agents/narrate.py`)

**Purpose**: Generate plain-English insights for analysts

**Insights**:
- Q4 CRISIS hospitals (high priority intervention targets)
- Q2 Quality problem hospitals
- Q3 Cost problem hospitals
- Hospitals in crisis for multiple conditions
- Condition-specific drivers
- Actionable recommendations

**Outputs**: `INSIGHTS.md` report

```bash
python agents/narrate.py
```

### Agent 5: Dashboard (`dashboard/app.py`)

**Purpose**: Interactive visualization and exploration

**Features**:
- **State Filter**: Dropdown to filter by individual state or view all states
- **Quadrant Analysis**: Scatter plot with state-specific median lines
- **Condition Stratification**: Condition-specific performance analysis
- **Hospital Analysis**: Spending distributions with state/national percentiles
- **Data Export**: Download hospital lists by quadrant

**Views**:
1. **Quadrant Analysis** - Hospital performance matrix (spending vs readmissions)
2. **Condition Stratification** - Condition-specific quadrant analysis
3. **Hospital Analysis** - Individual hospital metrics and percentiles
4. **Condition Analysis** - Aggregate condition statistics
5. **Data Explorer** - Raw data browsing and export

```bash
streamlit run dashboard/app.py
```

## Key Features

### State-Specific Stratification
- Each hospital classified based on **its own state's median**
- Accounts for cost of living differences across states
- Example: CA hospitals compared to CA median, NY to NY median
- National medians shown for cross-state comparison

### Multi-State Coverage
- 11 states: CA (277), FL (169), NY (131), MA (55), WA (46), OR (32), CT (27), ME (15), NH (13), RI (10), VT (6)
- Total: 781 acute care hospitals (filtered from 1,168 total)
- Excludes: Psychiatric, Critical Access, VA, DoD, Children's, Rural Emergency hospitals

### Quadrant-Based Prioritization
- **Q4 CRISIS** (186 hospitals): High spending AND high readmissions - immediate attention needed
- **Q2 Quality Problem** (183 hospitals): Clinical interventions may improve outcomes
- **Q3 Cost Problem** (192 hospitals): Efficiency improvements may reduce costs
- **Q1 Efficient** (169 hospitals): Benchmark hospitals for best practices

### Condition-Specific Analysis
- 4,596 hospital-condition pairs analyzed
- Identifies hospitals in crisis for multiple conditions
- Shows which conditions drive most Q4 crisis hospitals

## Dashboard Color Coding

- 🟢 **Q1 (Green)**: Efficient hospitals
- 🟠 **Q2 (Orange)**: Quality problem hospitals
- 🔵 **Q3 (Blue)**: Cost problem hospitals
- 🔴 **Q4 (Red)**: CRISIS hospitals - **PRIORITY TARGETS!**

## Data Quality & Logging

All agents log their operations to the `logs/` directory with timestamps:
- Data source URLs and download dates
- Row counts at each processing stage
- State-by-state breakdowns
- Missing value handling
- Hospital exclusions (with counts by type)
- State-specific threshold calculations

Review logs to understand:
- Which hospitals were filtered and why
- Data quality issues
- Processing decisions
- State-specific median calculations

## Design Principles

✅ **Analyst Trust**: All insights are traceable to source data
✅ **No Speculation**: Only report what data directly supports
✅ **State-Specific Fairness**: Hospitals compared to their state peers
✅ **Explicit Handling**: Missing data is logged, never silently dropped
✅ **Reproducibility**: Another analyst can run the entire pipeline
✅ **Clarity**: Prefer readability over complexity

## Troubleshooting

### No data in dashboard
- Ensure you've run all agents in order (ingest → harmonize → analyze)
- Check `logs/` directory for error messages
- Verify `data_features/` contains stratification CSV files

### CMS API errors during ingestion
- CMS APIs may have rate limits or maintenance windows
- Check your internet connection
- Review logs to see which specific dataset failed
- You can re-run individual agents

### Stratification files missing
- Ensure analyze.py completed successfully
- Check for `hospital_stratification.csv` and `hospital_condition_stratification.csv` in `data_features/`
- Review analytics logs for errors during stratification

### State filter not working
- Verify state column exists in all clean CSV files
- Check harmonization logs to ensure state extraction succeeded
- Ensure data_clean/ contains files with state information

## Future Extensions (Not Yet Implemented)

- Expand to all 50 US states
- Risk adjustment for patient complexity
- Social vulnerability index integration
- Automated refresh scheduling
- Predictive modeling for readmission risk
- Year-over-year trend analysis
- Hospital system/network mapping (requires additional data sources beyond CMS)

## Data Sources & Attribution

All data is sourced from CMS (Centers for Medicare & Medicaid Services) public datasets:
- https://data.cms.gov/provider-data/
- No authentication required
- Data is updated periodically by CMS
- **Readmissions**: 2020 data (pre-COVID)
- **Payments**: 2023 data

## Requirements

- Python 3.8+
- Internet connection (for data ingestion)
- ~150MB disk space for multi-state data storage

## License

This is an analytics tool for public healthcare data. Check CMS data usage terms for data redistribution policies.

## Support

For issues or questions:
1. Check the `logs/` directory for detailed error messages
2. Review the `CLAUDE.md` file for project specifications
3. Verify all dependencies are installed correctly
4. Ensure all agents ran successfully in order

---

**Built with**: Python, Pandas, Streamlit, Plotly
**Data Source**: CMS Public Datasets
**Geography**: 11 US States (CA, WA, OR, NY, MA, CT, RI, NH, VT, ME, FL)
**Key Innovation**: State-Specific Stratification
**Updated**: 2026
"# healthcare_analytics" 
