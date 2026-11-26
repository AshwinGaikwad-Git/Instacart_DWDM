
import snowflake.connector
from getpass import getpass

password = getpass("Enter your Snowflake password: ")

try:
    conn = snowflake.connector.connect(
        account="SJTHWWX-NH00348",
        user="ASHWINTEST",
        password=password,
        authenticator="snowflake",
        warehouse="COMPUTE_WH",
        database="INSTACART_JURY_DW",
        schema="DW",
        login_timeout=30
    )

    print("Successfully connected to Snowflake!")

    with conn.cursor() as cursor:
        cursor.execute("""
            SELECT CURRENT_USER(),
                   CURRENT_ROLE(),
                   CURRENT_DATABASE(),
                   CURRENT_SCHEMA()
        """)
        print("Connection:", cursor.fetchone())

        cursor.execute(
            "SHOW TABLES IN SCHEMA INSTACART_JURY_DW.DW"
        )

        for row in cursor.fetchall():
            print("Table:", row[1])

    conn.close()

except Exception as e:
    print("Connection failed!")
    print(type(e).__name__, str(e))
