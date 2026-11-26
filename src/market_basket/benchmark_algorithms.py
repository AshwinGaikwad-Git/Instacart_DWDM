
from pathlib import Path
from time import perf_counter

import pandas as pd
import matplotlib.pyplot as plt
from mlxtend.frequent_patterns import apriori, fpgrowth

ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "data" / "processed" / "market_basket"
OUTPUT = ROOT / "results" / "market_basket"

OUTPUT.mkdir(parents=True, exist_ok=True)

MIN_SUPPORT = 0.003
RUNS = 10


def benchmark(name, algorithm, basket):
    # Warm-up execution
    algorithm(
        basket,
        min_support=MIN_SUPPORT,
        use_colnames=True
    )

    times = []
    itemset_counts = []

    for run in range(RUNS):
        start = perf_counter()

        frequent = algorithm(
            basket,
            min_support=MIN_SUPPORT,
            use_colnames=True
        )

        elapsed = perf_counter() - start

        times.append(elapsed)
        itemset_counts.append(len(frequent))

        print(
            f"{name} | Run {run + 1}: "
            f"{elapsed:.4f} seconds"
        )

    if len(set(itemset_counts)) != 1:
        raise ValueError(
            f"Inconsistent itemset counts for {name}"
        )

    return {
        "Algorithm": name,
        "Mean_Seconds": sum(times) / len(times),
        "Median_Seconds": pd.Series(times).median(),
        "Min_Seconds": min(times),
        "Max_Seconds": max(times),
        "Frequent_Itemsets": itemset_counts[0]
    }


def main():
    basket = pd.read_pickle(
        DATA / "basket_matrix.pkl"
    )

    if basket.shape != (10000, 120):
        raise ValueError("Unexpected basket matrix")

    results = [
        benchmark("Apriori", apriori, basket),
        benchmark("FP-Growth", fpgrowth, basket)
    ]

    comparison = pd.DataFrame(results)

    comparison.to_csv(
        OUTPUT / "benchmark_results.csv",
        index=False
    )

    print("\nFINAL BENCHMARK COMPARISON")
    print(comparison.round(4).to_string(index=False))

    apriori_mean = comparison.loc[
        comparison["Algorithm"] == "Apriori",
        "Mean_Seconds"
    ].iloc[0]

    fp_mean = comparison.loc[
        comparison["Algorithm"] == "FP-Growth",
        "Mean_Seconds"
    ].iloc[0]

    print(
        f"\nFP-Growth speedup: "
        f"{apriori_mean / fp_mean:.2f}x"
    )

    plt.figure(figsize=(8, 5))

    plt.bar(
        comparison["Algorithm"],
        comparison["Mean_Seconds"]
    )

    plt.ylabel("Mean execution time (seconds)")
    plt.title("Apriori vs FP-Growth Benchmark")
    plt.tight_layout()

    plt.savefig(
        OUTPUT / "benchmark_comparison.png",
        dpi=180
    )
    plt.close()

    print("\nBenchmark completed successfully.")


if __name__ == "__main__":
    main()
