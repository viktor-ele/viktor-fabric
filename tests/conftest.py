import os
import shutil
import sys

import pytest


@pytest.fixture(scope="session")
def spark():
    """A small local Spark session. Tests marked 'spark' are skipped if Java is missing."""
    if not (os.environ.get("JAVA_HOME") or shutil.which("java")):
        pytest.skip("Java is not installed, so Spark tests are skipped (install Java 17, see the guide's Troubleshooting section)")
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    from pyspark.sql import SparkSession

    session = (
        SparkSession.builder.master("local[1]")
        .appName("viktor-fabric-tests")
        .config("spark.sql.shuffle.partitions", "1")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    yield session
    session.stop()
