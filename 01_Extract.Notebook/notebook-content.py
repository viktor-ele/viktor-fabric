# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {
# META     "lakehouse": {
# META       "default_lakehouse": "19edf774-db79-456c-9f5d-996c6169c48d",
# META       "default_lakehouse_name": "SalesData",
# META       "default_lakehouse_workspace_id": "4a51abcb-d800-40a1-bd64-d328228d6483",
# META       "known_lakehouses": [
# META         {
# META           "id": "19edf774-db79-456c-9f5d-996c6169c48d"
# META         }
# META       ]
# META     }
# META   }
# META }

# CELL ********************

# Load Products CSV
df_products = spark.read.csv(
    "Files/DimProduct.csv",
    header=True,
    inferSchema=True
)

print(f"✓ Loaded {df_products.count()} products")
df_products.show(5)

# Save as Delta Table (direct path - no catalog needed)
df_products.write.mode("overwrite").format("delta").save("Tables/bronze_products")
print("✓ Saved to bronze_products table")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# Load Sales CSV
df_sales = spark.read.csv(
    "Files/FactInternetSales.csv",
    header=True,
    inferSchema=True
)

print(f"✓ Loaded {df_sales.count()} sales transactions")
df_sales.show(5)

# Save as Delta Table
df_sales.write.mode("overwrite").format("delta").save("Tables/bronze_sales")
print("✓ Saved to bronze_sales table")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# Load Customers CSV
df_customers = spark.read.csv(
    "Files/DimCustomer.csv",
    header=True,
    inferSchema=True
)

print(f"✓ Loaded {df_customers.count()} customers")
df_customers.show(5)

# Save as Delta Table
df_customers.write.mode("overwrite").format("delta").save("Tables/bronze_customers")
print("✓ Saved to bronze_customers table")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
