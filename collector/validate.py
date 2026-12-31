import sys # reads what we type on the terminal
import duckdb # runs the SQL

folder = sys.argv[1] # the folder to check
# starts a text over several lines. The f lets us insert {folder}. 1: builds a temporary table called messages. 2: one row per message instead of one price level. DISTINCT removes the repeat. 3: reads all the hours, with the file name as a column. 4: closes the first temporary table. 5: builds a second table from the first. 6: keeps all the columns, and adds one more. 7: lag means "the value from the raw before". PARTITION BY INSTRUMENT keeps each options separate. ORDER BY filename, line_no puts messages in the order they arrived. 8: takes them from the first table. 9: closes the second table. 10: Now the final answer. 11: how many messages in total. 12: counts only the rows that meet the condition. 13: edits with nothing before them, so no starting photo. 14: edits that dont follow the previous one. 15: uses the second table. 16: ends the text (""")
CHAIN_CHECK = f""" 
WITH messages AS ( 
    SELECT DISTINCT filename, line_no, instrument, type, change_id, prev_change_id
    FROM read_parquet('{folder}/book_*.parquet', filename = true)
),
chained AS (
    SELECT *,
        lag(change_id) OVER (PARTITION BY instrument ORDER BY filename, line_no) AS last_id,
        lag(type) OVER (PARTITION BY instrument ORDER BY filename, line_no) AS last_type
    FROM messages
)
SELECT
    count(*) AS messages,
    count(*) FILTER (WHERE type = 'snapshot') AS snapshots,
    count(*) FILTER (WHERE type = 'change' AND last_id IS NULL) AS no_start,
    count(*) FILTER (WHERE type = 'change' AND prev_change_id != last_id
        AND NOT (last_type = 'snapshot' AND prev_change_id <= last_id AND last_id <= change_id)) AS broken
FROM chained
"""

duckdb.sql(CHAIN_CHECK).show() # runs it and prints the answer