# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {
# META     "lakehouse": {
# META       "default_lakehouse": "6169c48d-996c-9f5d-456c-db7919edf774",
# META       "default_lakehouse_name": "SalesData",
# META       "default_lakehouse_workspace_id": "00000000-0000-0000-0000-000000000000",
# META       "known_lakehouses": [
# META         {
# META           "id": "6169c48d-996c-9f5d-456c-db7919edf774",
# META           "workspace_id": "00000000-0000-0000-0000-000000000000"
# META         }
# META       ]
# META     },
# META     "warehouse": {
# META       "known_warehouses": []
# META     }
# META   }
# META }

# CELL ********************

# @testable - pure functions only (no reads, no writes).
# tests/test_transform.py loads this cell and tests it on your machine.
from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def build_sales_by_product(sales: DataFrame, products: DataFrame) -> DataFrame:
    """Total sales, quantity and order count per product, highest sales first."""
    return (
        sales.join(products, "ProductKey", "left")
        .groupBy("ProductKey", "ProductName")
        .agg(
            F.sum("SalesAmount").alias("TotalSales"),
            F.sum("OrderQuantity").alias("TotalQuantity"),
            F.count("SalesOrderNumber").alias("OrderCount"),
            F.round(F.sum("SalesAmount") / F.count("SalesOrderNumber"), 2).alias("AverageOrderValue"),
        )
        .orderBy(F.desc("TotalSales"))
    )


def build_sales_trend(sales: DataFrame) -> DataFrame:
    """Total sales and order count per month (yyyy-MM), oldest first."""
    return (
        sales.withColumn("YearMonth", F.date_format("OrderDate", "yyyy-MM"))
        .groupBy("YearMonth")
        .agg(
            F.sum("SalesAmount").alias("TotalSales"),
            F.count("SalesOrderNumber").alias("OrderCount"),
        )
        .orderBy("YearMonth")
    )


def build_top_customers(sales: DataFrame, customers: DataFrame, limit: int = 100) -> DataFrame:
    """The customers with the highest total purchases."""
    return (
        sales.join(customers, "CustomerKey", "left")
        .withColumn("CustomerName", F.concat_ws(" ", F.col("FirstName"), F.col("LastName")))
        .groupBy("CustomerKey", "CustomerName", "EmailAddress")
        .agg(
            F.sum("SalesAmount").alias("TotalPurchases"),
            F.count("SalesOrderNumber").alias("OrderCount"),
        )
        .orderBy(F.desc("TotalPurchases"))
        .limit(limit)
    )

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# Load bronze tables (use direct paths)
products = spark.read.format("delta").load("Tables/bronze_products")
sales = spark.read.format("delta").load("Tables/bronze_sales")
customers = spark.read.format("delta").load("Tables/bronze_customers")

print(f"✓ Loaded {products.count()} products")
print(f"✓ Loaded {sales.count()} sales")
print(f"✓ Loaded {customers.count()} customers")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# Build and save the Gold tables
sales_by_product = build_sales_by_product(sales, products)
sales_by_product.write.mode("overwrite").format("delta").save("Tables/gold_sales_by_product")
print(f"✓ Created Sales by Product: {sales_by_product.count()} products")
sales_by_product.show(10)

sales_trend = build_sales_trend(sales)
sales_trend.write.mode("overwrite").format("delta").save("Tables/gold_sales_trend")
print(f"✓ Created Sales Trend: {sales_trend.count()} months")
sales_trend.show()

top_customers = build_top_customers(sales, customers)
top_customers.write.mode("overwrite").format("delta").save("Tables/gold_top_customers")
print("✓ Created Top 100 Customers")
top_customers.show(10)

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
