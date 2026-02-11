"""
Setup script to create the project directory structure
"""
import os
import sys

def create_directory_structure():
    """Create all required directories for the project"""

    # Get the directory where this script is located
    base_dir = os.path.dirname(os.path.abspath(__file__))

    # Define directory structure
    directories = [
        'data_raw',
        'data_raw/readmissions',
        'data_raw/payments',
        'data_raw/hospital_info',
        'data_raw/hcahps',
        'data_clean',
        'data_features',
        'agents',
        'dashboard',
        'logs'
    ]

    print(f"Creating directory structure in: {base_dir}")
    print("-" * 60)

    for directory in directories:
        dir_path = os.path.join(base_dir, directory)
        try:
            os.makedirs(dir_path, exist_ok=True)
            print(f"✓ Created: {directory}")
        except Exception as e:
            print(f"✗ Failed to create {directory}: {e}")
            return False

    print("-" * 60)
    print("Directory structure created successfully!")
    return True

if __name__ == "__main__":
    success = create_directory_structure()
    sys.exit(0 if success else 1)
