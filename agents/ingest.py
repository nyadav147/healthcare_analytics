"""
Ingestion Agent - US Hospital Readmissions & Spend Analytics

Responsibilities:
- Locate latest available CMS datasets
- Download raw files
- Filter to target states (East/West Coast: CA, WA, OR, NY, MA, CT, RI, NH, VT, ME, FL)
- Save data in data_raw/
- Preserve original column names
- Log data source, year, and row counts
"""

import os
import sys
import logging
import pandas as pd
import requests
from pathlib import Path
from datetime import datetime
from io import StringIO

# Setup logging
log_dir = Path(__file__).parent.parent / "logs"
log_dir.mkdir(parents=True, exist_ok=True)

# Try to setup file logging, fallback to console only if it fails
handlers = [logging.StreamHandler(sys.stdout)]
try:
    log_file = log_dir / f"ingest_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    # Force the parent directory to exist
    log_file.parent.mkdir(parents=True, exist_ok=True)
    handlers.insert(0, logging.FileHandler(log_file))
except Exception as e:
    print(f"Warning: Could not create log file: {e}. Logging to console only.")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=handlers
)
logger = logging.getLogger(__name__)

# Target states for analysis (East/West Coast)
# Starting with 11 states to keep dataset manageable while covering major population centers
TARGET_STATES = [
    'CA',  # California (West Coast)
    'WA',  # Washington (West Coast)
    'OR',  # Oregon (West Coast)
    'NY',  # New York (East Coast)
    'MA',  # Massachusetts (East Coast)
    'CT',  # Connecticut (East Coast)
    'RI',  # Rhode Island (East Coast)
    'NH',  # New Hampshire (East Coast)
    'VT',  # Vermont (East Coast)
    'ME',  # Maine (East Coast)
    'FL'   # Florida (East Coast)
]

# CMS Data Sources with direct CSV download links
# These use the data.cms.gov CSV export functionality
CMS_DATA_SOURCES = {
    'readmissions': {
        'dataset_id': '9n3s-kdb3',
        'description': 'Hospital Readmissions Reduction Program',
        'output_dir': 'data_raw/readmissions',
        'state_column': 'State',
        'use_csv': True
    },
    'hospital_info': {
        'dataset_id': 'xubh-q36u',
        'description': 'Hospital General Information',
        'output_dir': 'data_raw/hospital_info',
        'state_column': 'State',
        'use_csv': True
    },
    'payments': {
        'dataset_id': 'nrth-mfg3',
        'description': 'Medicare Inpatient Hospitals - by Provider and Service',
        'output_dir': 'data_raw/payments',
        'state_column': 'State',
        'use_csv': True
    },
    'hcahps': {
        'dataset_id': 'dgck-syfz',
        'description': 'HCAHPS - Hospital Consumer Assessment',
        'output_dir': 'data_raw/hcahps',
        'state_column': 'State',
        'use_csv': True
    }
}


