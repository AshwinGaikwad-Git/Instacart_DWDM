
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "data" / "market_basket_sample.csv"
OUTPUT = ROOT / "data" / "processed" / "market_basket"


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(INPUT)

    required = {"ORDER_ID", "PRODUCT_ID", "PRODUCT_NAME"}
    missing = required - set(df.columns)

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    total_baskets = df["ORDER_ID"].nunique()

    if total_baskets != 10000:
        raise ValueError(
            f"Expected 10,000 baskets, found {total_baskets}"
        )

    # Remove duplicates while preserving the
    # complete set of order identifiers.
    items = df.dropna(subset=["PRODUCT_ID"]).copy()

    items = items.drop_duplicates(
        subset=["ORDER_ID", "PRODUCT_ID"]
    )

    # Use product IDs to avoid ambiguity from
    # duplicate or similar product names.
    items["PRODUCT_ID"] = (
        items["PRODUCT_ID"].astype(int).astype(str)
    )

    basket = pd.crosstab(
        items["ORDER_ID"],
        items["PRODUCT_ID"]
    ).gt(0)

    # Restore baskets that have no selected products.
    all_orders = pd.Index(
        sorted(df["ORDER_ID"].unique()),
        name="ORDER_ID"
    )

    basket = basket.reindex(
        all_orders,
        fill_value=False
    )

    if basket.shape[0] != 10000:
        raise ValueError("Basket count mismatch")

    if basket.shape[1] != 120:
        raise ValueError("Product count mismatch")

    basket.to_pickle(
        OUTPUT / "basket_matrix.pkl"
    )

    product_lookup = (
        items[["PRODUCT_ID", "PRODUCT_NAME"]]
        .drop_duplicates(subset=["PRODUCT_ID"])
        .sort_values("PRODUCT_ID")
    )

    product_lookup.to_csv(
        OUTPUT / "product_lookup.csv",
        index=False
    )

    print("Market Basket Preprocessing Complete")
    print("Total baskets:", basket.shape[0])
    print("Total products:", basket.shape[1])
    print(
        "Empty baskets:",
        int((basket.sum(axis=1) == 0).sum())
    )
    print("Output:", OUTPUT)


if __name__ == "__main__":
    main()
