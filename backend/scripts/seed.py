"""Load products from a JSON seed file into the database (insert or update by id).

Usage (from backend/):
    python -m scripts.seed                      # app/data/products.seed.json
    python -m scripts.seed path/to/products.json
"""

import sys
from pathlib import Path

from app.db import SessionLocal
from app.repository import SEED_PATH, load_seed, upsert_products


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else SEED_PATH
    products = load_seed(path)
    with SessionLocal() as session:
        count = upsert_products(session, products)
    print(f"Seeded {count} products from {path}")


if __name__ == "__main__":
    main()
