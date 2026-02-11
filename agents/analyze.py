"""
Analytics Agent - US Hospital Readmissions & Spend Analytics

Responsibilities:
- Compute metrics at hospital and state level
- Calculate: spending per episode, excess readmission ratios, state-specific and national percentiles
- Implement state-specific stratification (to account for cost of living differences)
- Create condition-level summaries
- Output: hospital_metrics.csv, condition_metrics.csv, hospital_stratification.csv, hospital_condition_stratification.csv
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
log_file = log_dir / f"analyze_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class AnalyticsAgent:
    """Agent responsible for computing analytics and metrics"""

    def __init__(self, base_dir=None):
        """Initialize the analytics agent"""
        if base_dir is None:
            self.base_dir = Path(__file__).parent.parent
        else:
            self.base_dir = Path(base_dir)

        self.clean_dir = self.base_dir / "data_clean"
        self.features_dir = self.base_dir / "data_features"
        self.features_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"Initialized AnalyticsAgent")
        logger.info(f"Clean data directory: {self.clean_dir}")
        logger.info(f"Features directory: {self.features_dir}")

    def load_clean_data(self):
        """
        Load all clean datasets

        Returns:
            Dictionary of DataFrames
        """
        logger.info("Loading clean datasets")

        data = {}

        # Load hospitals
        hospitals_file = self.clean_dir / "hospitals.csv"
        if hospitals_file.exists():
            data['hospitals'] = pd.read_csv(hospitals_file)
            logger.info(f"Loaded hospitals: {len(data['hospitals'])} rows")
        else:
            logger.warning(f"Hospitals file not found: {hospitals_file}")
            data['hospitals'] = pd.DataFrame()

        # Load readmissions
        readmissions_file = self.clean_dir / "readmissions.csv"
        if readmissions_file.exists():
            data['readmissions'] = pd.read_csv(readmissions_file)
            logger.info(f"Loaded readmissions: {len(data['readmissions'])} rows")
        else:
            logger.warning(f"Readmissions file not found: {readmissions_file}")
            data['readmissions'] = pd.DataFrame()

        # Load payments
        payments_file = self.clean_dir / "payments.csv"
        if payments_file.exists():
            data['payments'] = pd.read_csv(payments_file)
            logger.info(f"Loaded payments: {len(data['payments'])} rows")
        else:
            logger.warning(f"Payments file not found: {payments_file}")
            data['payments'] = pd.DataFrame()

        # Load HCAHPS
        hcahps_file = self.clean_dir / "hcahps.csv"
        if hcahps_file.exists():
            data['hcahps'] = pd.read_csv(hcahps_file)
            logger.info(f"Loaded HCAHPS: {len(data['hcahps'])} rows")
        else:
            logger.warning(f"HCAHPS file not found: {hcahps_file}")
            data['hcahps'] = pd.DataFrame()

        return data

    def calculate_stratification_thresholds(self, spending, readmissions):
        """
        Calculate median thresholds for stratification

        Args:
            spending: Series of spending values
            readmissions: Series of readmission values

        Returns:
            Dictionary with thresholds and statistics
        """
        # Remove missing values
        spending_valid = spending.dropna()
        readmissions_valid = readmissions.dropna()

        thresholds = {
            'spending_median': spending_valid.median() if len(spending_valid) > 0 else None,
            'spending_mean': spending_valid.mean() if len(spending_valid) > 0 else None,
            'spending_n': len(spending_valid),
            'readmission_median': readmissions_valid.median() if len(readmissions_valid) > 0 else None,
            'readmission_mean': readmissions_valid.mean() if len(readmissions_valid) > 0 else None,
            'readmission_n': len(readmissions_valid)
        }

        return thresholds

    def classify_quadrant(self, spending, readmission, spending_threshold, readmission_threshold):
        """
        Classify hospital into quadrant based on spending and readmission

        Quadrants:
        - Q1: Low Spend, Low Readmission (Efficient)
        - Q2: Low Spend, High Readmission (Quality Problem)
        - Q3: High Spend, Low Readmission (Cost Problem)
        - Q4: High Spend, High Readmission (CRISIS - Priority Target)

        Args:
            spending: Hospital spending value
            readmission: Hospital readmission value
            spending_threshold: Median spending
            readmission_threshold: Median readmission

        Returns:
            Tuple of (quadrant_code, quadrant_name, is_priority)
        """
        # Handle missing values
        if pd.isna(spending) or pd.isna(readmission):
            return (None, 'Insufficient Data', False)

        if pd.isna(spending_threshold) or pd.isna(readmission_threshold):
            return (None, 'Thresholds Unavailable', False)

        # Classify
        high_spend = spending >= spending_threshold
        high_readm = readmission >= readmission_threshold

        if not high_spend and not high_readm:
            return ('Q1', 'Efficient (Low Spend, Low Readm)', False)
        elif not high_spend and high_readm:
            return ('Q2', 'Quality Problem (Low Spend, High Readm)', True)
        elif high_spend and not high_readm:
            return ('Q3', 'Cost Problem (High Spend, Low Readm)', True)
        else:  # high_spend and high_readm
            return ('Q4', 'CRISIS (High Spend, High Readm)', True)

    def compute_hospital_condition_stratification(self, data):
        """
        Compute condition-specific stratification for all 6 conditions

        For each condition, classify hospitals into quadrants based on:
        - Hospital-level spending (same for all conditions)
        - Condition-specific excess readmission ratio

        Args:
            data: Dictionary of clean DataFrames

        Returns:
            DataFrame with hospital-condition stratification (~762 rows)
        """
        logger.info("="*60)
        logger.info("Computing Hospital-Condition Stratification")
        logger.info("="*60)

        hospitals = data['hospitals']
        payments = data['payments']
        readmissions = data['readmissions']

        if hospitals.empty or payments.empty or readmissions.empty:
            logger.error("Cannot compute stratification - missing required data")
            return pd.DataFrame()

        # Get hospital spending data
        # Sum spending across all periods and claim types per hospital (most recent year)
        payment_agg = payments.groupby(['ccn', 'year']).agg({
            'avg_spending_numeric': 'sum'
        }).reset_index()

        payment_agg.rename(columns={
            'avg_spending_numeric': 'total_spending_per_episode'
        }, inplace=True)

        # Get most recent year
        latest_payment_year = payment_agg['year'].max()
        spending_data = payment_agg[payment_agg['year'] == latest_payment_year][
            ['ccn', 'total_spending_per_episode']
        ].copy()

        logger.info(f"Loaded spending data for {len(spending_data)} hospitals (year {latest_payment_year})")

        # Get hospital info for merging
        hospital_info = hospitals[['ccn', 'hospital_name', 'city', 'state']].copy()

        # Define 6 target conditions
        target_conditions = [
            'READM-30-HF-HRRP',      # Heart Failure
            'READM-30-COPD-HRRP',    # COPD
            'READM-30-PN-HRRP',      # Pneumonia
            'READM-30-AMI-HRRP',     # AMI (Heart Attack)
            'READM-30-CABG-HRRP',    # CABG (Coronary Artery Bypass Graft)
            'READM-30-HIP-KNEE-HRRP' # Hip/Knee Replacement
        ]

        all_stratifications = []

        # Process each condition
        for condition in target_conditions:
            logger.info(f"\nProcessing condition: {condition}")

            # Filter readmissions for this condition
            condition_readm = readmissions[
                readmissions['measure_name'] == condition
            ].copy()

            if condition_readm.empty:
                logger.warning(f"  No data for {condition}, skipping")
                continue

            # Get most recent year for this condition
            latest_readm_year = condition_readm['year'].max()
            condition_readm = condition_readm[condition_readm['year'] == latest_readm_year]

            # Take one row per hospital (should already be unique, but ensure it)
            condition_readm = condition_readm.drop_duplicates(subset=['ccn'], keep='first')

            logger.info(f"  Found {len(condition_readm)} hospitals with readmission data (year {latest_readm_year})")

            # Merge spending + readmissions + hospital info
            merged = spending_data.merge(condition_readm[['ccn', 'score_numeric']], on='ccn', how='inner')
            merged = merged.merge(hospital_info, on='ccn', how='left')

            if merged.empty:
                logger.warning(f"  No hospitals with both spending and readmission data for {condition}")
                continue

            # Filter out hospitals with missing state
            merged = merged[merged['state'].notna()].copy()

            if merged.empty:
                logger.warning(f"  No hospitals with valid state information for {condition}")
                continue

            logger.info(f"  Merged dataset: {len(merged)} hospitals across {merged['state'].nunique()} states")

            # Calculate NATIONAL thresholds (for reference/comparison)
            national_thresholds = self.calculate_stratification_thresholds(
                merged['total_spending_per_episode'],
                merged['score_numeric']
            )

            logger.info(f"  NATIONAL thresholds:")
            logger.info(f"    Spending median: ${national_thresholds['spending_median']:.2f}, n={national_thresholds['spending_n']}")
            logger.info(f"    Readmission (ERR) median: {national_thresholds['readmission_median']:.3f}, n={national_thresholds['readmission_n']}")

            # Add national thresholds as reference columns
            merged['national_spending_median'] = national_thresholds['spending_median']
            merged['national_err_median'] = national_thresholds['readmission_median']

            # Calculate STATE-SPECIFIC thresholds and classify by state
            logger.info(f"  Calculating state-specific thresholds:")

            # Create columns for state-specific thresholds
            merged['state_spending_median'] = np.nan
            merged['state_err_median'] = np.nan
            merged['quadrant_code'] = None
            merged['quadrant_name'] = None
            merged['is_priority'] = False

            # Process each state
            for state in merged['state'].unique():
                state_data = merged[merged['state'] == state]

                if len(state_data) < 2:
                    logger.warning(f"    {state}: Only {len(state_data)} hospital(s), skipping state-specific thresholds")
                    continue

                # Calculate state-specific thresholds
                state_thresholds = self.calculate_stratification_thresholds(
                    state_data['total_spending_per_episode'],
                    state_data['score_numeric']
                )

                logger.info(f"    {state}: Spending=${state_thresholds['spending_median']:.2f}, ERR={state_thresholds['readmission_median']:.3f}, n={len(state_data)}")

                # Store state thresholds in dataframe
                merged.loc[merged['state'] == state, 'state_spending_median'] = state_thresholds['spending_median']
                merged.loc[merged['state'] == state, 'state_err_median'] = state_thresholds['readmission_median']

                # Classify each hospital in this state
                for idx in state_data.index:
                    quadrant = self.classify_quadrant(
                        merged.loc[idx, 'total_spending_per_episode'],
                        merged.loc[idx, 'score_numeric'],
                        state_thresholds['spending_median'],
                        state_thresholds['readmission_median']
                    )
                    merged.loc[idx, 'quadrant_code'] = quadrant[0]
                    merged.loc[idx, 'quadrant_name'] = quadrant[1]
                    merged.loc[idx, 'is_priority'] = quadrant[2]

            # Add condition info
            merged['condition'] = condition
            merged['condition_year'] = latest_readm_year
            merged['payment_year'] = latest_payment_year
            merged = merged.rename(columns={'score_numeric': 'err_score'})

            # Log quadrant distribution
            quadrant_counts = merged['quadrant_code'].value_counts().sort_index()
            logger.info(f"  Quadrant distribution:")
            for q_code, count in quadrant_counts.items():
                logger.info(f"    {q_code}: {count} hospitals")

            # Collect results
            all_stratifications.append(merged)

        if not all_stratifications:
            logger.error("No stratification data generated for any condition")
            return pd.DataFrame()

        # Combine all conditions
        stratification_df = pd.concat(all_stratifications, ignore_index=True)

        # Select and order columns
        output_cols = [
            'ccn', 'hospital_name', 'city', 'state',
            'condition', 'condition_year', 'payment_year',
            'total_spending_per_episode', 'err_score',
            'state_spending_median', 'state_err_median',
            'national_spending_median', 'national_err_median',
            'quadrant_code', 'quadrant_name', 'is_priority'
        ]

        available_cols = [col for col in output_cols if col in stratification_df.columns]
        stratification_df = stratification_df[available_cols]

        # Sort by state, condition, then quadrant
        stratification_df = stratification_df.sort_values(['state', 'condition', 'quadrant_code'])

        # Log summary
        logger.info("\n" + "="*60)
        logger.info("Condition Stratification Summary:")
        logger.info(f"  Total hospital-condition pairs: {len(stratification_df)}")
        logger.info(f"  Unique hospitals: {stratification_df['ccn'].nunique()}")
        logger.info(f"  Conditions covered: {stratification_df['condition'].nunique()}")
        logger.info(f"\nOverall quadrant distribution:")
        for q_code, count in stratification_df['quadrant_code'].value_counts().sort_index().items():
            pct = (count / len(stratification_df)) * 100
            logger.info(f"    {q_code}: {count} ({pct:.1f}%)")

        # Identify hospitals in Q4 (CRISIS) for multiple conditions
        q4_hospitals = stratification_df[stratification_df['quadrant_code'] == 'Q4']
        if not q4_hospitals.empty:
            q4_counts = q4_hospitals.groupby('ccn').size().sort_values(ascending=False)
            multi_q4 = q4_counts[q4_counts > 1]
            if not multi_q4.empty:
                logger.info(f"\n  Hospitals in Q4 (CRISIS) for multiple conditions: {len(multi_q4)}")
                logger.info(f"  Top hospitals:")
                for ccn, count in multi_q4.head(5).items():
                    hosp_name = stratification_df[stratification_df['ccn'] == ccn]['hospital_name'].iloc[0]
                    logger.info(f"    {hosp_name}: {count} conditions")

        # Save to file
        output_file = self.features_dir / "hospital_condition_stratification.csv"
        stratification_df.to_csv(output_file, index=False)
        logger.info(f"\nSaved condition stratification to {output_file}")
        logger.info("="*60)

        return stratification_df

    def compute_hospital_aggregate_stratification(self, data):
        """
        Compute aggregate hospital stratification (averaged across all conditions)

        Classify hospitals into quadrants based on:
        - Hospital-level spending
        - Average excess readmission ratio across all 6 conditions

        Args:
            data: Dictionary of clean DataFrames

        Returns:
            DataFrame with hospital aggregate stratification (~127 rows)
        """
        logger.info("="*60)
        logger.info("Computing Hospital Aggregate Stratification")
        logger.info("="*60)

        hospitals = data['hospitals']
        payments = data['payments']
        readmissions = data['readmissions']

        if hospitals.empty or payments.empty or readmissions.empty:
            logger.error("Cannot compute stratification - missing required data")
            return pd.DataFrame()

        # Get hospital spending data
        payment_agg = payments.groupby(['ccn', 'year']).agg({
            'avg_spending_numeric': 'sum'
        }).reset_index()

        payment_agg.rename(columns={
            'avg_spending_numeric': 'total_spending_per_episode'
        }, inplace=True)

        # Get most recent year
        latest_payment_year = payment_agg['year'].max()
        spending_data = payment_agg[payment_agg['year'] == latest_payment_year][
            ['ccn', 'total_spending_per_episode']
        ].copy()

        logger.info(f"Loaded spending data for {len(spending_data)} hospitals (year {latest_payment_year})")

        # Get hospital info
        hospital_info = hospitals[['ccn', 'hospital_name', 'city', 'state', 'hospital_type']].copy()

        # Target conditions
        target_conditions = [
            'READM-30-HF-HRRP',
            'READM-30-COPD-HRRP',
            'READM-30-PN-HRRP',
            'READM-30-AMI-HRRP',
            'READM-30-CABG-HRRP',
            'READM-30-HIP-KNEE-HRRP'
        ]

        # Filter readmissions to target conditions
        condition_readm = readmissions[
            readmissions['measure_name'].isin(target_conditions)
        ].copy()

        if condition_readm.empty:
            logger.error("No readmission data for target conditions")
            return pd.DataFrame()

        # Get most recent year
        latest_readm_year = condition_readm['year'].max()
        condition_readm = condition_readm[condition_readm['year'] == latest_readm_year]

        logger.info(f"Loaded readmission data for {len(condition_readm)} hospital-condition pairs (year {latest_readm_year})")

        # Calculate average ERR across all conditions per hospital
        readm_avg = condition_readm.groupby('ccn').agg({
            'score_numeric': ['mean', 'count']
        }).reset_index()

        readm_avg.columns = ['ccn', 'avg_err_score', 'condition_count']

        logger.info(f"Calculated average ERR for {len(readm_avg)} hospitals")
        logger.info(f"  Mean conditions per hospital: {readm_avg['condition_count'].mean():.1f}")

        # Merge spending + readmissions + hospital info
        merged = spending_data.merge(readm_avg, on='ccn', how='inner')
        merged = merged.merge(hospital_info, on='ccn', how='left')

        # Filter out hospitals with missing state
        merged = merged[merged['state'].notna()].copy()

        if merged.empty:
            logger.error("No hospitals with valid state information")
            return pd.DataFrame()

        logger.info(f"Merged dataset: {len(merged)} hospitals across {merged['state'].nunique()} states")

        # Calculate NATIONAL aggregate thresholds (for reference/comparison)
        national_thresholds = self.calculate_stratification_thresholds(
            merged['total_spending_per_episode'],
            merged['avg_err_score']
        )

        logger.info(f"NATIONAL aggregate thresholds:")
        logger.info(f"  Spending median: ${national_thresholds['spending_median']:.2f}, n={national_thresholds['spending_n']}")
        logger.info(f"  Avg ERR median: {national_thresholds['readmission_median']:.3f}, n={national_thresholds['readmission_n']}")

        # Add national thresholds as reference columns
        merged['national_spending_median'] = national_thresholds['spending_median']
        merged['national_err_median'] = national_thresholds['readmission_median']

        # Calculate STATE-SPECIFIC thresholds and classify by state
        logger.info(f"\nCalculating state-specific thresholds:")

        # Create columns for state-specific thresholds and classification
        merged['state_spending_median'] = np.nan
        merged['state_err_median'] = np.nan
        merged['quadrant_code'] = None
        merged['quadrant_name'] = None
        merged['is_priority'] = False

        # Process each state
        for state in sorted(merged['state'].unique()):
            state_data = merged[merged['state'] == state]

            if len(state_data) < 2:
                logger.warning(f"  {state}: Only {len(state_data)} hospital(s), skipping state-specific thresholds")
                continue

            # Calculate state-specific thresholds
            state_thresholds = self.calculate_stratification_thresholds(
                state_data['total_spending_per_episode'],
                state_data['avg_err_score']
            )

            logger.info(f"  {state}: Spending=${state_thresholds['spending_median']:.2f}, ERR={state_thresholds['readmission_median']:.3f}, n={len(state_data)}")

            # Store state thresholds
            merged.loc[merged['state'] == state, 'state_spending_median'] = state_thresholds['spending_median']
            merged.loc[merged['state'] == state, 'state_err_median'] = state_thresholds['readmission_median']

            # Classify each hospital in this state
            for idx in state_data.index:
                quadrant = self.classify_quadrant(
                    merged.loc[idx, 'total_spending_per_episode'],
                    merged.loc[idx, 'avg_err_score'],
                    state_thresholds['spending_median'],
                    state_thresholds['readmission_median']
                )
                merged.loc[idx, 'quadrant_code'] = quadrant[0]
                merged.loc[idx, 'quadrant_name'] = quadrant[1]
                merged.loc[idx, 'is_priority'] = quadrant[2]

        # Add metadata
        merged['payment_year'] = latest_payment_year
        merged['readmission_year'] = latest_readm_year

        # Log quadrant distribution
        logger.info("\nQuadrant distribution:")
        quadrant_counts = merged['quadrant_code'].value_counts().sort_index()
        for q_code, count in quadrant_counts.items():
            pct = (count / len(merged)) * 100
            logger.info(f"  {q_code}: {count} ({pct:.1f}%)")

        # Highlight Q4 (CRISIS) hospitals
        q4_hospitals = merged[merged['quadrant_code'] == 'Q4'].sort_values(
            'total_spending_per_episode', ascending=False
        )

        if not q4_hospitals.empty:
            logger.info(f"\nQ4 CRISIS hospitals (High Spend + High Readmission): {len(q4_hospitals)}")
            logger.info("  Top 5 by spending:")
            for idx, row in q4_hospitals.head(5).iterrows():
                logger.info(f"    {row['hospital_name']}: ${row['total_spending_per_episode']:.2f}, ERR={row['avg_err_score']:.3f}")

        # Select and order columns
        output_cols = [
            'ccn', 'hospital_name', 'city', 'state', 'hospital_type',
            'total_spending_per_episode', 'avg_err_score', 'condition_count',
            'state_spending_median', 'state_err_median',
            'national_spending_median', 'national_err_median',
            'quadrant_code', 'quadrant_name', 'is_priority',
            'payment_year', 'readmission_year'
        ]

        available_cols = [col for col in output_cols if col in merged.columns]
        stratification_df = merged[available_cols]

        # Sort by state, quadrant, then by spending (descending)
        stratification_df = stratification_df.sort_values(
            ['state', 'quadrant_code', 'total_spending_per_episode'],
            ascending=[True, True, False]
        )

        # Save to file
        output_file = self.features_dir / "hospital_stratification.csv"
        stratification_df.to_csv(output_file, index=False)
        logger.info(f"\nSaved aggregate stratification to {output_file}")
        logger.info("="*60)

        return stratification_df

    def compute_hospital_metrics(self, data):
        """
        Compute hospital-level metrics

        Args:
            data: Dictionary of clean DataFrames

        Returns:
            DataFrame with hospital metrics
        """
        logger.info("="*60)
        logger.info("Computing Hospital-Level Metrics")
        logger.info("="*60)

        hospitals = data['hospitals']
        payments = data['payments']
        readmissions = data['readmissions']

        if hospitals.empty:
            logger.error("No hospital data available")
            return pd.DataFrame()

        # Start with hospital base info
        metrics = hospitals[['ccn', 'hospital_name', 'city', 'state', 'hospital_type']].copy()

        # Calculate payment metrics
        if not payments.empty and 'avg_spending_numeric' in payments.columns:
            logger.info("Calculating payment metrics from episode spending data")

            # Sum spending across all periods and claim types per hospital
            payment_agg = payments.groupby(['ccn', 'year']).agg({
                'avg_spending_numeric': 'sum'
            }).reset_index()

            payment_agg.rename(columns={
                'avg_spending_numeric': 'total_spending_per_episode'
            }, inplace=True)

            # Get most recent year
            if 'year' in payment_agg.columns and not payment_agg['year'].isna().all():
                latest_year = payment_agg['year'].max()
                payment_latest = payment_agg[payment_agg['year'] == latest_year].copy()

                # Merge with metrics
                metrics = metrics.merge(
                    payment_latest[['ccn', 'total_spending_per_episode', 'year']],
                    on='ccn',
                    how='left',
                    suffixes=('', '_payment')
                )

                metrics.rename(columns={
                    'year': 'payment_year'
                }, inplace=True)

                logger.info(f"Merged payment data for year {latest_year}")
                logger.info(f"Hospitals with payment data: {metrics['total_spending_per_episode'].notna().sum()}")
            else:
                logger.warning("No valid year data in payments")

        # Calculate readmission metrics
        if not readmissions.empty:
            logger.info("Calculating readmission metrics")

            # Filter for overall readmission measures
            readm_overall = readmissions[
                readmissions['measure_name'].str.contains('hospital wide|overall|readmission',
                                                         case=False, na=False)
            ].copy()

            if not readm_overall.empty:
                # Get most recent year
                latest_year = readm_overall['year'].max()
                readm_latest = readm_overall[readm_overall['year'] == latest_year].copy()

                # Average scores by hospital
                readm_agg = readm_latest.groupby('ccn').agg({
                    'score_numeric': 'mean',
                    'year': 'first'
                }).reset_index()

                readm_agg.rename(columns={
                    'score_numeric': 'excess_readmission_ratio',
                    'year': 'readmission_year'
                }, inplace=True)

                # Merge with metrics
                metrics = metrics.merge(
                    readm_agg[['ccn', 'excess_readmission_ratio', 'readmission_year']],
                    on='ccn',
                    how='left'
                )

                logger.info(f"Merged readmission data for year {latest_year}")

        # Calculate NATIONAL percentiles (across all states)
        if 'total_spending_per_episode' in metrics.columns:
            metrics['spend_percentile_national'] = metrics['total_spending_per_episode'].rank(pct=True) * 100

        if 'excess_readmission_ratio' in metrics.columns:
            metrics['readmission_percentile_national'] = metrics['excess_readmission_ratio'].rank(pct=True) * 100

        # Calculate STATE-SPECIFIC percentiles (within each state)
        if 'total_spending_per_episode' in metrics.columns and 'state' in metrics.columns:
            metrics['spend_percentile_state'] = metrics.groupby('state')['total_spending_per_episode'].rank(pct=True) * 100

        if 'excess_readmission_ratio' in metrics.columns and 'state' in metrics.columns:
            metrics['readmission_percentile_state'] = metrics.groupby('state')['excess_readmission_ratio'].rank(pct=True) * 100

        # Log summary statistics
        logger.info("Hospital Metrics Summary:")
        logger.info(f"  Total hospitals: {len(metrics)}")

        if 'total_spending_per_episode' in metrics.columns:
            logger.info(f"  Total spending per episode - Mean: ${metrics['total_spending_per_episode'].mean():.2f}, "
                       f"Median: ${metrics['total_spending_per_episode'].median():.2f}")

        if 'excess_readmission_ratio' in metrics.columns:
            logger.info(f"  Excess readmission ratio - Mean: {metrics['excess_readmission_ratio'].mean():.3f}, "
                       f"Median: {metrics['excess_readmission_ratio'].median():.3f}")

        # Save hospital metrics
        output_file = self.features_dir / "hospital_metrics.csv"
        metrics.to_csv(output_file, index=False)
        logger.info(f"Saved hospital metrics to {output_file}")

        return metrics

    def compute_network_metrics(self, hospital_metrics):
        """
        Compute network-level metrics (discharge-weighted)

        Args:
            hospital_metrics: DataFrame with hospital-level metrics

        Returns:
            DataFrame with network metrics
        """
        logger.info("="*60)
        logger.info("Computing Network-Level Metrics")
        logger.info("="*60)

        if hospital_metrics.empty or 'network_name' not in hospital_metrics.columns:
            logger.warning("Cannot compute network metrics - no hospital data or network names")
            return pd.DataFrame()

        # Filter hospitals with network information
        network_hospitals = hospital_metrics[hospital_metrics['network_name'].notna()].copy()

        if network_hospitals.empty:
            logger.warning("No hospitals with network affiliation found")
            return pd.DataFrame()

        logger.info(f"Computing metrics for {network_hospitals['network_name'].nunique()} networks")

        # Group by network
        network_groups = network_hospitals.groupby('network_name')

        network_metrics = []

        for network_name, group in network_groups:
            network_data = {'network_name': network_name}

            # Count hospitals
            network_data['hospital_count'] = len(group)

            # Total discharges
            if 'total_discharges' in group.columns:
                total_discharges = group['total_discharges'].sum()
                network_data['total_discharges'] = total_discharges

                # Weighted average spend per discharge
                if 'spend_per_discharge' in group.columns:
                    group_with_spend = group[group['spend_per_discharge'].notna()].copy()
                    if not group_with_spend.empty:
                        weighted_spend = (
                            (group_with_spend['spend_per_discharge'] * group_with_spend['total_discharges']).sum() /
                            group_with_spend['total_discharges'].sum()
                        )
                        network_data['weighted_avg_spend_per_discharge'] = weighted_spend

                # Weighted average excess readmission ratio
                if 'excess_readmission_ratio' in group.columns:
                    group_with_err = group[group['excess_readmission_ratio'].notna()].copy()
                    if not group_with_err.empty:
                        weighted_err = (
                            (group_with_err['excess_readmission_ratio'] * group_with_err['total_discharges']).sum() /
                            group_with_err['total_discharges'].sum()
                        )
                        network_data['weighted_avg_excess_readmission_ratio'] = weighted_err

            network_metrics.append(network_data)

        network_df = pd.DataFrame(network_metrics)

        # Calculate NY percentiles for networks
        if 'weighted_avg_spend_per_discharge' in network_df.columns:
            network_df['spend_percentile_ny'] = (
                network_df['weighted_avg_spend_per_discharge'].rank(pct=True) * 100
            )

        if 'weighted_avg_excess_readmission_ratio' in network_df.columns:
            network_df['readmission_percentile_ny'] = (
                network_df['weighted_avg_excess_readmission_ratio'].rank(pct=True) * 100
            )

        # Sort by spend (descending)
        if 'weighted_avg_spend_per_discharge' in network_df.columns:
            network_df = network_df.sort_values('weighted_avg_spend_per_discharge', ascending=False)

        # Log summary
        logger.info("Network Metrics Summary:")
        logger.info(f"  Total networks: {len(network_df)}")

        if 'weighted_avg_spend_per_discharge' in network_df.columns:
            logger.info(f"  Weighted avg spend - Mean: ${network_df['weighted_avg_spend_per_discharge'].mean():.2f}, "
                       f"Median: ${network_df['weighted_avg_spend_per_discharge'].median():.2f}")

        if 'weighted_avg_excess_readmission_ratio' in network_df.columns:
            logger.info(f"  Weighted avg ERR - Mean: {network_df['weighted_avg_excess_readmission_ratio'].mean():.3f}, "
                       f"Median: {network_df['weighted_avg_excess_readmission_ratio'].median():.3f}")

        # Save network metrics
        output_file = self.features_dir / "network_metrics.csv"
        network_df.to_csv(output_file, index=False)
        logger.info(f"Saved network metrics to {output_file}")

        return network_df

    def compute_condition_metrics(self, data):
        """
        Compute condition-level metrics

        Args:
            data: Dictionary of clean DataFrames

        Returns:
            DataFrame with condition-specific metrics
        """
        logger.info("="*60)
        logger.info("Computing Condition-Level Metrics")
        logger.info("="*60)

        readmissions = data['readmissions']

        if readmissions.empty:
            logger.warning("No readmission data available")
            return pd.DataFrame()

        # Filter to condition-specific measures
        condition_measures = readmissions[
            readmissions['measure_name'].notna()
        ].copy()

        if condition_measures.empty:
            logger.warning("No condition-specific measures found")
            return pd.DataFrame()

        # Get most recent year
        latest_year = condition_measures['year'].max()
        condition_latest = condition_measures[condition_measures['year'] == latest_year].copy()

        # Aggregate by condition/measure
        condition_agg = condition_latest.groupby('measure_name').agg({
            'ccn': 'nunique',
            'score_numeric': ['mean', 'median', 'std', 'min', 'max']
        }).reset_index()

        condition_agg.columns = [
            'condition_measure',
            'hospital_count',
            'mean_score',
            'median_score',
            'std_score',
            'min_score',
            'max_score'
        ]

        condition_agg['year'] = latest_year

        # Sort by mean score (descending - worse conditions first)
        condition_agg = condition_agg.sort_values('mean_score', ascending=False)

        # Log summary
        logger.info("Condition Metrics Summary:")
        logger.info(f"  Total conditions: {len(condition_agg)}")
        logger.info(f"  Year: {latest_year}")
        logger.info(f"\nTop 5 conditions by mean score:")
        for idx, row in condition_agg.head().iterrows():
            logger.info(f"    {row['condition_measure']}: {row['mean_score']:.3f}")

        # Save condition metrics
        output_file = self.features_dir / "condition_metrics.csv"
        condition_agg.to_csv(output_file, index=False)
        logger.info(f"Saved condition metrics to {output_file}")

        return condition_agg

    def analyze_all(self):
        """
        Run complete analytics workflow

        Returns:
            Dictionary of results
        """
        logger.info("="*60)
        logger.info("US HOSPITAL READMISSIONS & SPEND ANALYTICS")
        logger.info("ANALYTICS AGENT - Starting Analysis (Multi-State)")
        logger.info("="*60)

        # Load clean data
        data = self.load_clean_data()

        # Compute metrics
        results = {}

        results['hospital_metrics'] = self.compute_hospital_metrics(data)
        results['condition_metrics'] = self.compute_condition_metrics(data)

        # Compute stratifications
        results['hospital_condition_stratification'] = self.compute_hospital_condition_stratification(data)
        results['hospital_stratification'] = self.compute_hospital_aggregate_stratification(data)

        logger.info("="*60)
        logger.info("ANALYSIS COMPLETE")
        logger.info("="*60)

        for name, df in results.items():
            if df is not None and not df.empty:
                logger.info(f"✓ {name}: {len(df)} rows")
            else:
                logger.info(f"⚠ {name}: No data")

        return results


def main():
    """Main execution function"""
    logger.info("Starting Analytics Agent")

    # Initialize agent
    agent = AnalyticsAgent()

    # Run analytics
    results = agent.analyze_all()

    # Check if key outputs exist
    has_hospital = not results.get('hospital_metrics', pd.DataFrame()).empty
    has_stratification = not results.get('hospital_stratification', pd.DataFrame()).empty

    if has_hospital and has_stratification:
        logger.info("Analytics completed successfully")
        return 0
    else:
        logger.error("Analytics failed - missing key outputs")
        return 1


if __name__ == "__main__":
    sys.exit(main())
