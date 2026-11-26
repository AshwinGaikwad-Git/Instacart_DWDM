# Instacart Data Warehouse Architecture

Database: **INSTACART_JURY_DW**
Verification: **live read only**

## Data flow

Instacart CSVs → Snowflake RAW → Snowflake DW → ANALYTICS → Python and Power BI.
This is the project flow. Deployed lineage between schemas has not been established. The PBIP directly imports DW.DIM_PRODUCT; the Python jobs read analytical CSV exports.

## Schemas and visible objects

- **RAW** — visible. AISLES (BASE TABLE), DEPARTMENTS (BASE TABLE), ORDERS (BASE TABLE), ORDER_PRODUCTS_PRIOR (BASE TABLE), ORDER_PRODUCTS_TRAIN (BASE TABLE), PRODUCTS (BASE TABLE)
- **DW** — visible. DIM_CUSTOMER (BASE TABLE), DIM_ORDER (BASE TABLE), DIM_PRODUCT (BASE TABLE), FACT_ORDER_ITEMS (BASE TABLE)
- **ANALYTICS** — visible. CLASSIFICATION_READY (VIEW), CLASSIFICATION_SAMPLE (BASE TABLE), CUSTOMER_BEHAVIOR_FEATURES (BASE TABLE), CUSTOMER_CLUSTERING_SAMPLE (BASE TABLE), CUSTOMER_DATA_SPLITS (BASE TABLE), MARKET_BASKET_EXPORT (BASE TABLE), MARKET_BASKET_SAMPLE (BASE TABLE), REORDER_CANDIDATES (BASE TABLE), REORDER_FEATURES (BASE TABLE), REORDER_LABELS (BASE TABLE), TRAIN_PRODUCT_HISTORY (BASE TABLE)

## DW metadata

### FACT_ORDER_ITEMS

Status: verified. Exact rows: 33,819,106.

| Column | Snowflake type | Nullable |
|---|---|---|
| ORDER_ID | NUMBER(10,0) | YES |
| PRODUCT_ID | NUMBER(10,0) | YES |
| ADD_TO_CART_ORDER | NUMBER(10,0) | YES |
| REORDERED | NUMBER(1,0) | YES |
| DATA_SOURCE | TEXT(5) | YES |

- Declared primary key: none visible
- Declared foreign keys: none visible

### DIM_CUSTOMER

Status: verified. Exact rows: 206,209.

| Column | Snowflake type | Nullable |
|---|---|---|
| USER_ID | NUMBER(10,0) | YES |

- Declared primary key: none visible
- Declared foreign keys: none visible

### DIM_ORDER

Status: verified. Exact rows: 3,421,083.

| Column | Snowflake type | Nullable |
|---|---|---|
| ORDER_ID | NUMBER(10,0) | YES |
| USER_ID | NUMBER(10,0) | YES |
| EVAL_SET | TEXT(20) | YES |
| ORDER_NUMBER | NUMBER(10,0) | YES |
| ORDER_DOW | NUMBER(10,0) | YES |
| ORDER_HOUR_OF_DAY | NUMBER(10,0) | YES |
| DAYS_SINCE_PRIOR_ORDER | FLOAT | YES |

- Declared primary key: none visible
- Declared foreign keys: none visible

### DIM_PRODUCT

Status: verified. Exact rows: 49,688.

| Column | Snowflake type | Nullable |
|---|---|---|
| PRODUCT_ID | NUMBER(10,0) | YES |
| PRODUCT_NAME | TEXT(255) | YES |
| AISLE_ID | NUMBER(10,0) | YES |
| AISLE_NAME | TEXT(255) | YES |
| DEPARTMENT_ID | NUMBER(10,0) | YES |
| DEPARTMENT_NAME | TEXT(255) | YES |

- Declared primary key: none visible
- Declared foreign keys: none visible

## Grain and relationships

One row per (ORDER_ID, PRODUCT_ID), verified by data uniqueness and null checks.
Snowflaked dimensional schema. The fact reaches customers through the order dimension.

- FACT_ORDER_ITEMS.ORDER_ID → DW.DIM_ORDER.ORDER_ID (data-validated logical join).
- FACT_ORDER_ITEMS.PRODUCT_ID → DW.DIM_PRODUCT.PRODUCT_ID (data-validated logical join).
- DIM_ORDER.USER_ID → DW.DIM_CUSTOMER.USER_ID (data-validated logical join).

### Order-to-customer join check

User-provided Snowflake verification. Customer rows: 206,209; non-null customer IDs: 206,209; distinct customer IDs: 206,209. Order rows: 3,421,083; non-null order USER_ID values: 3,421,083; unmatched non-null orders: 0.
The logical join passed the uniqueness and coverage checks. There were zero null customer IDs. This join is a data-validated relationship and has no declared foreign-key constraint.
Base metadata and exact row counts were collected at 2026-11-22T19:58:15.589248+00:00.

## Local Power BI mapping

PRODUCT_ID (double), PRODUCT_NAME (string), AISLE_ID (double), AISLE_NAME (string), DEPARTMENT_ID (double), DEPARTMENT_NAME (string)

These are local model types. Snowflake data types and constraints require live metadata.

## Verification limits

- ACCOUNTADMIN has broad account privileges. This collector runs only SELECT, SHOW and DESCRIBE.
- No project SQL scripts found; inferred joins were checked against data where possible.
- No standalone SQL scripts were found in the workspace.
