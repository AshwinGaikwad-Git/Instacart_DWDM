# Retail Customer Purchase Behaviour Analysis Using Instacart Dataset

*B.Tech Data Warehousing and Data Mining Project Report*

## 1. Project Introduction

The Instacart Online Grocery Shopping Dataset contains anonymized order histories from an online grocery service. This project used samples from the dataset to understand how customers shop, predict which previously purchased products they might reorder, and identify products that are often bought together. The results were organized into four Power BI report pages.

Dataset source: [Instacart's public dataset announcement](https://tech.instacart.com/3-million-instacart-orders-open-sourced-d40d29ead6f2).

## 2. Technologies Used

- **Snowflake and SQL** for the warehouse and relational data work.
- **Python, Pandas and Scikit-learn** for data preparation, clustering, classification and evaluation.
- **XGBoost** for reorder prediction and **MLxtend** for Apriori and FP-Growth.
- **Power BI** for dashboards and **VS Code** as the project editor.

## 3. Data Warehouse

The source dataset contains product, aisle and department reference data and transaction data at the order and order-line levels. In warehouse terms, the reference data describes products, while the orders and order lines record purchases.

The working Power BI model imports the **DIM_PRODUCT** dimension from the Snowflake warehouse. The Python workflow starts from saved analytical CSV exports. The project folder has no SQL loading scripts or raw warehouse tables to verify the full load process or the exact fact-table definitions.

| Analytical dataset | Saved sample | Purpose |
| --- | ---: | --- |
| Customer profiles | 10,000 customers | Group customers by shopping behaviour |
| Reorder prediction | 424,526 customer-product records | Train, validate and independently test models |
| Market basket | 10,000 sampled orders | Find co-purchases within 120 selected products |

Python checked customer identifiers and scaled customer features before clustering. The classification workflow checked that customers did not overlap across splits and prepared numerical and categorical fields using the training data. The basket workflow converted order lines into product-presence records at the order level.

## 4. Customer Segmentation

The project compared **K-Means**, **Hierarchical Clustering**, **DBSCAN** and a **Gaussian Mixture Model (GMM)** on a separate 3,000-customer benchmark. K-Means was used to profile the full 10,000-customer sample.

| K-Means segment | Customers | Avg. orders | Avg. items per basket | Avg. reorder ratio |
| --- | ---: | ---: | ---: | ---: |
| Cluster 0 - frequent shoppers | 4,420 | 27.11 | 12.29 | 58.1% |
| Cluster 1 - occasional shoppers | 5,580 | 6.36 | 8.32 | 31.2% |

Frequent shoppers ordered more often, bought larger baskets and reordered more. DBSCAN excluded **873 of the 3,000 benchmark customers (29.1%)** as noise, so its evaluation scores describe only the 2,127 retained customers.

## 5. Reorder Prediction

The project compared three models on the same validation split. Each model used its saved decision threshold. XGBoost had the best validation F1-score and was selected for the independent test.

| Validation model | Accuracy | Precision | Recall | F1-score | Avg. precision |
| --- | ---: | ---: | ---: | ---: | ---: |
| Logistic Regression | 85.89% | 35.17% | 52.39% | 42.09% | 38.86% |
| Random Forest | 86.50% | 36.60% | 51.85% | 42.91% | 39.29% |
| XGBoost | 88.18% | 40.91% | 46.87% | 43.69% | 40.73% |

On **64,718 independent test records**, XGBoost achieved **87.71% accuracy**, **40.35% precision**, **46.62% recall**, **43.26% F1-score**, and **41.10% average precision**. It correctly identified 3,032 reorders and missed 3,472. It also correctly identified 53,731 non-reorders and incorrectly flagged 4,483 as reorders.

Only about 10% of test records were actual reorders. XGBoost gave the best validation F1-score, but on the independent test fewer than half of its reorder alerts were correct and it detected fewer than half of actual reorders.

## 6. Market Basket Analysis

**Apriori** and **FP-Growth** found the same **400 frequent itemsets** and **305 association rules**, including **44 strong rules** under the project's stricter criteria. The analysis covered 120 selected products. Support was measured against all 10,000 sampled orders.

A frequent itemset is a group of products bought together often. An association rule shows how often a second product appears when the first product is present. Support measures how often both products appear in all sampled orders. Confidence measures how often the second appears in orders containing the first. Lift compares their co-purchase rate with what would be expected if the products were bought independently.

| First product | Related product | Support | Confidence | Lift |
| --- | --- | ---: | ---: | ---: |
| Organic Red Onion | Organic Garlic | 0.54% | 24.88% | 7.45x |
| Organic Garlic | Organic Yellow Onion | 0.68% | 20.36% | 5.72x |
| Organic Kiwi | Organic Strawberries | 0.51% | 31.68% | 4.07x |
| Organic Raspberries | Organic Strawberries | 1.19% | 26.15% | 3.36x |

In the ten-run itemset-mining benchmark, Apriori averaged **0.2366 seconds** and FP-Growth averaged **0.0399 seconds**. FP-Growth was about **5.93 times faster** on this sample. The rules suggest products worth testing together in recommendations or promotions. The analysis did not measure whether those actions increase sales.

## 7. Power BI Dashboards

All four pages are registered in the working Power BI project. Page definitions and saved data were inspected. Live rendering, slicer behaviour and refresh were not retested for this report.

1. **Retail Overview:** Product, department and aisle counts, a products-by-department chart and a department filter. The page covers the catalog.
2. **Customer Intelligence:** Customer counts, segment distribution, behaviour comparisons, a customer-level scatter plot and a segment filter.
3. **Reorder Prediction:** Validation comparison, independent XGBoost test KPIs, a confusion matrix and an outcomes chart.
4. **Market Basket Analysis:** Top rules by lift, a rule explorer, a support-versus-confidence scatter plot and the runtime comparison. The page is implemented, but the saved cache predates its two tables. Their first refresh and display in Desktop remain unverified.

## 8. Key Project Insights

- Frequent shoppers averaged about **11.2 days between orders**. Occasional shoppers averaged **18.5 days**, suggesting different timings to test for reminders.
- Logistic Regression found the most actual reorders on validation by recall. XGBoost had the best validation precision and F1-score, illustrating the trade-off between finding more reorders and issuing fewer incorrect alerts.
- The independent test was heavily skewed toward non-reorders. Precision and recall show how well the model handles the minority class.
- Organic Raspberries with Organic Strawberries appeared in **119 sampled orders**. Organic Red Onion with Organic Garlic had higher lift, illustrating how frequency and lift can highlight different pairs.
- FP-Growth gave the same analytical results as Apriori in less time on the saved benchmark.

## 9. Project Conclusion

The project combined a Snowflake product dimension, prepared analytical samples, Python models and Power BI report pages to study customer behaviour. The results show how retailers could tailor offers to shopping frequency, prioritize reorder suggestions and test complementary product promotions. These ideas should be tested before they are used to make business decisions.
