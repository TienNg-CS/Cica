"""Load products from a JSON seed file into the database.

The seed file is the source of truth for the catalog: products in it are inserted or updated by
id, and catalog products that are no longer in it (removed or renamed) are deleted, so the app
never shows or scores a product the team took out. Customers' own products are not affected.

Usage (from backend/):
    python -m scripts.seed                          # app/data/products.seed.json
    python -m scripts.seed path/to/products.json
    python -m scripts.seed --keep-missing           # only insert/update, delete nothing
"""

import sys
from pathlib import Path

from app.db import SessionLocal
from app.repository import SEED_PATH, load_seed, prune_products, upsert_products


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    keep_missing = "--keep-missing" in sys.argv[1:]
    path = Path(args[0]) if args else SEED_PATH
    products = load_seed(path)
    with SessionLocal() as session:
        count = upsert_products(session, products)
        removed = [] if keep_missing else prune_products(session, {p.id for p in products})
    print(f"Seeded {count} products from {path}")
    if removed:
        print(f"Removed {len(removed)} products no longer in the seed file:")
        for pid in removed:
            print(f"  - {pid}")


if __name__ == "__main__":
    main()
