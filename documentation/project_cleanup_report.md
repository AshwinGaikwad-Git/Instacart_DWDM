# Instacart DWDM project cleanup report

Cleanup completed for the approved archive and Python bytecode lists. The preferred sibling archive location was blocked by workspace permissions. A durable dated archive was created inside the workspace. Its manifest records original paths, sizes and SHA-256 hashes. Each archived copy was verified before and after removing the source copy.

## Changes and size

- Archived 9 files totaling 18,152,443 bytes (17.31 MiB) in [_archive/20261123_032359_125235](../_archive/20261123_032359_125235/manifest.json).
- Removed 5,471 approved bytecode files totaling 128,256,989 bytes (122.32 MiB). Confirmed each cache had a corresponding Python source file. Python can recreate these caches.
- Confirmed all 9,394 audited KEEP and REVIEW MANUALLY paths still exist with their original sizes.
- Active project before cleanup: 14,874 files and 657,646,685 bytes (627.18 MiB).
- Active project after cleanup: 9,394 files and 511,237,253 bytes (487.55 MiB).
- Whole workspace after cleanup: 9,404 files and 529,392,528 bytes (504.87 MiB), including archived files and manifest. Net workspace reduction: 128,254,157 bytes (122.31 MiB).
- Comparisons exclude the audit and this report. Sizes are logical file sizes.

## Validation

- Compiled all 24 project Python files in memory and imported six modules without running their entry points: src.market_basket, apriori_model, fpgrowth_model, prepare_baskets, documentation.verify_snowflake_warehouse and powerbi.retail_overview. Other modules were syntax-checked only. Some can access Snowflake or write results during import.
- Imported joblib, matplotlib.pyplot, mlxtend.frequent_patterns, numpy, pandas, scipy.sparse, sklearn.cluster, snowflake.connector and xgboost in the local environment with bytecode writes disabled.
- Confirmed the sample datasets, processed training, clustering and basket artifacts, and final classification, comparison and benchmark outputs exist at the expected paths.
- Instacart_Retail_Intelligence.pbip passed parsing for 17 JSON files, 1 declared page and 1 table reference.
- powerbi/RetailOverview/Instacart_Retail_Intelligence.pbip passed parsing for 65 JSON files, 4 declared pages and 10 table references.
- Power BI Desktop and Snowflake were not run.
- No Streamlit source or dependency declaration was found in this workspace, so there was no Streamlit runtime to validate.
- The existing Markdown contains no relative Markdown or HTML link targets. All 11 file references found in prose or code resolved to local files. All 43 internal package relationships in the final PowerPoint resolved.
- Verified the final PPTX ZIP integrity and the PDF headers of the final presentation preview and project report.
- Git status is unavailable because this workspace is not a Git repository.
