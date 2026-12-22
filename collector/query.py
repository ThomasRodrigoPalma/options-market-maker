# Runs any SQL we write
import sys # to read what we type
import duckdb # a database that runs SQL directly on files

duckdb.sql(sys.argv[1]).show() # sql(...) runs our question, and .show() prints the answer as a table