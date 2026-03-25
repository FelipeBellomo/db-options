import psycopg2


conn = psycopg2.connect(
    host="localhost",
    port="5432",
    dbname="black-scholes-db",  # POSTGRES_DB do compose
    user="postgres",
    password="bc123" # senha definida no compose
)
cur = conn.cursor()

cur.execute("CREATE TABLE IF NOT EXISTS teste (id serial PRIMARY KEY, num integer, name varchar);")
cur.execute("INSERT INTO teste (num,name) VALUES (%s,%s)",(200, "claudio"))

conn.commit()

cur.close()
conn.close()