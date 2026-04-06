import oracledb

def get_connection():
    connection = oracledb.connect(
        user="project",
        password="pro",
        dsn="localhost:1521/xepdb1"
    )
    return connection