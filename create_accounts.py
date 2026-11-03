"""
Run once after loading the DB to create demo accounts:
  python create_accounts.py
"""
import os
import pymysql
from werkzeug.security import generate_password_hash
from dotenv import load_dotenv

load_dotenv()

DB = dict(
    host=os.environ.get('DB_HOST', 'localhost'),
    port=int(os.environ.get('DB_PORT', '3306')),
    user=os.environ.get('DB_USER', 'root'),
    password=os.environ.get('DB_PASSWORD', ''),
    database=os.environ.get('DB_NAME', 'GrandPharmDB'),
    charset='utf8mb4',
)

accounts = [
    # (email, password, role, full_name)
    ('manager@grandpharm.ps',  'Admin1234!',  'manager',  'Ahmad Al-Manager'),
    ('customer@example.com',   'customer123', 'customer', 'Mohammed Abbas'),
]

conn = pymysql.connect(**DB)
with conn.cursor() as cur:
    for email, pw, role, name in accounts:
        ph = generate_password_hash(pw)
        cur.execute(
            'INSERT INTO Users(Email,PasswordHash,Role,FullName) VALUES(%s,%s,%s,%s) '
            'ON DUPLICATE KEY UPDATE PasswordHash=%s',
            (email, ph, role, name, ph)
        )
        uid = cur.lastrowid or None

        if role == 'customer' and uid:
            cur.execute(
                'INSERT INTO Customer(Name,Phone,Email,Medical,UserID) VALUES(%s,%s,%s,%s,%s) '
                'ON DUPLICATE KEY UPDATE UserID=VALUES(UserID)',
                (name, '+970-59-1122334', email, 'Hypertension', uid)
            )
    conn.commit()

conn.close()
print("✅ Demo accounts ready!")
print("  Manager : manager@grandpharm.ps  /  Admin1234!")
print("  Customer: customer@example.com   /  customer123")
