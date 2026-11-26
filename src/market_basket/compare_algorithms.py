
from pathlib import Path
from time import perf_counter

import pandas as pd
from mlxtend.frequent_patterns import (
    apriori,
    fpgrowth,
    association_rules
)

ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "data" / "processed" / "market_basket"
OUTPUT = ROOT / "results" / "market_basket"
OUTPUT.mkdir(parents=True, exist_ok=True)

MIN_SUPPORT = 0.003
MIN_CONFIDENCE = 0.10
MIN_LIFT = 1.0


def itemset_key(items):
    return tuple(sorted(str(x) for x in items))


def format_products(items, lookup):
    return " + ".join(
        lookup.get(str(item), str(item))
        for item in sorted(items)
    )


def run_algorithm(name, algorithm, basket, lookup):
    print(f"\nRunning {name}...")

    start = perf_counter()

    frequent = algorithm(
        basket,
        min_support=MIN_SUPPORT,
        use_colnames=True
    )

    elapsed = perf_counter() - start

    if frequent.empty:
        rules = pd.DataFrame()
    else:
        rules = association_rules(
            frequent,
            metric="confidence",
            min_threshold=MIN_CONFIDENCE
        )

        rules = rules[
            rules["lift"] > MIN_LIFT
        ].copy()

    frequent["ITEMSET_KEY"] = frequent[
        "itemsets"
    ].apply(itemset_key)

    frequent["PRODUCT_NAMES"] = frequent[
        "itemsets"
    ].apply(lambda x: format_products(x, lookup))

    frequent_export = frequent[
        ["ITEMSET_KEY", "PRODUCT_NAMES", "support"]
    ].copy()

    frequent_export["ITEMSET_KEY"] = (
        frequent_export["ITEMSET_KEY"].astype(str)
    )

    frequent_export.to_csv(
        OUTPUT / f"{name}_itemsets.csv",
        index=False
    )

    if not rules.empty:
        rules["ANTECEDENTS"] = rules[
            "antecedents"
        ].apply(lambda x: format_products(x, lookup))

        rules["CONSEQUENTS"] = rules[
            "consequents"
        ].apply(lambda x: format_products(x, lookup))

        rules_export = rules[
            [
                "ANTECEDENTS",
                "CONSEQUENTS",
                "support",
                "confidence",
                "lift"
            ]
        ].sort_values(
            ["lift", "confidence"],
            ascending=False
        )

        rules_export.to_csv(
            OUTPUT / f"{name}_rules.csv",
            index=False
        )
    else:
        pd.DataFrame(
            columns=[
                "ANTECEDENTS",
                "CONSEQUENTS",
                "support",
                "confidence",
                "lift"
            ]
        ).to_csv(
            OUTPUT / f"{name}_rules.csv",
            index=False
        )

    print(f"Execution time: {elapsed:.4f} seconds")
    print(f"Frequent itemsets: {len(frequent)}")
    print(f"Association rules: {len(rules)}")

    return frequent, rules, elapsed


def main():
    basket = pd.read_pickle(
        DATA / "basket_matrix.pkl"
    )

    lookup_df = pd.read_csv(
        DATA / "product_lookup.csv",
        dtype={"PRODUCT_ID": str}
    )

    lookup = dict(
        zip(
            lookup_df["PRODUCT_ID"],
            lookup_df["PRODUCT_NAME"]
        )
    )

    print("Total baskets:", len(basket))
    print("Total products:", basket.shape[1])

    if basket.shape != (10000, 120):
        raise ValueError("Unexpected basket matrix shape")

    apriori_items, apriori_rules, apriori_time = (
        run_algorithm(
            "apriori", apriori, basket, lookup
        )
    )

    fp_items, fp_rules, fp_time = (
        run_algorithm(
            "fpgrowth", fpgrowth, basket, lookup
        )
    )

    # Validate both algorithms found the same
    # frequent itemsets with matching support.
    a = {
        itemset_key(row.itemsets): row.support
        for row in apriori_items.itertuples()
    }

    f = {
        itemset_key(row.itemsets): row.support
        for row in fp_items.itertuples()
    }

    same_itemsets = (
        a.keys() == f.keys()
        and all(
            abs(a[key] - f[key]) < 1e-10
            for key in a
        )
    )

    comparison = pd.DataFrame([
        {
            "algorithm": "Apriori",
            "execution_seconds": apriori_time,
            "frequent_itemsets": len(apriori_items),
            "association_rules": len(apriori_rules)
        },
        {
            "algorithm": "FP-Growth",
            "execution_seconds": fp_time,
            "frequent_itemsets": len(fp_items),
            "association_rules": len(fp_rules)
        }
    ])

    comparison.to_csv(
        OUTPUT / "algorithm_comparison.csv",
        index=False
    )

    print("\nALGORITHM COMPARISON")
    print(comparison.to_string(index=False))

    print(
        "\nFrequent itemsets match:",
        same_itemsets
    )

    if not same_itemsets:
        raise AssertionError(
            "Apriori and FP-Growth outputs differ"
        )

    print("\nResults saved to:", OUTPUT)


if __name__ == "__main__":
    main()
