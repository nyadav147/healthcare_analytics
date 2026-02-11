# Project: US Hospital Readmissions & Spend Analytics

## Purpose

Build an end-to-end, automated analytics system that analyzes US hospitals across 11 East/West Coast states to identify high-spend vs low-spend facilities and their relationship to readmissions and quality outcomes.

The system must:
- Ingest public CMS datasets for multiple states
- Clean and harmonize hospital-level and state-level data
- Compute readmission, cost, and quality metrics with state-specific and national benchmarks
- Implement state-specific stratification to account for cost of living differences
- Generate analyst-ready insights
- Power an interactive dashboard with state filtering

**No protected health information (PHI) is used.**

---

## Primary User

Healthcare analyst evaluating hospitals to:
- Target high-cost / poor-outcome hospitals (Q4: Crisis quadrant)
- Identify efficient benchmark hospitals (Q1: Efficient quadrant)
- Understand condition-level drivers of readmissions across states
- Compare hospitals within their state (state-specific medians) and nationally

---

## Scope & Constraints

- **Geography**: 11 US states (East/West Coast): CA, WA, OR, NY, MA, CT, RI, NH, VT, ME, FL
- **Time horizon**: Latest available CMS data (Readmissions: 2020, Payments: 2023)
- **Unit of analysis**:
  - Hospital (primary)
  - State (for aggregation and stratification thresholds)
  - Condition (6 conditions: Heart Failure, COPD, Pneumonia, AMI, CABG, Hip/Knee)
