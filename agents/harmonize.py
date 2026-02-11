"""
Harmonization Agent - US Hospital Readmissions & Spend Analytics

Responsibilities:
- Normalize hospital identifiers (CCN)
- Align year formats
- Handle missing values explicitly
- Output clean, analysis-ready tables
- Never silently drop rows
- Log all assumptions and mappings
- Add state column for multi-state analysis
"""

import os
import sys
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import re

# Setup logging
log_dir = Path(__file__).parent.parent / "logs"
log_file = log_dir / f"harmonize_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class HarmonizationAgent:
    """Agent responsible for harmonizing and cleaning raw CMS datasets"""

    def __init__(self, base_dir=None):
        """Initialize the harmonization agent"""
        if base_dir is None:
            self.base_dir = Path(__file__).parent.parent
        else:
            self.base_dir = Path(base_dir)

        self.raw_dir = self.base_dir / "data_raw"
        self.clean_dir = self.base_dir / "data_clean"
        self.clean_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"Initialized HarmonizationAgent")
        logger.info(f"Raw data directory: {self.raw_dir}")
        logger.info(f"Clean data directory: {self.clean_dir}")

    def normalize_ccn(self, ccn):
        """
        Normalize hospital CCN (CMS Certification Number)

        Args:
            ccn: CCN value (may be string or numeric)

        Returns:
            Standardized 6-digit string CCN
        """
        if pd.isna(ccn):
            return None

        # Convert to string and remove any non-numeric characters
        ccn_str = str(ccn).strip()
        ccn_clean = re.sub(r'[^0-9]', '', ccn_str)

        # Pad to 6 digits
        if len(ccn_clean) > 0:
            return ccn_clean.zfill(6)
        else:
            return None

    def normalize_hospital_name(self, name):
        """
        Normalize hospital name for consistency

        Args:
            name: Hospital name

        Returns:
            Normalized name
        """
        if pd.isna(name):
            return None

        # Convert to uppercase and strip whitespace
        normalized = str(name).strip().upper()

        # Common standardizations
        replacements = {
            ' HOSP ': ' HOSPITAL ',
            ' MED CTR': ' MEDICAL CENTER',
            ' MED CENTER': ' MEDICAL CENTER',
            ' HLTH SYS': ' HEALTH SYSTEM',
            ' HLTH SYSTEM': ' HEALTH SYSTEM',
        }

        for old, new in replacements.items():
            normalized = normalized.replace(old, new)

        return normalized

    def filter_non_acute_hospitals(self, hospitals_df, dataset_name=""):
        """
        Filter out non-acute care hospitals

        Excludes:
        - Psychiatric
        - Critical Access Hospitals
        - VA (Veterans Administration)
        - DoD (Department of Defense)
        - Children's hospitals
        - Rural Emergency Hospitals

        Args:
            hospitals_df: DataFrame with hospital_type column
            dataset_name: Name of dataset for logging

        Returns:
            Filtered DataFrame with only acute care hospitals
        """
        if hospitals_df.empty or 'hospital_type' not in hospitals_df.columns:
            logger.warning(f"{dataset_name}: No hospital_type column, cannot filter")
            return hospitals_df

        # Define exclusion criteria
        exclude_types = [
            'Psychiatric',
            'Critical Access Hospitals',
            'Acute Care - Veterans Administration',
            'Acute Care - Department of Defense',
            'Childrens',
            'Rural Emergency Hospital'
        ]

        # Filter
        initial_count = len(hospitals_df)
        acute_df = hospitals_df[~hospitals_df['hospital_type'].isin(exclude_types)].copy()
        excluded_count = initial_count - len(acute_df)

        # Log exclusions by type
        if excluded_count > 0:
            logger.info(f"{dataset_name}: Excluded {excluded_count} non-acute hospitals:")
            excluded = hospitals_df[hospitals_df['hospital_type'].isin(exclude_types)]
            for htype, count in excluded['hospital_type'].value_counts().items():
                logger.info(f"  - {htype}: {count} hospitals")
        else:
            logger.info(f"{dataset_name}: No non-acute hospitals to exclude")

        logger.info(f"{dataset_name}: Retained {len(acute_df)} acute care hospitals")

        return acute_df

    def extract_year_from_date(self, date_str):
        """
        Extract year from various date formats

        Args:
            date_str: Date string in various formats

        Returns:
            Year as integer
        """
        if pd.isna(date_str):
            return None

        date_str = str(date_str).strip()

        # Try to extract 4-digit year
        year_match = re.search(r'(20\d{2})', date_str)
        if year_match:
            return int(year_match.group(1))

        # Try parsing as datetime
        try:
            date_obj = pd.to_datetime(date_str)
            return date_obj.year
        except:
            return None

    def harmonize_hospital_info(self):
        """
        Harmonize hospital general information dataset

        Returns:
            Clean DataFrame
        """
        logger.info("="*60)
        logger.info("Harmonizing Hospital General Information")
        logger.info("="*60)

        # Load raw data
        raw_file = self.raw_dir / "hospital_info" / "hospital_info.csv"

        if not raw_file.exists():
            logger.error(f"Raw file not found: {raw_file}")
            return None

        df = pd.read_csv(raw_file, dtype=str, low_memory=False)
        logger.info(f"Loaded {len(df)} rows from {raw_file}")
        logger.info(f"Columns: {list(df.columns)}")

        # Common column name variations for CCN
        ccn_columns = ['Facility ID', 'facility_id', 'Provider ID', 'provider_id',
                       'CCN', 'ccn', 'Hospital ID', 'hospital_id']
        ccn_col = None
        for col in ccn_columns:
            if col in df.columns:
                ccn_col = col
                break

        if ccn_col is None:
            logger.error("Could not find CCN/Hospital ID column")
            return None

        # Normalize CCN
        df['ccn'] = df[ccn_col].apply(self.normalize_ccn)
        logger.info(f"Normalized {df['ccn'].notna().sum()} CCNs")

        # Standardize hospital name - look for any column with 'name' in it
        name_col = next((col for col in df.columns
                        if 'name' in col.lower() and col.lower() != 'county/parish'), None)
        if name_col:
            df['hospital_name'] = df[name_col].apply(self.normalize_hospital_name)
            logger.info(f"Using hospital name column: {name_col}")
        else:
            logger.warning("Could not find hospital name column")
            df['hospital_name'] = None

        # Extract state information
        state_col = next((col for col in df.columns if col.lower() == 'state'), None)
        if state_col:
            df['state'] = df[state_col]
            logger.info(f"Found state column: {state_col}")
        else:
            logger.warning("No state column found")
            df['state'] = None

        # Select and rename relevant columns
        clean_df = pd.DataFrame({
            'ccn': df['ccn'],
            'hospital_name': df['hospital_name'],
            'state': df['state'],
            'city': df.get('City/Town', df.get('City', None)),
            'zip_code': df.get('ZIP Code', df.get('Zip Code', None)),
            'hospital_type': df.get('Hospital Type', None),
            'hospital_ownership': df.get('Hospital Ownership', None),
        })

        # Log missing values
        for col in clean_df.columns:
            missing = clean_df[col].isna().sum()
            if missing > 0:
                logger.warning(f"Column '{col}' has {missing} missing values ({missing/len(clean_df)*100:.1f}%)")

        # Remove rows with missing CCN (can't analyze without identifier)
        rows_before = len(clean_df)
        clean_df = clean_df[clean_df['ccn'].notna()].copy()
        rows_after = len(clean_df)

        if rows_before != rows_after:
            logger.warning(f"Dropped {rows_before - rows_after} rows with missing CCN")

        # Filter to acute care only
        clean_df = self.filter_non_acute_hospitals(clean_df, "Hospital Info")

        # Save clean data
        output_file = self.clean_dir / "hospitals.csv"
        clean_df.to_csv(output_file, index=False)
        logger.info(f"Saved {len(clean_df)} rows to {output_file}")

        return clean_df

    def harmonize_readmissions(self):
        """
        Harmonize readmissions dataset

        Returns:
            Clean DataFrame
        """
        logger.info("="*60)
        logger.info("Harmonizing Readmissions Data")
        logger.info("="*60)

        raw_file = self.raw_dir / "readmissions" / "readmissions.csv"

        if not raw_file.exists():
            logger.error(f"Raw file not found: {raw_file}")
            return None

        df = pd.read_csv(raw_file, dtype=str, low_memory=False)
        logger.info(f"Loaded {len(df)} rows from {raw_file}")

        # Find CCN column - look for ID specifically
        ccn_col = next((col for col in df.columns
                       if ('facility' in col.lower() and 'id' in col.lower())
                       or ('provider' in col.lower() and 'id' in col.lower())
                       or col.lower() == 'ccn'), None)
        if ccn_col:
            df['ccn'] = df[ccn_col].apply(self.normalize_ccn)
            logger.info(f"Using CCN column: {ccn_col}")
        else:
            logger.error("Could not find CCN column")
            return None

        # Extract year
        date_cols = [col for col in df.columns if 'date' in col.lower() or 'period' in col.lower() or 'year' in col.lower()]
        if date_cols:
            df['year'] = df[date_cols[0]].apply(self.extract_year_from_date)
            logger.info(f"Extracted year from column: {date_cols[0]}")
        else:
            logger.warning("Could not find date/year column")
            df['year'] = None

        # Find measure columns (ERR, readmission rate, etc.)
        measure_col = next((col for col in df.columns if 'measure' in col.lower()), None)
        score_col = next((col for col in df.columns if 'score' in col.lower() or 'rate' in col.lower()), None)

        # Extract state
        state_col = next((col for col in df.columns if col.lower() == 'state'), None)
        if state_col:
            df['state'] = df[state_col]
        else:
            logger.warning("No state column found in readmissions data")
            df['state'] = None

        clean_df = pd.DataFrame({
            'ccn': df['ccn'],
            'year': df['year'],
            'measure_name': df[measure_col] if measure_col else None,
            'measure_id': df.get('Measure ID', None),
            'score': df[score_col] if score_col else None,
            'denominator': df.get('Denominator', None),
            'state': df['state']
        })

        # Convert score to numeric
        clean_df['score_numeric'] = pd.to_numeric(clean_df['score'], errors='coerce')

        # Log statistics
        logger.info(f"Unique CCNs: {clean_df['ccn'].nunique()}")
        logger.info(f"Unique measures: {clean_df['measure_name'].nunique() if 'measure_name' in clean_df else 'N/A'}")
        logger.info(f"Years: {sorted(clean_df['year'].dropna().unique())}")

        # Remove rows without CCN
        rows_before = len(clean_df)
        clean_df = clean_df[clean_df['ccn'].notna()].copy()
        rows_after = len(clean_df)

        if rows_before != rows_after:
            logger.warning(f"Dropped {rows_before - rows_after} rows with missing CCN")

        # Filter to acute care hospitals only
        hospitals_file = self.clean_dir / "hospitals.csv"
        if hospitals_file.exists():
            hosp_types = pd.read_csv(hospitals_file, usecols=['ccn', 'hospital_type'], dtype={'ccn': str})
            clean_df = clean_df.merge(hosp_types, on='ccn', how='left')
            clean_df = self.filter_non_acute_hospitals(clean_df, "Readmissions")
            clean_df = clean_df.drop(columns=['hospital_type'])
        else:
            logger.warning("Cannot filter readmissions - hospitals.csv not found. Run harmonize_hospital_info() first.")

        # Save clean data
        output_file = self.clean_dir / "readmissions.csv"
        clean_df.to_csv(output_file, index=False)
        logger.info(f"Saved {len(clean_df)} rows to {output_file}")

        return clean_df

    def harmonize_payments(self):
        """
        Harmonize Medicare payments dataset

        Returns:
            Clean DataFrame
        """
        logger.info("="*60)
        logger.info("Harmonizing Payment Data")
        logger.info("="*60)

        raw_file = self.raw_dir / "payments" / "payments.csv"

        if not raw_file.exists():
            logger.error(f"Raw file not found: {raw_file}")
            return None

        df = pd.read_csv(raw_file, dtype=str, low_memory=False)
        logger.info(f"Loaded {len(df)} rows from {raw_file}")

        # Find CCN column - look for ID specifically
        ccn_col = next((col for col in df.columns
                       if ('facility' in col.lower() and 'id' in col.lower())
                       or ('provider' in col.lower() and 'id' in col.lower())
                       or col.lower() == 'ccn'), None)
        if ccn_col:
            df['ccn'] = df[ccn_col].apply(self.normalize_ccn)
            logger.info(f"Using CCN column: {ccn_col}")
        else:
            logger.error("Could not find CCN column")
            return None

        # Extract year from date columns
        date_cols = [col for col in df.columns if 'date' in col.lower()]
        if date_cols:
            df['year'] = df[date_cols[0]].apply(self.extract_year_from_date)
            logger.info(f"Extracted year from: {date_cols[0]}")
        else:
            logger.warning("No date column found")
            df['year'] = None

        # This dataset has spending per episode, not traditional payment data
        # Find spending columns
        spending_cols = [col for col in df.columns if 'spndg' in col.lower() or 'spend' in col.lower()]
        period_col = next((col for col in df.columns if 'period' in col.lower()), None)
        claim_type_col = next((col for col in df.columns if 'claim' in col.lower() or 'type' in col.lower()), None)

        logger.info(f"Found {len(spending_cols)} spending columns")
        if period_col:
            logger.info(f"Period column: {period_col}")
        if claim_type_col:
            logger.info(f"Claim type column: {claim_type_col}")

        # For this dataset, we'll use "Avg Spndg Per EP Hospital" as the primary metric
        spending_hospital = next((col for col in df.columns if 'hospital' in col.lower() and 'spndg' in col.lower()), None)

        # Extract state
        state_col = next((col for col in df.columns if col.lower() == 'state'), None)
        if state_col:
            df['state'] = df[state_col]
        else:
            logger.warning("No state column found in payments data")
            df['state'] = None

        clean_df = pd.DataFrame({
            'ccn': df['ccn'],
            'year': df['year'],
            'period': df[period_col] if period_col else None,
            'claim_type': df[claim_type_col] if claim_type_col else None,
            'avg_spending_per_episode': df[spending_hospital] if spending_hospital else None,
            'percent_of_spending': df.get('Percent of Spndg Hospital', None),
            'state': df['state']
        })

        # Convert numeric columns
        if 'avg_spending_per_episode' in clean_df.columns:
            clean_df['avg_spending_numeric'] = pd.to_numeric(clean_df['avg_spending_per_episode'], errors='coerce')

        # Clean percent column (remove % sign and convert)
        if 'percent_of_spending' in clean_df.columns:
            clean_df['percent_numeric'] = clean_df['percent_of_spending'].str.replace('%', '').astype(float, errors='ignore')

        logger.info(f"Unique CCNs: {clean_df['ccn'].nunique()}")
        logger.info(f"Years: {sorted(clean_df['year'].dropna().unique())}")

        # Remove rows without CCN
        rows_before = len(clean_df)
        clean_df = clean_df[clean_df['ccn'].notna()].copy()
        rows_after = len(clean_df)

        if rows_before != rows_after:
            logger.warning(f"Dropped {rows_before - rows_after} rows with missing CCN")

        # Filter to acute care hospitals only
        hospitals_file = self.clean_dir / "hospitals.csv"
        if hospitals_file.exists():
            hosp_types = pd.read_csv(hospitals_file, usecols=['ccn', 'hospital_type'], dtype={'ccn': str})
            clean_df = clean_df.merge(hosp_types, on='ccn', how='left')
            clean_df = self.filter_non_acute_hospitals(clean_df, "Payments")
            clean_df = clean_df.drop(columns=['hospital_type'])
        else:
            logger.warning("Cannot filter payments - hospitals.csv not found. Run harmonize_hospital_info() first.")

        # Save clean data
        output_file = self.clean_dir / "payments.csv"
        clean_df.to_csv(output_file, index=False)
        logger.info(f"Saved {len(clean_df)} rows to {output_file}")

        return clean_df

    def harmonize_hcahps(self):
        """
        Harmonize HCAHPS (patient experience) dataset

        Returns:
            Clean DataFrame
        """
        logger.info("="*60)
        logger.info("Harmonizing HCAHPS Data")
        logger.info("="*60)

        raw_file = self.raw_dir / "hcahps" / "hcahps.csv"

        if not raw_file.exists():
            logger.error(f"Raw file not found: {raw_file}")
            return None

        df = pd.read_csv(raw_file, dtype=str, low_memory=False)
        logger.info(f"Loaded {len(df)} rows from {raw_file}")

        # Find CCN
        ccn_col = next((col for col in df.columns if 'facility' in col.lower() or 'provider' in col.lower()), None)
        if ccn_col:
            df['ccn'] = df[ccn_col].apply(self.normalize_ccn)
        else:
            logger.error("Could not find CCN column")
            return None

        # Find measure information
        measure_col = next((col for col in df.columns if 'hcahps' in col.lower() and 'question' in col.lower()), None)
        answer_col = next((col for col in df.columns if 'answer' in col.lower() or 'response' in col.lower()), None)
        score_col = next((col for col in df.columns if 'percent' in col.lower() or 'score' in col.lower()), None)

        # Extract state
        state_col = next((col for col in df.columns if col.lower() == 'state'), None)
        if state_col:
            df['state'] = df[state_col]
        else:
            logger.warning("No state column found in HCAHPS data")
            df['state'] = None

        clean_df = pd.DataFrame({
            'ccn': df['ccn'],
            'measure': df[measure_col] if measure_col else None,
            'measure_id': df.get('HCAHPS Measure ID', None),
            'answer': df[answer_col] if answer_col else None,
            'score': df[score_col] if score_col else None,
            'state': df['state']
        })

        # Convert score to numeric
        clean_df['score_numeric'] = pd.to_numeric(clean_df['score'], errors='coerce')

        logger.info(f"Unique CCNs: {clean_df['ccn'].nunique()}")
        logger.info(f"Unique measures: {clean_df['measure'].nunique() if 'measure' in clean_df else 'N/A'}")

        # Remove rows without CCN
        rows_before = len(clean_df)
        clean_df = clean_df[clean_df['ccn'].notna()].copy()
        rows_after = len(clean_df)

        if rows_before != rows_after:
            logger.warning(f"Dropped {rows_before - rows_after} rows with missing CCN")

        # Save clean data
        output_file = self.clean_dir / "hcahps.csv"
        clean_df.to_csv(output_file, index=False)
        logger.info(f"Saved {len(clean_df)} rows to {output_file}")

        return clean_df

    def harmonize_all(self):
        """
        Harmonize all datasets

        Returns:
            Dictionary of cleaned DataFrames
        """
        logger.info("="*60)
        logger.info("US HOSPITAL READMISSIONS & SPEND ANALYTICS")
        logger.info("HARMONIZATION AGENT - Starting Full Harmonization (Multi-State)")
        logger.info("="*60)

        results = {}

        # Harmonize each dataset
        results['hospitals'] = self.harmonize_hospital_info()
        results['readmissions'] = self.harmonize_readmissions()
        results['payments'] = self.harmonize_payments()
        results['hcahps'] = self.harmonize_hcahps()

        logger.info("="*60)
        logger.info("HARMONIZATION COMPLETE")
        logger.info("="*60)

        for name, df in results.items():
            if df is not None:
                logger.info(f"✓ {name}: {len(df)} rows")
            else:
                logger.info(f"✗ {name}: FAILED")

        return results


def main():
    """Main execution function"""
    logger.info("Starting Harmonization Agent")

    # Initialize agent
    agent = HarmonizationAgent()

    # Harmonize all datasets
    results = agent.harmonize_all()

    # Check if all succeeded
    all_success = all(df is not None for df in results.values())

    if all_success:
        logger.info("All datasets harmonized successfully")
        return 0
    else:
        logger.error("Some datasets failed to harmonize")
        return 1


if __name__ == "__main__":
    sys.exit(main())
