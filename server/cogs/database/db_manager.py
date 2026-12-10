import os 
import mysql.connector
from dotenv import load_dotenv 

load_dotenv()

def get_connection():
    return mysql.connector.connect(
        host= os.getenv("DB_HOST","127.0.0.1"),
        port=int(os.getenv("DB_PORT","3306")),
        user=os.getenv("DB_USER","root"),
        password=os.getenv("DB_PASSWORD","Max1010101"),
        database=os.getenv("DB_NAME","auth_db"),
    )
def test_connection():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT DATABASE()")
        db_name = cursor.fetchone()
        return True ,db_name[0] if db_name else None
    finally:
        cursor.close()
        conn.close()
        
if __name__ == "__main__":
    ok,current_db = test_connection()
    print("connection success!,database:",current_db)