- **Stratification approach**: State-specific medians for quadrant classification (accounts for cost of living)
- **Hospital filtering**: Acute care only (excludes psychiatric, critical access, VA, DoD, children's, rural emergency)
- **Output**: Interactive Streamlit dashboard with state filters
- **Refresh cadence**:
  - Manual for prototype
  - Automatable later

---

## Canonical Data Sources (Public)

Claude must fetch and work only with public datasets:

### 1. CMS Care Compare – Readmissions
- Excess Readmission Ratio (ERR)
- Condition-specific ERR (HF, COPD, Pneumonia, Hip/Knee)
- Hospital CCN

### 2. Medicare Provider Utilization & Payment – Inpatient
- Total discharges
- Average Medicare payment per discharge
- DRG-level utilization (if available)

### 3. Hospital General Information
- Hospital name
- State
- City
- Hospital type
- Ownership
- **Note**: Network/system affiliation is NOT available in CMS public data

### 4. HCAHPS
- Care transition score
- Discharge instructions
- Overall hospital rating

---

## Required Repository Structure

Claude must automatically create and populate the following structure:

```
ny_readmissions_analytics/
├── CLAUDE.md
├── README.md
├── data_raw/
│   ├── readmissions/
│   ├── payments/
│   ├── hospital_info/
│   └── hcahps/
├── data_clean/
├── data_features/
├── agents/
│   ├── ingest.py
│   ├── harmonize.py
│   ├── analyze.py
│   ├── narrate.py
│   └── __init__.py
├── dashboard/
│   └── app.py
└── logs/
```

---

## Agent-Based Workflow

**Claude must reason and act through explicit agents.**  
Each agent owns a single responsibility.

### Agent 1: Ingestion Agent (`agents/ingest.py`)

**Responsibilities:**
- Locate latest available CMS datasets
- Download raw files
- Filter to 11 target states (CA, WA, OR, NY, MA, CT, RI, NH, VT, ME, FL)
- Save data in `data_raw/`
- Log state breakdown and row counts

**Rules:**
- Do not clean or transform beyond basic state filtering
- Preserve original column names
- Log data source, year, and row counts per state

---

### Agent 2: Harmonization Agent (`agents/harmonize.py`)

**Responsibilities:**
- Normalize hospital identifiers (CCN)
- Extract and add state column to all datasets
- Filter out non-acute care hospitals (psychiatric, critical access, VA, DoD, children's, rural emergency)
- Align year formats
- Handle missing values explicitly
- Output clean, analysis-ready tables

**Outputs:**
- `data_clean/hospitals.csv` (with state column)
- `data_clean/readmissions.csv` (with state column)
- `data_clean/payments.csv` (with state column)
- `data_clean/hcahps.csv` (with state column)

**Rules:**
- Never silently drop rows
- Log all assumptions, mappings, and exclusions
- Filter to acute care hospitals only (logs all exclusions)

---

### Agent 3: Analytics Agent (`agents/analyze.py`)

**Responsibilities:**
- Compute metrics at hospital and state level
- Implement **state-specific stratification** (accounts for cost of living differences)
- Calculate:
  - Spending per episode
  - Excess readmission ratios
  - State-specific percentiles (within each state)
  - National percentiles (across all states)
  - State-specific median thresholds for quadrant classification
- Create condition-level summaries (6 conditions)
- Quadrant classification: Q1 (Efficient), Q2 (Quality Problem), Q3 (Cost Problem), Q4 (CRISIS)

**Outputs:**
- `data_features/hospital_metrics.csv` (with state-specific and national percentiles)
- `data_features/condition_metrics.csv`
- `data_features/hospital_stratification.csv` (aggregate stratification with state-specific thresholds)
- `data_features/hospital_condition_stratification.csv` (condition-specific stratification)

**Key Innovation:**
- Each hospital is classified based on ITS STATE's median, not national median
- National medians included as reference columns for comparison

---

### Agent 4: Narrative Agent (`agents/narrate.py`)

**Responsibilities:**
- Generate plain-English insights for analysts
- Describe:
  - Q4 CRISIS hospitals (high spending AND high readmissions relative to state)
  - Q2 Quality problem hospitals (clinical intervention needed)
  - Q3 Cost problem hospitals (efficiency improvements needed)
  - Key condition drivers
  - Hospitals in crisis for multiple conditions

**Example Output:**
> "186 hospitals are in Q4 CRISIS quadrant - both spending AND readmission rates exceed their state's median."

**Rules:**
- No speculation
- Insights must be directly traceable to metrics
- Emphasize state-specific classification

---

### Agent 5: Dashboard Agent (`dashboard/app.py`)

**Responsibilities:**
- Build interactive Streamlit dashboard
- Load data from `data_features/`
- Implement filters:
  - State (dropdown: All States or individual state)
  - Quadrant (Q1/Q2/Q3/Q4)
  - Condition (6 conditions)
- Render:
  - Quadrant Analysis view (scatter plot with median lines)
  - Condition Stratification view (condition-specific performance)
  - Hospital Analysis view (spending distributions)
  - Condition Analysis view (aggregate metrics)
  - Data Explorer (raw data download)

**Rules:**
- No hardcoded values
- Dashboard must run locally
- Show state-specific vs national median comparison
- Color-coded quadrants: Q1 (green), Q2 (orange), Q3 (blue), Q4 (red)

---

## Execution Order (Mandatory)

Claude must execute agents in this order:

1. `ingest.py`
2. `harmonize.py`
3. `analyze.py`
4. `narrate.py`
5. `dashboard/app.py`

**Each step must validate outputs before proceeding.**

---

## Design Principles Claude Must Follow

1. Prefer readability over cleverness
2. Log decisions and assumptions
3. Treat healthcare data as messy by default
4. Never hallucinate unavailable fields
5. Always validate joins and aggregations
6. Optimize for analyst trust

---

## Success Criteria

This project is successful when:

✅ An analyst can identify US hospitals that:
- Spend more than their state peers (Q3/Q4 quadrants)
- Have worse readmission outcomes than their state peers (Q2/Q4 quadrants)
- Are in Q4 CRISIS quadrant (both high spending AND high readmissions)

✅ State-specific stratification accounts for cost of living differences

✅ Drivers are visible at condition, hospital, and state level

✅ Insights are explainable and reproducible

✅ Dashboard supports real exploratory analysis with state filtering

✅ Hospitals can be compared within their state (state-specific median) and nationally

---

## Future Extensions (Do Not Implement Yet)

- Expand to all 50 US states
- Risk adjustment for patient complexity
- Social vulnerability integration
- Automated refresh scheduling
- Predictive modeling
- Hospital system/network mapping (requires additional data sources beyond CMS)

---

## Execution Instructions for Claude

1. **Create the project structure** first
2. **Execute agents sequentially** in the order specified
3. **Validate each agent's output** before proceeding to the next
4. **Log all decisions** in `CLAUDE.md`
5. **Document the process** in `README.md`
6. **Ensure reproducibility** - another analyst should be able to run this end-to-end

---

## Notes for Implementation

- All data sources are **public CMS datasets** - no authentication required
- Use **pandas** for data manipulation
- Use **Streamlit** for dashboard
- Use **logging** module for audit trail
- Filter to 11 target states (CA, WA, OR, NY, MA, CT, RI, NH, VT, ME, FL)
- Filter to acute care hospitals only (exclude non-acute facilities)
- Handle missing data explicitly - never silently drop
- State-specific stratification: Each hospital classified based on ITS STATE's median
- National medians included as reference for cross-state comparison

---

## Example Usage

```bash
# Step 1: Run ingestion
python agents/ingest.py

# Step 2: Harmonize data
python agents/harmonize.py

# Step 3: Compute analytics
python agents/analyze.py

# Step 4: Generate narratives
python agents/narrate.py

# Step 5: Launch dashboard
streamlit run dashboard/app.py
```

---

**End of Specification**