class IngestionAgent:
    """Agent responsible for ingesting CMS public datasets"""

    def __init__(self, base_dir=None):
        """Initialize the ingestion agent"""
        if base_dir is None:
            self.base_dir = Path(__file__).parent.parent
        else:
            self.base_dir = Path(base_dir)

        logger.info(f"Initialized IngestionAgent with base directory: {self.base_dir}")

    def get_csv_download_url(self, dataset_id):
        """
        Get the CSV download URL for a CMS dataset

        Args:
            dataset_id: CMS dataset identifier

        Returns:
            CSV download URL
        """
        # CMS datasets can be downloaded directly via this URL pattern
        return f"https://data.cms.gov/provider-data/api/1/datastore/query/{dataset_id}/0/download?format=csv"

    def download_cms_csv(self, dataset_key):
        """
        Download complete dataset as CSV from CMS

        Args:
            dataset_key: Key identifying the dataset in CMS_DATA_SOURCES

        Returns:
            DataFrame with the downloaded data
        """
        source = CMS_DATA_SOURCES[dataset_key]
        dataset_id = source['dataset_id']
        csv_url = self.get_csv_download_url(dataset_id)

        logger.info(f"Downloading {dataset_key} from CMS (dataset ID: {dataset_id})")
        logger.info(f"URL: {csv_url}")

        try:
            response = requests.get(csv_url, timeout=300, stream=True)
            response.raise_for_status()

            # Read CSV directly from response
            df = pd.read_csv(StringIO(response.text), low_memory=False)

            logger.info(f"Downloaded {len(df)} records for {dataset_key}")
            logger.info(f"Columns: {len(df.columns)}")

            return df

        except requests.exceptions.RequestException as e:
            logger.error(f"Error downloading {dataset_key}: {e}")
            return pd.DataFrame()
        except Exception as e:
            logger.error(f"Error parsing CSV for {dataset_key}: {e}")
            return pd.DataFrame()

    def download_dataset_full(self, dataset_key, max_records=None):
        """
        Download complete dataset

        Args:
            dataset_key: Key identifying the dataset
            max_records: Maximum records to download (None for all)

        Returns:
            Complete DataFrame
        """
        logger.info(f"Starting full download for {dataset_key}")

        # Download complete CSV file
        df = self.download_cms_csv(dataset_key)

        if df.empty:
            logger.warning(f"No data downloaded for {dataset_key}")
            return pd.DataFrame()

        # Limit records if specified
        if max_records and len(df) > max_records:
            logger.info(f"Limiting to {max_records} records (downloaded {len(df)})")
            df = df.head(max_records)

        logger.info(f"Total records for {dataset_key}: {len(df)}")
        return df

    def filter_target_states(self, df, state_column):
        """
        Filter dataframe to target states (East/West Coast)

        Args:
            df: Input DataFrame
            state_column: Name of the state column

        Returns:
            Filtered DataFrame
        """
        if state_column not in df.columns:
            logger.warning(f"State column '{state_column}' not found in dataframe")
            return df

        initial_count = len(df)

        # Filter to target states
        filtered_df = df[df[state_column].isin(TARGET_STATES)].copy()
        final_count = len(filtered_df)

        if final_count > 0:
            # Log state breakdown
            state_counts = filtered_df[state_column].value_counts().sort_index()
            logger.info(f"Filtered to {len(TARGET_STATES)} target states: {initial_count} -> {final_count} rows ({final_count/initial_count*100:.1f}%)")
            logger.info(f"Records by state: {dict(state_counts)}")
        else:
            logger.warning(f"No records found for target states")

        return filtered_df

    def save_raw_data(self, df, dataset_key, year=None):
        """
        Save raw data to CSV file

        Args:
            df: DataFrame to save
            dataset_key: Dataset identifier
            year: Optional year suffix for filename
        """
        source = CMS_DATA_SOURCES[dataset_key]
        output_dir = self.base_dir / source['output_dir']

        if year:
            filename = f"{dataset_key}_{year}.csv"
        else:
            filename = f"{dataset_key}.csv"

        output_path = output_dir / filename

        try:
            # Try to create directory first
            output_dir.mkdir(parents=True, exist_ok=True)
            # Convert to CSV string first
            csv_string = df.to_csv(index=False)
            # Write using pathlib's write_text which may handle OneDrive better
            output_path.write_text(csv_string, encoding='utf-8')
            logger.info(f"Saved {len(df)} rows to {output_path}")
        except Exception as e:
            logger.error(f"Failed to save file using write_text: {e}")
            # Fallback: try standard pandas to_csv
            try:
                df.to_csv(str(output_path), index=False)
                logger.info(f"Saved {len(df)} rows to {output_path} (fallback method)")
            except Exception as e2:
                logger.error(f"All save methods failed: {e2}")
                raise

    def ingest_dataset(self, dataset_key, max_records=None):
        """
        Complete ingestion workflow for a dataset

        Args:
            dataset_key: Dataset to ingest
            max_records: Optional limit on records

        Returns:
            Boolean indicating success
        """
        logger.info("="*60)
        logger.info(f"Starting ingestion for: {dataset_key}")
        logger.info(f"Description: {CMS_DATA_SOURCES[dataset_key]['description']}")
        logger.info("="*60)

        try:
            # Download data
            df = self.download_dataset_full(dataset_key, max_records)

            if df.empty:
                logger.warning(f"No data downloaded for {dataset_key}")
                return False

            logger.info(f"Downloaded {len(df)} total records")
            logger.info(f"Columns: {list(df.columns)}")

            # Filter to target states
            source = CMS_DATA_SOURCES[dataset_key]
            filtered_df = self.filter_target_states(df, source['state_column'])

            if filtered_df.empty:
                logger.warning(f"No records found for target states in {dataset_key}")
                return False

            # Save raw data
            self.save_raw_data(filtered_df, dataset_key)

            logger.info(f"✓ Successfully ingested {dataset_key}")
            return True

        except Exception as e:
            logger.error(f"Error ingesting {dataset_key}: {e}", exc_info=True)
            return False

    def ingest_all(self, max_records_per_dataset=None):
        """
        Ingest all datasets

        Args:
            max_records_per_dataset: Optional limit per dataset
        """
        logger.info("="*60)
        logger.info("US HOSPITAL READMISSIONS & SPEND ANALYTICS")
        logger.info(f"INGESTION AGENT - Starting Full Ingestion ({len(TARGET_STATES)} states)")
        logger.info(f"Target states: {', '.join(TARGET_STATES)}")
        logger.info("="*60)

        results = {}

        for dataset_key in CMS_DATA_SOURCES.keys():
            success = self.ingest_dataset(dataset_key, max_records_per_dataset)
            results[dataset_key] = success

        logger.info("="*60)
        logger.info("INGESTION COMPLETE")
        logger.info("="*60)

        for dataset_key, success in results.items():
            status = "✓ SUCCESS" if success else "✗ FAILED"
            logger.info(f"{status}: {dataset_key}")

        return results


def main():
    """Main execution function"""
    logger.info("Starting Ingestion Agent")

    # Initialize agent
    agent = IngestionAgent()

    # Ingest all datasets
    # Note: Set max_records_per_dataset to a smaller number for testing
    results = agent.ingest_all(max_records_per_dataset=None)

    # Check if all succeeded
    all_success = all(results.values())

    if all_success:
        logger.info("All datasets ingested successfully")
        return 0
    else:
        logger.error("Some datasets failed to ingest")
        return 1


if __name__ == "__main__":
    sys.exit(main())
