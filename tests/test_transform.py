"""Tests for the Gold-layer logic in 02_Transform (runs on a local Spark session)."""

import datetime as dt

import pytest
from fabric_notebook import load_testable

pytestmark = pytest.mark.spark
nb = load_testable("02_Transform.Notebook")


@pytest.fixture
def products(spark):
    return spark.createDataFrame([(1, "Bike"), (2, "Helmet")], "ProductKey INT, ProductName STRING")


@pytest.fixture
def customers(spark):
    return spark.createDataFrame(
        [(10, "Ann", "Lee", "ann@x.com"), (11, "Bo", None, "bo@x.com")],
        "CustomerKey INT, FirstName STRING, LastName STRING, EmailAddress STRING",
    )


@pytest.fixture
def sales(spark):
    return spark.createDataFrame(
        [
            ("SO1", 1, 10, 2, 500.0, dt.date(2024, 1, 5)),
            ("SO2", 1, 11, 1, 250.0, dt.date(2024, 1, 20)),
            ("SO3", 2, 10, 3, 60.0, dt.date(2024, 2, 1)),
            ("SO4", 99, 11, 1, 10.0, dt.date(2024, 2, 2)),  # product missing from DimProduct
        ],
        "SalesOrderNumber STRING, ProductKey INT, CustomerKey INT, OrderQuantity INT, SalesAmount DOUBLE, OrderDate DATE",
    )


def test_sales_by_product_totals_and_order(sales, products):
    rows = nb.build_sales_by_product(sales, products).collect()
    assert [r.ProductKey for r in rows] == [1, 2, 99]  # highest sales first
    bike = rows[0]
    assert (bike.ProductName, bike.TotalSales, bike.TotalQuantity, bike.OrderCount) == ("Bike", 750.0, 3, 2)


def test_sales_by_product_keeps_sales_for_unknown_products(sales, products):
    rows = {r.ProductKey: r for r in nb.build_sales_by_product(sales, products).collect()}
    assert rows[99].ProductName is None and rows[99].TotalSales == 10.0


def test_sales_by_product_columns(sales, products):
    cols = nb.build_sales_by_product(sales, products).columns
    assert cols == ["ProductKey", "ProductName", "TotalSales", "TotalQuantity", "OrderCount", "AverageOrderValue"]


def test_sales_trend_groups_by_month(sales):
    rows = nb.build_sales_trend(sales).collect()
    assert [(r.YearMonth, r.TotalSales, r.OrderCount) for r in rows] == [("2024-01", 750.0, 2), ("2024-02", 70.0, 2)]


def test_top_customers_ranking_and_names(sales, customers):
    rows = nb.build_top_customers(sales, customers).collect()
    assert [r.CustomerKey for r in rows] == [10, 11]
    assert rows[0].CustomerName == "Ann Lee" and rows[0].TotalPurchases == 560.0
    assert rows[1].CustomerName == "Bo"  # missing last name is skipped, not "Bo None"


def test_top_customers_respects_limit(sales, customers):
    assert nb.build_top_customers(sales, customers, limit=1).count() == 1


def test_sales_by_product_average_order_value(sales, products):
    result = nb.build_sales_by_product(sales, products)
    assert "AverageOrderValue" in result.columns
    average = {r.ProductKey: r.AverageOrderValue for r in result.collect()}
    assert average[1] == 375.0  # Bike: (500 + 250) / 2 orders
    assert average[2] == 60.0  # Helmet: 60 / 1 order
