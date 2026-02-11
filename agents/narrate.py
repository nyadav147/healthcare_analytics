"""
Narrative Agent - NY Hospital Readmissions & Spend Analytics

Responsibilities:
- Generate plain-English insights for analysts
- Describe high-cost / poor-outcome networks
- Identify key condition drivers
- Report year-over-year changes
- No speculation - insights must be directly traceable to metrics
"""

import os
import sys
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime

# Setup logging
log_dir = Path(__file__).parent.parent / "logs"
log_file = log_dir / f"narrate_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class NarrativeAgent:
    """Agent responsible for generating narrative insights"""

    def __init__(self, base_dir=None):
        """Initialize the narrative agent"""
        if base_dir is None:
            self.base_dir = Path(__file__).parent.parent
        else:
            self.base_dir = Path(base_dir)

        self.features_dir = self.base_dir / "data_features"
        self.insights_file = self.base_dir / "INSIGHTS.md"

        logger.info(f"Initialized NarrativeAgent")
        logger.info(f"Features directory: {self.features_dir}")

    def load_metrics(self):
        """
        Load computed metrics

        Returns:
            Dictionary of DataFrames
        """
        logger.info("Loading metrics")

        metrics = {}

        # Load hospital metrics
        hospital_file = self.features_dir / "hospital_metrics.csv"
        if hospital_file.exists():
            metrics['hospitals'] = pd.read_csv(hospital_file)
            logger.info(f"Loaded hospital metrics: {len(metrics['hospitals'])} rows")
        else:
            logger.warning(f"Hospital metrics not found: {hospital_file}")
            metrics['hospitals'] = pd.DataFrame()

        # Load network metrics
        network_file = self.features_dir / "network_metrics.csv"
        if network_file.exists():
            metrics['networks'] = pd.read_csv(network_file)
            logger.info(f"Loaded network metrics: {len(metrics['networks'])} rows")
        else:
            logger.warning(f"Network metrics not found: {network_file}")
            metrics['networks'] = pd.DataFrame()

        # Load condition metrics
        condition_file = self.features_dir / "condition_metrics.csv"
        if condition_file.exists():
            metrics['conditions'] = pd.read_csv(condition_file)
            logger.info(f"Loaded condition metrics: {len(metrics['conditions'])} rows")
        else:
            logger.warning(f"Condition metrics not found: {condition_file}")
            metrics['conditions'] = pd.DataFrame()

        # Load hospital stratification (aggregate)
        strat_file = self.features_dir / "hospital_stratification.csv"
        if strat_file.exists():
            metrics['hospital_stratification'] = pd.read_csv(strat_file)
            logger.info(f"Loaded hospital stratification: {len(metrics['hospital_stratification'])} rows")
        else:
            logger.warning(f"Hospital stratification not found: {strat_file}")
            metrics['hospital_stratification'] = pd.DataFrame()

        # Load hospital-condition stratification
        cond_strat_file = self.features_dir / "hospital_condition_stratification.csv"
        if cond_strat_file.exists():
            metrics['hospital_condition_stratification'] = pd.read_csv(cond_strat_file)
            logger.info(f"Loaded hospital-condition stratification: {len(metrics['hospital_condition_stratification'])} rows")
        else:
            logger.warning(f"Hospital-condition stratification not found: {cond_strat_file}")
            metrics['hospital_condition_stratification'] = pd.DataFrame()

        return metrics

    def generate_executive_summary(self, metrics):
        """
        Generate executive summary

        Args:
            metrics: Dictionary of metric DataFrames

        Returns:
            String with summary text
        """
        logger.info("Generating executive summary")

        summary = []
        summary.append("# Executive Summary\n")
        summary.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        summary.append("---\n")

        hospitals = metrics.get('hospitals', pd.DataFrame())
        networks = metrics.get('networks', pd.DataFrame())

        if not hospitals.empty:
            summary.append(f"## Dataset Overview\n")
            summary.append(f"- **Total NY Hospitals Analyzed**: {len(hospitals)}\n")

            if 'network_name' in hospitals.columns:
                hospitals_with_network = hospitals['network_name'].notna().sum()
                summary.append(f"- **Hospitals with Network Affiliation**: {hospitals_with_network}\n")

            if not networks.empty:
                summary.append(f"- **Total Hospital Networks/Systems**: {len(networks)}\n")

            summary.append("\n")

        return "".join(summary)

    def identify_high_cost_poor_outcome_networks(self, networks):
        """
        Identify networks with high spending and poor readmission outcomes

        Args:
            networks: Network metrics DataFrame

        Returns:
            String with narrative insights
        """
        logger.info("Identifying high-cost, poor-outcome networks")

        insights = []
        insights.append("## High-Cost / Poor-Outcome Networks\n")

        if networks.empty:
            insights.append("*No network data available for analysis.*\n\n")
            return "".join(insights)

        required_cols = ['weighted_avg_spend_per_discharge', 'weighted_avg_excess_readmission_ratio']
        if not all(col in networks.columns for col in required_cols):
            insights.append("*Insufficient data to analyze network performance.*\n\n")
            return "".join(insights)

        # Filter networks with both spend and readmission data
        complete_networks = networks.dropna(subset=required_cols).copy()

        if complete_networks.empty:
            insights.append("*No networks with complete spend and readmission data.*\n\n")
            return "".join(insights)

        # Define high-cost and poor-outcome thresholds (top quartile)
        spend_q75 = complete_networks['weighted_avg_spend_per_discharge'].quantile(0.75)
        err_q75 = complete_networks['weighted_avg_excess_readmission_ratio'].quantile(0.75)

        # Identify problematic networks
        high_cost_poor_outcome = complete_networks[
            (complete_networks['weighted_avg_spend_per_discharge'] >= spend_q75) &
            (complete_networks['weighted_avg_excess_readmission_ratio'] >= err_q75)
        ].copy()

        if not high_cost_poor_outcome.empty:
            insights.append("### Networks in Top Quartile for BOTH Spending and Readmissions\n")
            insights.append("*These networks are priority targets for intervention:*\n\n")

            for idx, row in high_cost_poor_outcome.iterrows():
                insights.append(f"**{row['network_name']}**\n")
                insights.append(f"  - Weighted Avg Spend per Discharge: ${row['weighted_avg_spend_per_discharge']:,.2f} "
                              f"(NY Percentile: {row.get('spend_percentile_ny', 0):.0f})\n")
                insights.append(f"  - Weighted Avg Excess Readmission Ratio: {row['weighted_avg_excess_readmission_ratio']:.3f} "
                              f"(NY Percentile: {row.get('readmission_percentile_ny', 0):.0f})\n")
                insights.append(f"  - Hospitals in Network: {row.get('hospital_count', 'N/A')}\n")
                insights.append(f"  - Total Discharges: {row.get('total_discharges', 0):,.0f}\n\n")
        else:
            insights.append("*No networks simultaneously in top quartile for both spending and readmissions.*\n\n")

        # Also identify high-spending networks regardless of readmissions
        insights.append("### Highest-Spending Networks in NY\n")

        top_5_spending = complete_networks.nlargest(5, 'weighted_avg_spend_per_discharge')

        for idx, row in top_5_spending.iterrows():
            insights.append(f"**{idx + 1}. {row['network_name']}**\n")
            insights.append(f"  - Weighted Avg Spend: ${row['weighted_avg_spend_per_discharge']:,.2f}\n")
            insights.append(f"  - Excess Readmission Ratio: {row['weighted_avg_excess_readmission_ratio']:.3f}\n")
            insights.append(f"  - NY Spend Percentile: {row.get('spend_percentile_ny', 0):.0f}\n\n")

        return "".join(insights)

    def identify_efficient_benchmark_networks(self, networks):
        """
        Identify efficient networks (low spend, good outcomes)

        Args:
            networks: Network metrics DataFrame

        Returns:
            String with narrative insights
        """
        logger.info("Identifying efficient benchmark networks")

        insights = []
        insights.append("## Efficient Benchmark Networks\n")

        if networks.empty:
            insights.append("*No network data available for analysis.*\n\n")
            return "".join(insights)

        required_cols = ['weighted_avg_spend_per_discharge', 'weighted_avg_excess_readmission_ratio']
        if not all(col in networks.columns for col in required_cols):
            insights.append("*Insufficient data to identify benchmarks.*\n\n")
            return "".join(insights)

        complete_networks = networks.dropna(subset=required_cols).copy()

        if complete_networks.empty:
            insights.append("*No networks with complete data.*\n\n")
            return "".join(insights)

        # Define efficient thresholds (bottom quartile for both)
        spend_q25 = complete_networks['weighted_avg_spend_per_discharge'].quantile(0.25)
        err_q25 = complete_networks['weighted_avg_excess_readmission_ratio'].quantile(0.25)

        # Identify efficient networks
        efficient = complete_networks[
            (complete_networks['weighted_avg_spend_per_discharge'] <= spend_q25) &
            (complete_networks['weighted_avg_excess_readmission_ratio'] <= err_q25)
        ].copy()

        if not efficient.empty:
            insights.append("### Networks in Bottom Quartile for BOTH Spending and Readmissions\n")
            insights.append("*These networks represent best practices:*\n\n")

            for idx, row in efficient.iterrows():
                insights.append(f"**{row['network_name']}**\n")
                insights.append(f"  - Weighted Avg Spend per Discharge: ${row['weighted_avg_spend_per_discharge']:,.2f} "
                              f"(NY Percentile: {row.get('spend_percentile_ny', 0):.0f})\n")
                insights.append(f"  - Weighted Avg Excess Readmission Ratio: {row['weighted_avg_excess_readmission_ratio']:.3f} "
                              f"(NY Percentile: {row.get('readmission_percentile_ny', 0):.0f})\n")
                insights.append(f"  - Hospitals in Network: {row.get('hospital_count', 'N/A')}\n\n")
        else:
            insights.append("*No networks simultaneously in bottom quartile for both metrics.*\n\n")

        return "".join(insights)

    def analyze_condition_drivers(self, conditions):
        """
        Analyze condition-level drivers of readmissions

        Args:
            conditions: Condition metrics DataFrame

        Returns:
            String with narrative insights
        """
        logger.info("Analyzing condition-level drivers")

        insights = []
        insights.append("## Condition-Level Analysis\n")

        if conditions.empty:
            insights.append("*No condition-level data available.*\n\n")
            return "".join(insights)

        insights.append("### Top Conditions by Readmission Score\n")
        insights.append("*Conditions with highest mean readmission rates/scores in NY:*\n\n")

        top_conditions = conditions.nlargest(10, 'mean_score')

        for idx, row in top_conditions.iterrows():
            insights.append(f"**{row['condition_measure']}**\n")
            insights.append(f"  - Mean Score: {row['mean_score']:.3f}\n")
            insights.append(f"  - Median Score: {row['median_score']:.3f}\n")
            insights.append(f"  - Hospitals Reporting: {row['hospital_count']}\n")
            insights.append(f"  - Range: {row['min_score']:.3f} - {row['max_score']:.3f}\n\n")

        return "".join(insights)

    def generate_stratification_insights(self, metrics):
        """
        Generate insights from quadrant-based stratification

        Args:
            metrics: Dictionary of metric DataFrames

        Returns:
            String with stratification insights
        """
        logger.info("Generating stratification insights")

        insights = []
        insights.append("## Hospital Stratification: Spending vs Readmissions\n")
        insights.append("*Hospitals classified by median spending and median readmission rates*\n\n")

        hospital_strat = metrics.get('hospital_stratification', pd.DataFrame())
        condition_strat = metrics.get('hospital_condition_stratification', pd.DataFrame())

        if hospital_strat.empty and condition_strat.empty:
            insights.append("*No stratification data available.*\n\n")
            return "".join(insights)

        # Aggregate stratification summary
        if not hospital_strat.empty:
            classified = hospital_strat[hospital_strat['quadrant_code'].notna()].copy()

            if not classified.empty:
                insights.append("### Quadrant Distribution (Aggregate)\n")

                quad_counts = classified['quadrant_code'].value_counts().sort_index()
                total = len(classified)

                for q_code in ['Q1', 'Q2', 'Q3', 'Q4']:
                    count = quad_counts.get(q_code, 0)
                    pct = (count / total * 100) if total > 0 else 0

                    quad_names = {
                        'Q1': 'Efficient (Low Spend, Low Readm)',
                        'Q2': 'Quality Problem (Low Spend, High Readm)',
                        'Q3': 'Cost Problem (High Spend, Low Readm)',
                        'Q4': 'CRISIS (High Spend, High Readm)'
                    }

                    insights.append(f"- **{q_code}: {quad_names[q_code]}**: {count} hospitals ({pct:.1f}%)\n")

                insights.append("\n")

                # Q4 CRISIS hospitals - highest priority
                q4_hospitals = classified[classified['quadrant_code'] == 'Q4'].sort_values(
                    'total_spending_per_episode', ascending=False
                )

                if not q4_hospitals.empty:
                    insights.append("### Q4 CRISIS Hospitals (High Spend + High Readmissions)\n")
                    insights.append(f"**{len(q4_hospitals)} hospitals** require immediate attention - both spending AND readmission rates exceed state median.\n\n")

                    insights.append("**Top 10 Crisis Hospitals by Spending:**\n\n")

                    for idx, row in q4_hospitals.head(10).iterrows():
                        insights.append(f"**{row['hospital_name']}** ({row['city']})\n")
                        insights.append(f"  - Spending per Episode: ${row['total_spending_per_episode']:,.2f}\n")
                        insights.append(f"  - Avg Excess Readmission Ratio: {row['avg_err_score']:.3f}\n")
                        insights.append(f"  - Conditions Measured: {row['condition_count']}\n\n")

                    insights.append("\n")

                # Q2 Quality problem hospitals
                q2_hospitals = classified[classified['quadrant_code'] == 'Q2'].sort_values(
                    'avg_err_score', ascending=False
                )

                if not q2_hospitals.empty:
                    insights.append(f"### Q2 Quality Problem Hospitals ({len(q2_hospitals)} hospitals)\n")
                    insights.append("*These hospitals have high readmission rates despite below-median spending - clinical interventions may improve outcomes:*\n\n")

                    for idx, row in q2_hospitals.head(5).iterrows():
                        insights.append(f"- **{row['hospital_name']}**: ERR={row['avg_err_score']:.3f}, Spending=${row['total_spending_per_episode']:,.2f}\n")

                    insights.append("\n")

                # Q3 Cost problem hospitals
                q3_hospitals = classified[classified['quadrant_code'] == 'Q3'].sort_values(
                    'total_spending_per_episode', ascending=False
                )

                if not q3_hospitals.empty:
                    insights.append(f"### Q3 Cost Problem Hospitals ({len(q3_hospitals)} hospitals)\n")
                    insights.append("*These hospitals have high spending despite below-median readmissions - efficiency improvements may reduce costs:*\n\n")

                    for idx, row in q3_hospitals.head(5).iterrows():
                        insights.append(f"- **{row['hospital_name']}**: Spending=${row['total_spending_per_episode']:,.2f}, ERR={row['avg_err_score']:.3f}\n")

                    insights.append("\n")

        # Condition-specific insights
        if not condition_strat.empty:
            classified_cond = condition_strat[condition_strat['quadrant_code'].notna()].copy()

            if not classified_cond.empty:
                insights.append("### Condition-Specific Stratification\n")

                # Hospitals in Q4 for multiple conditions
                q4_cond = classified_cond[classified_cond['quadrant_code'] == 'Q4']

                if not q4_cond.empty:
                    q4_multi = q4_cond.groupby('ccn').agg({
                        'hospital_name': 'first',
                        'condition': 'count'
                    }).reset_index()

                    q4_multi.columns = ['ccn', 'hospital_name', 'crisis_condition_count']
                    q4_multi = q4_multi.sort_values('crisis_condition_count', ascending=False)

                    # Filter to hospitals with crisis in 3+ conditions
                    q4_severe = q4_multi[q4_multi['crisis_condition_count'] >= 3]

                    if not q4_severe.empty:
                        insights.append(f"**{len(q4_severe)} hospitals** are in crisis (Q4) for **3 or more conditions**:\n\n")

                        for idx, row in q4_severe.head(10).iterrows():
                            crisis_count = row['crisis_condition_count']
                            insights.append(f"- **{row['hospital_name']}**: Crisis in {crisis_count} condition(s)\n")

                            # Get the specific conditions
                            hosp_conditions = q4_cond[q4_cond['ccn'] == row['ccn']]['condition'].tolist()
                            cond_names = [c.replace('READM-30-', '').replace('-HRRP', '') for c in hosp_conditions]
                            insights.append(f"  ({', '.join(cond_names)})\n")

                        insights.append("\n")

                # Worst condition by crisis count
                insights.append("**Conditions with Most Q4 Crisis Hospitals:**\n\n")

                q4_by_condition = q4_cond.groupby('condition').size().reset_index(name='q4_count')
                q4_by_condition = q4_by_condition.sort_values('q4_count', ascending=False)

                for idx, row in q4_by_condition.iterrows():
                    cond_name = row['condition'].replace('READM-30-', '').replace('-HRRP', '')
                    insights.append(f"- **{cond_name}**: {row['q4_count']} hospitals in crisis\n")

                insights.append("\n")

        return "".join(insights)

    def generate_recommendations(self, metrics):
        """
        Generate actionable recommendations

        Args:
            metrics: Dictionary of metric DataFrames

        Returns:
            String with recommendations
        """
        logger.info("Generating recommendations")

        recommendations = []
        recommendations.append("## Recommendations for Analysts\n")

        networks = metrics.get('networks', pd.DataFrame())

        if not networks.empty:
            required_cols = ['weighted_avg_spend_per_discharge', 'weighted_avg_excess_readmission_ratio']

            if all(col in networks.columns for col in required_cols):
                complete_networks = networks.dropna(subset=required_cols)

                if not complete_networks.empty:
                    recommendations.append("### Target Networks for Intervention\n")
                    recommendations.append("1. **High Priority**: Networks in top quartile for both spending and readmissions\n")
                    recommendations.append("2. **Secondary Priority**: Networks in top quartile for spending with median or worse readmissions\n")
                    recommendations.append("3. **Benchmark Studies**: Compare high-cost networks against efficient networks to identify process improvements\n\n")

        recommendations.append("### Suggested Next Steps\n")
        recommendations.append("1. Conduct deep-dive analysis on identified high-cost/poor-outcome networks\n")
        recommendations.append("2. Interview efficient benchmark networks to document best practices\n")
        recommendations.append("3. Analyze condition-specific drivers at the hospital level\n")
        recommendations.append("4. Assess correlation between HCAHPS scores and readmission rates\n")
        recommendations.append("5. Track year-over-year trends to identify deteriorating or improving networks\n\n")

        return "".join(recommendations)

    def generate_all_narratives(self):
        """
        Generate complete narrative report

        Returns:
            String with full report
        """
        logger.info("="*60)
        logger.info("NY HOSPITAL READMISSIONS & SPEND ANALYTICS")
        logger.info("NARRATIVE AGENT - Generating Insights")
        logger.info("="*60)

        # Load metrics
        metrics = self.load_metrics()

        # Generate all sections
        report = []

        report.append("# NY Hospital Readmissions & Spend Analytics\n")
        report.append("# Narrative Insights Report\n\n")

        report.append(self.generate_executive_summary(metrics))

        networks = metrics.get('networks', pd.DataFrame())
        if not networks.empty:
            report.append(self.identify_high_cost_poor_outcome_networks(networks))
            report.append(self.identify_efficient_benchmark_networks(networks))

        conditions = metrics.get('conditions', pd.DataFrame())
        if not conditions.empty:
            report.append(self.analyze_condition_drivers(conditions))

        # Add stratification insights
        hospital_strat = metrics.get('hospital_stratification', pd.DataFrame())
        condition_strat = metrics.get('hospital_condition_stratification', pd.DataFrame())
        if not hospital_strat.empty or not condition_strat.empty:
            report.append(self.generate_stratification_insights(metrics))

        report.append(self.generate_recommendations(metrics))

        report.append("\n---\n")
        report.append("*Report generated by US Hospital Readmissions & Spend Analytics System*\n")
        report.append("*Multi-State Analysis: CA, WA, OR, NY, MA, CT, RI, NH, VT, ME, FL*\n")
        report.append("*All insights are derived directly from CMS public datasets*\n")

        full_report = "".join(report)

        # Save report
        self.insights_file.write_text(full_report)
        logger.info(f"Saved insights report to {self.insights_file}")

        # Also log to console
        logger.info("\n" + "="*60)
        logger.info("NARRATIVE INSIGHTS")
        logger.info("="*60 + "\n")
        print(full_report)

        logger.info("="*60)
        logger.info("NARRATIVE GENERATION COMPLETE")
        logger.info("="*60)

        return full_report


def main():
    """Main execution function"""
    logger.info("Starting Narrative Agent")

    # Initialize agent
    agent = NarrativeAgent()

    # Generate narratives
    report = agent.generate_all_narratives()

    if report:
        logger.info("Narrative generation completed successfully")
        return 0
    else:
        logger.error("Narrative generation failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
