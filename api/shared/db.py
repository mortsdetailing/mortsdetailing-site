import os
import pymssql


def connect():
    return pymssql.connect(
        server=os.environ["SQL_SERVER"], user=os.environ["SQL_USER"],
        password=os.environ["SQL_PASSWORD"], database=os.environ["SQL_DATABASE"],
        login_timeout=20, timeout=20,
    )
