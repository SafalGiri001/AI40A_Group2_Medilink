"""Insert or update the sample doctor and trauma center data."""

import argparse

from app.models.database import Database
from app.seed_sync import (
    SEED_DOCTORS,
    SEED_SPECIALTIES,
    SEED_TRAUMA_CENTERS,
    sync_seed_data,
)


def seed_database(reset=False):
    """Create any missing tables, then insert or update the sample data."""
    Database.create_tables()
    sync_seed_data(reset=reset)

    print(
        f"Synced {len(SEED_DOCTORS)} doctors, "
        f"{len(SEED_SPECIALTIES)} specialties and "
        f"{len(SEED_TRAUMA_CENTERS)} trauma centers."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete doctors, specialties and trauma centers that are not sample data.",
    )
    seed_database(reset=parser.parse_args().reset)


if __name__ == "__main__":
    main()
