"""
Dashboard Application - NY Hospital Readmissions & Spend Analytics

Interactive Streamlit dashboard for exploring NY hospital network performance.

Features:
- Spend vs Readmission scatter plots
- Network-level analysis
- Condition-specific breakdowns
- Hospital drilldowns
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

# Add parent directory to path for imports
parent_dir = Path(__file__).parent.parent
sys.path.append(str(parent_dir))

# Configuration
st.set_page_config(
    page_title="NY Hospital Analytics",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Paths
FEATURES_DIR = parent_dir / "data_features"
CLEAN_DIR = parent_dir / "data_clean"


@st.cache_data
def load_data():
    """
    Load all metrics data with caching

    Returns:
        Dictionary of DataFrames
    """
    data = {}

    # Load hospital metrics
    hospital_file = FEATURES_DIR / "hospital_metrics.csv"
    if hospital_file.exists():
        data['hospitals'] = pd.read_csv(hospital_file)
    else:
        data['hospitals'] = pd.DataFrame()

    # Load condition metrics
    condition_file = FEATURES_DIR / "condition_metrics.csv"
    if condition_file.exists():
        data['conditions'] = pd.read_csv(condition_file)
    else:
        data['conditions'] = pd.DataFrame()

    # Load hospital stratification (aggregate)
    strat_file = FEATURES_DIR / "hospital_stratification.csv"
    if strat_file.exists():
        data['hospital_stratification'] = pd.read_csv(strat_file)
    else:
        data['hospital_stratification'] = pd.DataFrame()

    # Load hospital-condition stratification
    cond_strat_file = FEATURES_DIR / "hospital_condition_stratification.csv"
    if cond_strat_file.exists():
        data['hospital_condition_stratification'] = pd.read_csv(cond_strat_file)
    else:
        data['hospital_condition_stratification'] = pd.DataFrame()

    return data


def main():
    """Main dashboard application"""

    # Title
    st.title("🏥 US Hospital Readmissions & Spend Analytics")
    st.caption("Multi-State Analysis: CA, WA, OR, NY, MA, CT, RI, NH, VT, ME, FL")
    st.markdown("---")

    # Load data
    try:
        data = load_data()
    except Exception as e:
        st.error(f"Error loading data: {e}")
        st.info("Please run the analytics pipeline first:\n\n"
                "```bash\npython agents/ingest.py\n"
                "python agents/harmonize.py\n"
                "python agents/analyze.py\n```")
        return

    hospitals = data['hospitals']
    conditions = data['conditions']

    # Check if data exists
    if hospitals.empty:
        st.warning("No hospital data available. Please run the analytics pipeline first.")
        st.info("Run these commands:\n\n"
                "```bash\npython agents/ingest.py\n"
                "python agents/harmonize.py\n"
                "python agents/analyze.py\n```")
        return

    # Sidebar filters
    st.sidebar.header("Filters")

    # State filter (applies to all views)
    state_filter = None
    if 'state' in hospitals.columns:
        available_states = sorted(hospitals['state'].dropna().unique())
        if len(available_states) > 0:
            state_options = ["All States"] + available_states
            state_filter = st.sidebar.selectbox("Filter by State", state_options)
            if state_filter == "All States":
                state_filter = None

    # View selection
    view_option = st.sidebar.radio(
        "Select View",
        ["Quadrant Analysis", "Condition Stratification", "Hospital Analysis", "Condition Analysis", "Data Explorer"]
    )

    # Get stratification data
    hospital_strat = data.get('hospital_stratification', pd.DataFrame())
    condition_strat = data.get('hospital_condition_stratification', pd.DataFrame())

    # Apply state filter to all datasets
    if state_filter and 'state' in hospitals.columns:
        hospitals = hospitals[hospitals['state'] == state_filter]
        if not hospital_strat.empty and 'state' in hospital_strat.columns:
            hospital_strat = hospital_strat[hospital_strat['state'] == state_filter]
        if not condition_strat.empty and 'state' in condition_strat.columns:
            condition_strat = condition_strat[condition_strat['state'] == state_filter]

    # Main content based on view selection
    if view_option == "Quadrant Analysis":
        show_quadrant_analysis(hospital_strat, state_filter)

    elif view_option == "Condition Stratification":
        show_condition_stratification(condition_strat, state_filter)

    elif view_option == "Hospital Analysis":
        show_hospital_analysis(hospitals, state_filter)

    elif view_option == "Condition Analysis":
        show_condition_analysis(conditions)

    elif view_option == "Data Explorer":
        show_data_explorer(hospitals, conditions, state_filter)


def show_quadrant_analysis(hospital_strat, state_filter=None):
    """
    Display quadrant-based stratification analysis

    Args:
        hospital_strat: Hospital stratification DataFrame (aggregate)
        state_filter: Optional state filter
    """
    st.header("Quadrant Analysis: Hospital Spending vs Readmissions")

    if state_filter:
        st.markdown(f"**State: {state_filter}** - Hospitals classified by **state-specific median** spending and readmission rates")
        st.caption("Classification uses state-specific medians to account for cost of living differences")
    else:
        st.markdown("**All States** - Hospitals classified by **state-specific median** spending and readmission rates")
        st.caption("Each hospital is classified based on its own state's median, not national median")

    if hospital_strat.empty:
        st.warning("No stratification data available. Please run the analytics pipeline first.")
        return

    # Filter out insufficient data
    plot_data = hospital_strat[hospital_strat['quadrant_code'].notna()].copy()

    if plot_data.empty:
        st.warning("No classified hospitals available")
        return

    # Key metrics
    col1, col2, col3, col4 = st.columns(4)

    q_counts = plot_data['quadrant_code'].value_counts()

    with col1:
        q1_count = q_counts.get('Q1', 0)
        st.metric("Q1: Efficient", f"{q1_count} hospitals", help="Low Spend, Low Readmission")

    with col2:
        q2_count = q_counts.get('Q2', 0)
        st.metric("Q2: Quality Problem", f"{q2_count} hospitals", help="Low Spend, High Readmission")

    with col3:
        q3_count = q_counts.get('Q3', 0)
        st.metric("Q3: Cost Problem", f"{q3_count} hospitals", help="High Spend, Low Readmission")

    with col4:
        q4_count = q_counts.get('Q4', 0)
        st.metric("Q4: CRISIS", f"{q4_count} hospitals", help="High Spend, High Readmission - PRIORITY TARGETS!")

    st.markdown("---")

    # Scatter plot with quadrants
    st.subheader("Hospital Performance Matrix")

    # Show state-specific vs national median comparison
    if state_filter and 'state_spending_median' in plot_data.columns:
        st.info(f"**{state_filter} State Median**: Spending = ${plot_data['state_spending_median'].iloc[0]:,.0f}, ERR = {plot_data['state_err_median'].iloc[0]:.3f} | "
                f"**National Median**: Spending = ${plot_data['national_spending_median'].iloc[0]:,.0f}, ERR = {plot_data['national_err_median'].iloc[0]:.3f}")

    # Calculate medians for drawing lines (national if viewing all states)
    spending_median = plot_data['total_spending_per_episode'].median()
    err_median = plot_data['avg_err_score'].median()

    # Create scatter plot
    fig = px.scatter(
        plot_data,
        x='total_spending_per_episode',
        y='avg_err_score',
        color='quadrant_code',
        hover_name='hospital_name',
        hover_data={
            'total_spending_per_episode': ':$,.2f',
            'avg_err_score': ':.3f',
            'city': True,
            'state': True,
            'condition_count': True,
            'quadrant_code': False
        },
        color_discrete_map={
            'Q1': 'green',
            'Q2': 'orange',
            'Q3': 'blue',
            'Q4': 'red'
        },
        labels={
            'total_spending_per_episode': 'Total Spending per Episode ($)',
            'avg_err_score': 'Average Excess Readmission Ratio',
            'quadrant_code': 'Quadrant',
            'condition_count': '# Conditions',
            'state': 'State'
        },
        title="Spending vs Readmissions by Hospital"
    )

    # Add median lines
    fig.add_hline(y=err_median, line_dash="dash", line_color="gray",
                  annotation_text=f"Median ERR: {err_median:.3f}",
                  annotation_position="right")

    fig.add_vline(x=spending_median, line_dash="dash", line_color="gray",
                  annotation_text=f"Median Spending: ${spending_median:,.0f}",
                  annotation_position="top")

    fig.update_layout(height=600)
    st.plotly_chart(fig, use_container_width=True)

    if state_filter:
        st.caption(f"💡 **Interpretation**: Hospitals classified based on {state_filter} state-specific median. Q4 (red) hospitals require priority attention!")
    else:
        st.caption("💡 **Interpretation**: Each hospital classified based on its own state's median. Q4 (red) hospitals have high spending AND readmissions relative to their state!")

    st.markdown("---")

    # Priority hospitals by quadrant
    st.subheader("Priority Hospital Lists")

    tab1, tab2, tab3 = st.tabs(["Q4: CRISIS (High/High)", "Q2: Quality Problem (Low/High)", "Q3: Cost Problem (High/Low)"])

    with tab1:
        q4_hospitals = plot_data[plot_data['quadrant_code'] == 'Q4'].sort_values(
            'total_spending_per_episode', ascending=False
        )

        if not q4_hospitals.empty:
            st.markdown(f"**{len(q4_hospitals)} hospitals** with high spending AND high readmissions")

            cols_to_display = ['hospital_name', 'city', 'state', 'total_spending_per_episode',
                              'avg_err_score', 'condition_count']
            available_cols = [c for c in cols_to_display if c in q4_hospitals.columns]
            display_df = q4_hospitals[available_cols].copy()

            col_names = ['Hospital', 'City', 'State', 'Spending/Episode ($)', 'Avg ERR', '# Conditions']
            display_df.columns = col_names[:len(available_cols)]

            st.dataframe(display_df, hide_index=True, height=400)

            st.download_button(
                "Download Q4 Hospitals (CSV)",
                q4_hospitals.to_csv(index=False),
                "q4_crisis_hospitals.csv",
                "text/csv"
            )
        else:
            st.info("No Q4 hospitals")

    with tab2:
        q2_hospitals = plot_data[plot_data['quadrant_code'] == 'Q2'].sort_values(
            'avg_err_score', ascending=False
        )

        if not q2_hospitals.empty:
            st.markdown(f"**{len(q2_hospitals)} hospitals** with low spending but high readmissions (quality issue)")

            cols_to_display = ['hospital_name', 'city', 'state', 'total_spending_per_episode',
                              'avg_err_score', 'condition_count']
            available_cols = [c for c in cols_to_display if c in q2_hospitals.columns]
            display_df = q2_hospitals[available_cols].copy()

            col_names = ['Hospital', 'City', 'State', 'Spending/Episode ($)', 'Avg ERR', '# Conditions']
            display_df.columns = col_names[:len(available_cols)]

            st.dataframe(display_df, hide_index=True, height=400)

            st.download_button(
                "Download Q2 Hospitals (CSV)",
                q2_hospitals.to_csv(index=False),
                "q2_quality_problem_hospitals.csv",
                "text/csv"
            )
        else:
            st.info("No Q2 hospitals")

    with tab3:
        q3_hospitals = plot_data[plot_data['quadrant_code'] == 'Q3'].sort_values(
            'total_spending_per_episode', ascending=False
        )

        if not q3_hospitals.empty:
            st.markdown(f"**{len(q3_hospitals)} hospitals** with high spending but low readmissions (cost issue)")

            cols_to_display = ['hospital_name', 'city', 'state', 'total_spending_per_episode',
                              'avg_err_score', 'condition_count']
            available_cols = [c for c in cols_to_display if c in q3_hospitals.columns]
            display_df = q3_hospitals[available_cols].copy()

            col_names = ['Hospital', 'City', 'State', 'Spending/Episode ($)', 'Avg ERR', '# Conditions']
            display_df.columns = col_names[:len(available_cols)]

            st.dataframe(display_df, hide_index=True, height=400)

            st.download_button(
                "Download Q3 Hospitals (CSV)",
                q3_hospitals.to_csv(index=False),
                "q3_cost_problem_hospitals.csv",
                "text/csv"
            )
        else:
            st.info("No Q3 hospitals")


def show_condition_stratification(condition_strat, state_filter=None):
    """
    Display condition-specific stratification analysis

    Args:
        condition_strat: Hospital-condition stratification DataFrame
        state_filter: Optional state filter
    """
    st.header("Condition-Specific Stratification")
    if state_filter:
        st.markdown(f"**State: {state_filter}** - Hospital performance on individual conditions (state-specific thresholds)")
    else:
        st.markdown("Hospital performance on **individual conditions** (state-specific thresholds)")

    if condition_strat.empty:
        st.warning("No condition stratification data available. Please run the analytics pipeline first.")
        return

    # Filter out insufficient data
    plot_data = condition_strat[condition_strat['quadrant_code'].notna()].copy()

    if plot_data.empty:
        st.warning("No classified hospital-condition pairs available")
        return

    # Condition filter
    available_conditions = sorted(plot_data['condition'].unique())
    selected_condition = st.selectbox("Select Condition", ["All Conditions"] + available_conditions)

    # Quadrant filter
    st.sidebar.subheader("Filter by Quadrant")
    quadrant_options = ['Q1', 'Q2', 'Q3', 'Q4']
    selected_quadrants = st.sidebar.multiselect(
        "Show Quadrants",
        quadrant_options,
        default=quadrant_options
    )

    # Apply filters
    filtered_data = plot_data.copy()

    if selected_condition != "All Conditions":
        filtered_data = filtered_data[filtered_data['condition'] == selected_condition]

    if selected_quadrants:
        filtered_data = filtered_data[filtered_data['quadrant_code'].isin(selected_quadrants)]

    if filtered_data.empty:
        st.warning("No data matches the selected filters")
        return

    # Summary metrics
    st.subheader("Summary")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Hospital-Condition Pairs", len(filtered_data))

    with col2:
        st.metric("Unique Hospitals", filtered_data['ccn'].nunique())

    with col3:
        if selected_condition != "All Conditions":
            st.metric("Condition", selected_condition.replace('READM-30-', '').replace('-HRRP', ''))
        else:
            st.metric("Conditions", filtered_data['condition'].nunique())

    st.markdown("---")

    # Quadrant distribution
    if selected_condition == "All Conditions":
        st.subheader("Quadrant Distribution by Condition")

        # Create stacked bar chart
        quad_by_cond = filtered_data.groupby(['condition', 'quadrant_code']).size().reset_index(name='count')

        fig = px.bar(
            quad_by_cond,
            x='condition',
            y='count',
            color='quadrant_code',
            color_discrete_map={
                'Q1': 'green',
                'Q2': 'orange',
                'Q3': 'blue',
                'Q4': 'red'
            },
            labels={
                'condition': 'Condition',
                'count': 'Number of Hospitals',
                'quadrant_code': 'Quadrant'
            },
            title="Hospitals by Quadrant for Each Condition"
        )

        fig.update_layout(height=500, xaxis_tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")

    # Scatter plot (condition-specific)
    if selected_condition != "All Conditions":
        st.subheader(f"Hospital Performance: {selected_condition}")

        # Calculate condition-specific medians
        spending_median = filtered_data['total_spending_per_episode'].median()
        err_median = filtered_data['err_score'].median()

        fig = px.scatter(
            filtered_data,
            x='total_spending_per_episode',
            y='err_score',
            color='quadrant_code',
            hover_name='hospital_name',
            hover_data={
                'total_spending_per_episode': ':$,.2f',
                'err_score': ':.3f',
                'city': True,
                'quadrant_code': False
            },
            color_discrete_map={
                'Q1': 'green',
                'Q2': 'orange',
                'Q3': 'blue',
                'Q4': 'red'
            },
            labels={
                'total_spending_per_episode': 'Total Spending per Episode ($)',
                'err_score': 'Excess Readmission Ratio',
                'quadrant_code': 'Quadrant'
            },
            title=f"Spending vs {selected_condition} Readmissions"
        )

        # Add median lines
        fig.add_hline(y=err_median, line_dash="dash", line_color="gray",
                      annotation_text=f"Median ERR: {err_median:.3f}",
                      annotation_position="right")

        fig.add_vline(x=spending_median, line_dash="dash", line_color="gray",
                      annotation_text=f"Median Spending: ${spending_median:,.0f}",
                      annotation_position="top")

        fig.update_layout(height=600)
        st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")

    # Hospital-condition details table
    st.subheader("Hospital-Condition Details")

    cols_to_display = ['hospital_name', 'city', 'state', 'condition', 'total_spending_per_episode',
                      'err_score', 'quadrant_code', 'is_priority']
    available_cols = [c for c in cols_to_display if c in filtered_data.columns]
    display_df = filtered_data[available_cols].copy()

    col_map = {
        'hospital_name': 'Hospital',
        'city': 'City',
        'state': 'State',
        'condition': 'Condition',
        'total_spending_per_episode': 'Spending/Episode ($)',
        'err_score': 'ERR Score',
        'quadrant_code': 'Quadrant',
        'is_priority': 'Priority'
    }
    display_df = display_df.rename(columns={k: v for k, v in col_map.items() if k in available_cols})

    # Sort by priority, then quadrant
    display_df = display_df.sort_values(['Priority', 'Quadrant'], ascending=[False, True])

    st.dataframe(display_df, hide_index=True, height=400)

    st.download_button(
        "Download Filtered Data (CSV)",
        filtered_data.to_csv(index=False),
        "condition_stratification_filtered.csv",
        "text/csv"
    )


def show_hospital_analysis(hospitals, state_filter=None):
    """
    Display hospital-level analysis

    Args:
        hospitals: Hospital metrics DataFrame
        network_filter: Selected network name or None
    """
    st.header("Hospital-Level Analysis")

    if hospitals.empty:
        st.warning("No hospital data available")
        return

    # Key metrics
    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Total Hospitals", len(hospitals))

    with col2:
        if 'state' in hospitals.columns:
            states_count = hospitals['state'].nunique()
            st.metric("States", states_count if not state_filter else state_filter)

    with col3:
        if 'total_spending_per_episode' in hospitals.columns:
            avg_spending = hospitals['total_spending_per_episode'].mean()
            st.metric("Avg Spending/Episode", f"${avg_spending:,.0f}")

    st.markdown("---")

    # Scatter plot - check for either old or new column names
    spend_col = 'total_spending_per_episode' if 'total_spending_per_episode' in hospitals.columns else 'spend_per_discharge'

    if spend_col in hospitals.columns:
        st.subheader("Hospital Performance: Spending Analysis")

        # Show spending distribution
        plot_data = hospitals.dropna(subset=[spend_col])

        if not plot_data.empty:
            # Determine which percentile column to use
            pct_col = None
            pct_label = None
            if 'spend_percentile_state' in plot_data.columns:
                pct_col = 'spend_percentile_state'
                pct_label = 'State Percentile'
            elif 'spend_percentile_national' in plot_data.columns:
                pct_col = 'spend_percentile_national'
                pct_label = 'National Percentile'

            fig = px.scatter(
                plot_data,
                x=spend_col,
                y=pct_col if pct_col else None,
                hover_name='hospital_name',
                hover_data={
                    spend_col: ':$,.2f',
                    pct_col: ':.1f' if pct_col else None,
                    'state': True,
                    'city': True,
                    'payment_year': True
                },
                color=pct_col if pct_col else None,
                color_continuous_scale='RdYlGn_r',
                labels={
                    spend_col: 'Total Spending per Episode ($)' if spend_col == 'total_spending_per_episode' else 'Spend per Discharge ($)',
                    pct_col: pct_label if pct_label else 'Percentile',
                    'state': 'State'
                },
                title="Hospital Spending Analysis"
            )

            fig.update_layout(height=600)
            st.plotly_chart(fig, use_container_width=True)

            if state_filter:
                st.caption(f"💡 **Note**: State percentile shows ranking within {state_filter} hospitals. Higher percentiles = higher spending.")
            else:
                st.caption("💡 **Note**: State percentile shows ranking within each hospital's state. Higher percentiles = higher spending.")

    st.markdown("---")

    # Hospital data table
    st.subheader("Hospital Details")

    # Select columns to display
    display_cols = ['hospital_name', 'city', 'state']

    # Add spending column (old or new format)
    if 'total_spending_per_episode' in hospitals.columns:
        display_cols.append('total_spending_per_episode')
    elif 'spend_per_discharge' in hospitals.columns:
        display_cols.append('spend_per_discharge')

    if 'spend_percentile_state' in hospitals.columns:
        display_cols.append('spend_percentile_state')
    if 'spend_percentile_national' in hospitals.columns:
        display_cols.append('spend_percentile_national')
    if 'payment_year' in hospitals.columns:
        display_cols.append('payment_year')
    if 'excess_readmission_ratio' in hospitals.columns:
        display_cols.append('excess_readmission_ratio')

    available_cols = [col for col in display_cols if col in hospitals.columns]
    display_df = hospitals[available_cols].copy()

    # Rename for display
    rename_map = {
        'hospital_name': 'Hospital Name',
        'city': 'City',
        'state': 'State',
        'total_spending_per_episode': 'Total Spending per Episode ($)',
        'spend_per_discharge': 'Spend per Discharge ($)',
        'spend_percentile_state': 'State Percentile',
        'spend_percentile_national': 'National Percentile',
        'payment_year': 'Year',
        'excess_readmission_ratio': 'Excess Readmission Ratio'
    }
    display_df = display_df.rename(columns=rename_map)

    st.dataframe(display_df, hide_index=True, height=400)


def show_condition_analysis(conditions):
    """
    Display condition-level analysis

    Args:
        conditions: Condition metrics DataFrame
    """
    st.header("Condition-Level Analysis")

    if conditions.empty:
        st.warning("No condition data available")
        return

    # Key metrics
    col1, col2 = st.columns(2)

    with col1:
        st.metric("Total Conditions", len(conditions))

    with col2:
        if 'hospital_count' in conditions.columns:
            avg_hospitals = conditions['hospital_count'].mean()
            st.metric("Avg Hospitals per Condition", f"{avg_hospitals:.0f}")

    st.markdown("---")

    # Top conditions by mean score
    st.subheader("Conditions by Mean Readmission Score")

    if 'mean_score' in conditions.columns:
        # Bar chart
        top_conditions = conditions.nlargest(15, 'mean_score')

        fig = px.bar(
            top_conditions,
            y='condition_measure',
            x='mean_score',
            orientation='h',
            hover_data={
                'mean_score': ':.3f',
                'hospital_count': True,
                'median_score': ':.3f'
            },
            labels={
                'condition_measure': 'Condition/Measure',
                'mean_score': 'Mean Score',
                'hospital_count': 'Hospital Count'
            },
            title="Top 15 Conditions by Mean Score"
        )

        fig.update_layout(height=600, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("---")

    # Condition details table
    st.subheader("Condition Details")

    display_cols = ['condition_measure', 'hospital_count', 'mean_score', 'median_score', 'min_score', 'max_score']
    available_cols = [col for col in display_cols if col in conditions.columns]
    display_df = conditions[available_cols].copy()

    # Rename
    rename_map = {
        'condition_measure': 'Condition/Measure',
        'hospital_count': 'Hospital Count',
        'mean_score': 'Mean Score',
        'median_score': 'Median Score',
        'min_score': 'Min Score',
        'max_score': 'Max Score'
    }
    display_df = display_df.rename(columns=rename_map)

    st.dataframe(display_df, hide_index=True, height=400)


def show_data_explorer(hospitals, conditions, state_filter):
    """
    Display data explorer with raw data

    Args:
        hospitals: Hospital metrics DataFrame
        conditions: Condition metrics DataFrame
        state_filter: Selected state or None
    """
    st.header("Data Explorer")

    dataset_option = st.selectbox(
        "Select Dataset",
        ["Hospitals", "Conditions"]
    )

    if dataset_option == "Hospitals":
        st.subheader("Hospital Metrics")
        df = hospitals.copy()

        st.dataframe(df, height=600)
        st.download_button(
            "Download CSV",
            df.to_csv(index=False),
            "hospital_metrics.csv",
            "text/csv"
        )

    elif dataset_option == "Conditions":
        st.subheader("Condition Metrics")
        df = conditions.copy()

        st.dataframe(df, height=600)
        st.download_button(
            "Download CSV",
            df.to_csv(index=False),
            "condition_metrics.csv",
            "text/csv"
        )


if __name__ == "__main__":
    main()
