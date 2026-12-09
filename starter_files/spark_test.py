from pyspark.sql import SparkSession

spark = SparkSession.builder.appName("spark_test").master("local[*]").getOrCreate()

df = spark.createDataFrame([("Alice", 30), ("Bob", 25)], ["name", "age"])
df.show()

print(spark.version)
spark.stop()