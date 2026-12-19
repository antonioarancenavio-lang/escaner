import sqlite3
for r in sqlite3.connect("scan.db").execute("SELECT clinic,kind,key,value,source_url,confidence FROM obs ORDER BY clinic,kind,key"):
    print(" | ".join(map(str, r)))
