# Instacart Power BI report

## Retail Overview

The project supplied one PBIX with enhanced PBIR embedded in its report package. The source has one 1920 × 1080 page and four native visuals. Its saved model diagram lists DIM_PRODUCT. The three projected catalog columns are PRODUCT_ID, DEPARTMENT_NAME and AISLE_ID. No standalone PBIP, Report directory or SemanticModel directory was supplied.

The Retail Overview update keeps the original visual IDs and semantic query bindings. It aligns the catalog KPIs, adds a visible page title and Department dropdown, and gives the department bar chart a descending product count layout. The KPI counts remain dynamic. The page uses DEPARTMENT_NAME because the original report exposes that field and the underlying warehouse keys could not be inspected.

## Open the working copy

1. In Power BI Desktop, open Instacart_Retail_Intelligence.pbix. Ensure Power BI Projects and enhanced PBIR are enabled if your Desktop version exposes those options.
2. Use Save As to save a Power BI Project (.pbip) in a new folder in this workspace. Confirm that the .Report folder contains definition/pages and that the .SemanticModel folder is present. Close Desktop.
3. From the workspace root, run the following command with the actual .Report path.

   ```powershell
   python powerbi/retail_overview.py --apply ".\JuryReport\Instacart_Retail_Intelligence.Report"
   ```

   The script compares the source visuals with the backup before writing. If Desktop upgraded or normalized the visuals while saving, the script will stop and name the changed file. Compare the definitions before applying the update.
4. Open the saved PBIP. Import powerbi/Instacart.theme.json from View > Themes > Browse for themes. Save the project.
5. Clear the Department filter. Run powerbi/validate_catalog.dax in DAX Query View. Check for 49,688 products, 21 departments, 134 aisles and zero blanks in the counted columns. Compare the ranked department totals to the chart. Select a department and verify the chart and all three cards respond, then clear the selection.
6. Inspect card number displays, text clipping, chart labels and filter behavior at Fit to page. Refresh the existing Snowflake source through Desktop if credentials are available and repeat the checks.

The original PBIX and its backup have identical SHA-256 hashes. The patch targets only report visual files and relies on Desktop to create the project with its original semantic model and connection intact.

## Remaining report work

| Page | Verified input and remaining work |
| --- | --- |
| Retail Overview | Customer and order totals, popular products, and purchasing behaviour need verified Snowflake sources. Use warehouse aggregates at the total, product, and customer-behaviour chart grains. Confirm the product key before joining the product aggregate to DIM_PRODUCT. Keep overall unique customer totals separate from product-level distinct-customer counts, which are non-additive. |
| Customer Segmentation | Use results/comparison/clustering_comparison.csv for four methods, results/kmeans/cluster_profile.csv for profiles and cluster counts, and results/comparison/kmeans_stability.csv for ARI. DBSCAN excludes 29.1% of customers as noise from the reported cluster validity metrics. Its scores consequently describe a different population. |
| Reorder Prediction | Use results/classification/validation_comparison.csv for model selection and results/classification/final_test_metrics.json for the independent XGBoost test and confusion matrix. The independent set has 6,504 positives out of 64,718 records, about 10.0%. Test recall is 46.6% at the stored threshold and average precision is 41.1%. |
| Market Basket Analysis | Use the two algorithm-specific itemset and rule CSV pairs, strong_association_rules.csv and both timing CSVs under results/market_basket. Both methods produced 400 itemsets and 305 rules in the comparison run. The benchmark mean was 0.2366 seconds for Apriori and 0.0399 seconds for FP-Growth. Recommendations should show the observed antecedent and consequent together with support, confidence and lift. |

## Files

- Instacart_Retail_Intelligence.original.pbix is the verified backup.
- powerbi/retail-overview contains six reviewable PBIR visual definitions.
- powerbi/retail_overview.py generates and applies the visual definitions.
- powerbi/Instacart.theme.json is the reusable theme.
- powerbi/validate_catalog.dax checks full catalog counts and chart output.

Validation here covers JSON parsing, existing query bindings, layout bounds, overlap, and applying the patch to a disposable copy of the embedded report definition. Power BI Desktop rendering, schema validation on open, Snowflake refresh, warehouse relationships and actual KPI values require the working Desktop project.
