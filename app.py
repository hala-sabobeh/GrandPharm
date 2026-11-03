"""
GrandPharm — Full-Stack Pharmacy Management System
===================================================
pip install flask pymysql werkzeug
mysql -u root -p  →  source grandpharm_db.sql
python app.py   →   http://localhost:5000
"""
import hmac
import os

import pymysql
from pymysql.cursors import DictCursor
from datetime import datetime, date
from decimal import Decimal
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from flask import (Flask, request, redirect, url_for,
                   render_template, jsonify, session, flash)
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY')
if not app.secret_key:
    raise RuntimeError('SECRET_KEY environment variable is not set. See .env.example.')
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.environ.get('SESSION_COOKIE_SECURE', '0') == '1',
)
MANAGER_SIGNUP_CODE = os.environ.get('MANAGER_SIGNUP_CODE', '').strip()

# ── DB config ──────────────────────────────────────────────────
DB = dict(
    host=os.environ.get('DB_HOST','localhost'),
    port=int(os.environ.get('DB_PORT', '3306')),
    user=os.environ.get('DB_USER','root'),
    password=os.environ.get('DB_PASSWORD',''),
    database=os.environ.get('DB_NAME','GrandPharmDB'),
    charset='utf8mb4',
    cursorclass=DictCursor,
    autocommit=False,
)

def db():
    try:    return pymysql.connect(**DB)
    except pymysql.Error as e:
        print(f'[DB] {e}'); return None

# Flask 2.3+ removed app.json_encoder; patch via the provider instead
from flask.json.provider import DefaultJSONProvider
class _Provider(DefaultJSONProvider):
    def default(self, o):
        if isinstance(o, Decimal): return float(o)
        if isinstance(o, (datetime, date)): return o.isoformat()
        return super().default(o)
app.json_provider_class = _Provider
app.json = _Provider(app)

# ── Auth helpers ───────────────────────────────────────────────
def login_required(role=None):
    def dec(f):
        @wraps(f)
        def wrap(*a,**kw):
            if 'uid' not in session: return redirect(url_for('login'))
            if role and session.get('role') != role:
                flash('Access denied.','danger'); return redirect(url_for('home'))
            return f(*a,**kw)
        return wrap
    return dec

def ok(data=None, msg='OK', **kw):
    r={'success':True,'message':msg}
    if data is not None: r['data']=data
    r.update(kw); return jsonify(r)

def err(msg='Error', code=400):
    return jsonify({'success':False,'message':msg}), code

# ══════════════════════════════════════════════════════════════
#  PAGE ROUTES
# ══════════════════════════════════════════════════════════════
@app.route('/')
def home():
    if 'uid' not in session: return redirect(url_for('login'))
    if session['role'] == 'manager': return redirect(url_for('dashboard'))
    return redirect(url_for('shop'))

@app.route('/login',  methods=['GET','POST'])
def login():
    if 'uid' in session: return redirect(url_for('home'))
    if request.method == 'POST':
        email = request.form.get('email','').strip().lower()
        pw    = request.form.get('password','')
        role  = request.form.get('role','customer')
        conn  = db()
        if not conn: flash('Database unavailable. Please try again later.','danger'); return redirect(url_for('login'))
        try:
            with conn.cursor() as c:
                c.execute('SELECT * FROM Users WHERE Email=%s AND Role=%s',(email,role))
                u = c.fetchone()
            if u and check_password_hash(u['PasswordHash'], pw):
                session.clear()
                session['uid']  = u['UserID']
                session['email']= u['Email']
                session['role'] = u['Role']
                session['name'] = u['FullName']
                if role == 'customer':
                    with conn.cursor() as c:
                        c.execute('SELECT CustomerID,InsuranceID FROM Customer WHERE UserID=%s',(u['UserID'],))
                        cust = c.fetchone()
                    session['cid']    = cust['CustomerID'] if cust else None
                    session['ins_id'] = cust['InsuranceID'] if cust else None
                    return redirect(url_for('shop'))
                return redirect(url_for('dashboard'))
            flash('Invalid email, password, or role. Please try again.','danger')
        finally: conn.close()
    return render_template('login.html')

@app.route('/signup', methods=['POST'])
def signup():
    email   = request.form.get('email','').strip().lower()
    pw      = request.form.get('password','')
    name    = request.form.get('name','').strip()
    role    = request.form.get('role','customer')
    phone   = request.form.get('phone','').strip()
    dob     = request.form.get('dob') or None
    address = request.form.get('address','').strip()
    gender  = request.form.get('gender','')
    office  = request.form.get('office','').strip()
    branch  = request.form.get('branch_id') or None

    if role not in ('customer', 'manager'):
        flash('Invalid account type.','danger')
        return redirect(url_for('login'))

    if role == 'manager':
        signup_code = request.form.get('manager_signup_code', '')
        if not MANAGER_SIGNUP_CODE or not hmac.compare_digest(signup_code, MANAGER_SIGNUP_CODE):
            flash('Manager registration is disabled or the invitation code is invalid.','danger')
            return redirect(url_for('login'))

    if not all([email,pw,name,phone]):
        flash('Please fill all required fields.','danger')
        return redirect(url_for('login'))

    if len(pw) < 8:
        flash('Password must be at least 8 characters.','danger')
        return redirect(url_for('login'))

    conn = db()
    if not conn: flash('Database unavailable.','danger'); return redirect(url_for('login'))
    try:
        with conn.cursor() as c:
            c.execute('SELECT UserID FROM Users WHERE Email=%s',(email,))
            if c.fetchone():
                flash('That email is already registered. Please sign in.','danger')
                return redirect(url_for('login'))
            ph = generate_password_hash(pw)
            c.execute('INSERT INTO Users(Email,PasswordHash,Role,FullName) VALUES(%s,%s,%s,%s)',
                      (email,ph,role,name))
            uid = c.lastrowid
            if role == 'customer':
                c.execute(
                    'INSERT INTO Customer(Name,DOB,Phone,Email,Address,Gender,Medical,UserID) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)',
                    (name,dob,phone,email,address,gender,'',uid))
            elif role == 'manager':
                bid = int(branch) if branch else 1
                c.execute(
                    'INSERT INTO Employee(Name,Salary,HireDate,Phone,Email,Address,BranchID,Type,UserID) VALUES(%s,%s,CURDATE(),%s,%s,%s,%s,%s,%s)',
                    (name,3000,phone,email,address,bid,'manager',uid))
                eid = c.lastrowid
                c.execute('INSERT INTO Manager(ManagerID,OfficeNumber) VALUES(%s,%s)',
                           (eid, office or f'OFF-{eid}'))
            conn.commit()
        flash('Account created! Please sign in.','success')
    except pymysql.Error as e:
        conn.rollback(); flash(f'Registration error: {e}','danger')
    finally: conn.close()
    return redirect(url_for('login'))

@app.route('/logout')
def logout():
    session.clear(); return redirect(url_for('login'))

# ── Manager pages ──────────────────────────────────────────────
@app.route('/dashboard')
@login_required(role='manager')
def dashboard(): return render_template('dashboard.html')

@app.route('/products')
@login_required(role='manager')
def products_page(): return render_template('products.html')

@app.route('/customers')
@login_required(role='manager')
def customers_page(): return render_template('customers.html')

@app.route('/orders')
@login_required(role='manager')
def orders_page(): return render_template('orders.html')

@app.route('/suppliers')
@login_required(role='manager')
def suppliers_page(): return render_template('suppliers.html')

@app.route('/pharmacists')
@login_required(role='manager')
def pharmacists_page(): return render_template('pharmacists.html')

@app.route('/branches')
@login_required(role='manager')
def branches_page(): return render_template('branches.html')

@app.route('/insurance')
@login_required(role='manager')
def insurance_page(): return render_template('insurance.html')

@app.route('/inventory')
@login_required(role='manager')
def inventory_page(): return render_template('inventory.html')

@app.route('/reports')
@login_required(role='manager')
def reports_page(): return render_template('reports.html')

# ── Customer pages ─────────────────────────────────────────────
@app.route('/shop')
@login_required(role='customer')
def shop(): return render_template('shop.html')

@app.route('/my-orders')
@login_required(role='customer')
def my_orders(): return render_template('my_orders.html')

@app.route('/my-profile')
@login_required(role='customer')
def my_profile(): return render_template('my_profile.html')

# ══════════════════════════════════════════════════════════════
#  API — PRODUCTS
# ══════════════════════════════════════════════════════════════
@app.route('/api/products')
@login_required()
def api_products():
    q   = request.args.get('q','')
    cat = request.args.get('cat','')
    rx  = request.args.get('rx','')
    conn = db()
    if not conn: return err('DB error',500)
    try:
        with conn.cursor() as c:
            sql = '''SELECT p.*, s.Name AS SupplierName,
                            COALESCE(SUM(bi.QuantityInStock),0) AS TotalStock
                     FROM Product p
                     LEFT JOIN Supplier s ON p.SupplierID=s.SupplierID
                     LEFT JOIN BranchInventory bi ON p.ProductID=bi.ProductID
                     WHERE 1=1'''
            params=[]
            if q:   sql+=' AND (p.Name LIKE %s OR p.Category LIKE %s)'; params+=[f'%{q}%',f'%{q}%']
            if cat: sql+=' AND p.Category=%s'; params.append(cat)
            if rx:  sql+=' AND p.RxRequired=%s'; params.append(rx)
            sql+=' GROUP BY p.ProductID ORDER BY p.Name'
            c.execute(sql,params); return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/products/categories')
@login_required()
def api_product_cats():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('SELECT DISTINCT Category FROM Product WHERE Category IS NOT NULL ORDER BY Category')
            return jsonify([r['Category'] for r in c.fetchall()])
    finally: conn.close()

@app.route('/api/products', methods=['POST'])
@login_required(role='manager')
def api_add_product():
    d = request.json or {}
    if not d.get('name') or not d.get('price'): return err('Name and Price required')
    try:
        price = float(d['price'])
        if price < 0: return err('Price cannot be negative')
        qty = int(d.get('quantity', 0))
        if qty < 0: return err('Quantity cannot be negative')
    except (ValueError, TypeError):
        return err('Invalid price or quantity')
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''INSERT INTO Product(Name,Category,Price,Quantity,Expiry,RxRequired,Instructions,SupplierID)
                         VALUES(%s,%s,%s,%s,%s,%s,%s,%s)''',
                      (d['name'].strip(),d.get('category'),price,qty,
                       d.get('expiry') or None,d.get('rx','No'),
                       d.get('instructions','').strip() or None,
                       d.get('supplierID') or None))
            conn.commit(); return ok(msg='Product added',id=c.lastrowid)
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

@app.route('/api/products/<int:pid>', methods=['PUT'])
@login_required(role='manager')
def api_update_product(pid):
    d = request.json or {}
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''UPDATE Product SET Name=%s,Category=%s,Price=%s,Quantity=%s,
                         Expiry=%s,RxRequired=%s,Instructions=%s,SupplierID=%s WHERE ProductID=%s''',
                      (d.get('name'),d.get('category'),d.get('price'),d.get('quantity'),
                       d.get('expiry') or None,d.get('rx','No'),d.get('instructions'),
                       d.get('supplierID') or None,pid))
            conn.commit(); return ok(msg='Product updated')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

@app.route('/api/products/<int:pid>', methods=['DELETE'])
@login_required(role='manager')
def api_delete_product(pid):
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            # Check if used in any order
            c.execute('SELECT COUNT(*) AS cnt FROM OrderItem WHERE ProductID=%s',(pid,))
            if c.fetchone()['cnt'] > 0:
                return err('Cannot delete: product has order history. Consider marking it out of stock instead.')
            c.execute('DELETE FROM BranchInventory WHERE ProductID=%s',(pid,))
            c.execute('DELETE FROM Product WHERE ProductID=%s',(pid,))
            conn.commit(); return ok(msg='Product deleted')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

# ══════════════════════════════════════════════════════════════
#  API — CUSTOMERS
# ══════════════════════════════════════════════════════════════
@app.route('/api/customers')
@login_required(role='manager')
def api_customers():
    q = request.args.get('q','')
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            if q:
                c.execute('''SELECT c.*,i.Company AS InsName FROM Customer c
                             LEFT JOIN Insurance i ON c.InsuranceID=i.InsuranceID
                             WHERE c.Name LIKE %s OR c.Email LIKE %s OR c.Phone LIKE %s ORDER BY c.Name''',
                          (f'%{q}%',f'%{q}%',f'%{q}%'))
            else:
                c.execute('''SELECT c.*,i.Company AS InsName FROM Customer c
                             LEFT JOIN Insurance i ON c.InsuranceID=i.InsuranceID ORDER BY c.Name''')
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/customers', methods=['POST'])
@login_required(role='manager')
def api_add_customer():
    d = request.json or {}
    if not d.get('name') or not d.get('phone'): return err('Name and phone required')
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''INSERT INTO Customer(Name,DOB,Phone,Email,Address,Gender,Medical,InsuranceID)
                         VALUES(%s,%s,%s,%s,%s,%s,%s,%s)''',
                      (d['name'].strip(),d.get('dob') or None,d['phone'],d.get('email'),
                       d.get('address'),d.get('gender'),d.get('medical',''),
                       d.get('insuranceID') or None))
            conn.commit(); return ok(msg='Customer added',id=c.lastrowid)
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

@app.route('/api/customers/<int:cid>', methods=['PUT'])
@login_required(role='manager')
def api_update_customer(cid):
    d = request.json or {}
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''UPDATE Customer SET Name=%s,DOB=%s,Phone=%s,Email=%s,
                         Address=%s,Gender=%s,Medical=%s,InsuranceID=%s WHERE CustomerID=%s''',
                      (d.get('name'),d.get('dob') or None,d.get('phone'),d.get('email'),
                       d.get('address'),d.get('gender'),d.get('medical'),
                       d.get('insuranceID') or None,cid))
            conn.commit(); return ok(msg='Customer updated')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

@app.route('/api/customers/<int:cid>', methods=['DELETE'])
@login_required(role='manager')
def api_delete_customer(cid):
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('UPDATE SalesOrder SET CustomerID=NULL WHERE CustomerID=%s',(cid,))
            c.execute('DELETE FROM Customer WHERE CustomerID=%s',(cid,))
            conn.commit(); return ok(msg='Customer deleted')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

@app.route('/api/my-profile')
@login_required(role='customer')
def api_my_profile():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''SELECT c.*,i.Company AS InsName,i.Coverage
                         FROM Customer c LEFT JOIN Insurance i ON c.InsuranceID=i.InsuranceID
                         WHERE c.UserID=%s''',(session['uid'],))
            return jsonify(c.fetchone())
    finally: conn.close()

@app.route('/api/my-profile', methods=['PUT'])
@login_required(role='customer')
def api_update_my_profile():
    d = request.json or {}
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('UPDATE Customer SET Phone=%s,Address=%s,Medical=%s WHERE UserID=%s',
                      (d.get('phone'),d.get('address'),d.get('medical'),session['uid']))
            conn.commit(); return ok(msg='Profile updated successfully')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

# ══════════════════════════════════════════════════════════════
#  API — SUPPLIERS
# ══════════════════════════════════════════════════════════════
@app.route('/api/suppliers')
@login_required(role='manager')
def api_suppliers():
    q = request.args.get('q','')
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            if q:
                c.execute('SELECT * FROM Supplier WHERE Name LIKE %s OR Email LIKE %s ORDER BY Name',(f'%{q}%',f'%{q}%'))
            else:
                c.execute('SELECT * FROM Supplier ORDER BY Name')
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/suppliers', methods=['POST'])
@login_required(role='manager')
def api_add_supplier():
    d = request.json or {}
    if not d.get('name') or not d.get('phone'): return err('Name and phone required')
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('INSERT INTO Supplier(Name,Email,Phone,Address,Drugs) VALUES(%s,%s,%s,%s,%s)',
                      (d['name'].strip(),d.get('email'),d['phone'],d.get('address'),d.get('drugs')))
            conn.commit(); return ok(msg='Supplier added',id=c.lastrowid)
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

@app.route('/api/suppliers/<int:sid>', methods=['PUT'])
@login_required(role='manager')
def api_update_supplier(sid):
    d = request.json or {}
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('UPDATE Supplier SET Name=%s,Email=%s,Phone=%s,Address=%s,Drugs=%s WHERE SupplierID=%s',
                      (d.get('name'),d.get('email'),d.get('phone'),d.get('address'),d.get('drugs'),sid))
            conn.commit(); return ok(msg='Supplier updated')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

@app.route('/api/suppliers/<int:sid>', methods=['DELETE'])
@login_required(role='manager')
def api_delete_supplier(sid):
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('UPDATE Product SET SupplierID=NULL WHERE SupplierID=%s',(sid,))
            c.execute('DELETE FROM Supplier WHERE SupplierID=%s',(sid,))
            conn.commit(); return ok(msg='Supplier deleted')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

# ══════════════════════════════════════════════════════════════
#  API — PHARMACISTS
# ══════════════════════════════════════════════════════════════
@app.route('/api/pharmacists')
@login_required(role='manager')
def api_pharmacists():
    q = request.args.get('q','')
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            sql = '''SELECT e.*,p.LicenseNumber,b.Location AS BranchName
                     FROM Employee e JOIN Pharmacist p ON e.EmployeeID=p.PharmacistID
                     JOIN Branch b ON e.BranchID=b.BranchID'''
            if q:
                c.execute(sql+' WHERE e.Name LIKE %s OR p.LicenseNumber LIKE %s ORDER BY e.Name',(f'%{q}%',f'%{q}%'))
            else:
                c.execute(sql+' ORDER BY e.Name')
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/pharmacists', methods=['POST'])
@login_required(role='manager')
def api_add_pharmacist():
    d = request.json or {}
    req = ['name','license','salary','hireDate','phone','branchID']
    if not all(d.get(k) for k in req): return err('Missing required fields')
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            # Check unique license
            c.execute('SELECT PharmacistID FROM Pharmacist WHERE LicenseNumber=%s',(d['license'],))
            if c.fetchone(): return err('License number already registered')
            c.execute('''INSERT INTO Employee(Name,Salary,HireDate,Phone,Email,Address,BranchID,Type)
                         VALUES(%s,%s,%s,%s,%s,%s,%s,'pharmacist')''',
                      (d['name'],d['salary'],d['hireDate'],d['phone'],d.get('email'),d.get('address'),d['branchID']))
            eid = c.lastrowid
            c.execute('INSERT INTO Pharmacist(PharmacistID,LicenseNumber) VALUES(%s,%s)',(eid,d['license']))
            conn.commit(); return ok(msg='Pharmacist added',id=eid)
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

@app.route('/api/pharmacists/<int:pid>', methods=['PUT'])
@login_required(role='manager')
def api_update_pharmacist(pid):
    d = request.json or {}
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''UPDATE Employee SET Name=%s,Salary=%s,HireDate=%s,Phone=%s,Email=%s,Address=%s,BranchID=%s
                         WHERE EmployeeID=%s''',
                      (d.get('name'),d.get('salary'),d.get('hireDate'),d.get('phone'),
                       d.get('email'),d.get('address'),d.get('branchID'),pid))
            if d.get('license'):
                c.execute('UPDATE Pharmacist SET LicenseNumber=%s WHERE PharmacistID=%s',(d['license'],pid))
            conn.commit(); return ok(msg='Pharmacist updated')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

@app.route('/api/pharmacists/<int:pid>', methods=['DELETE'])
@login_required(role='manager')
def api_delete_pharmacist(pid):
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('DELETE FROM Pharmacist WHERE PharmacistID=%s',(pid,))
            c.execute('DELETE FROM Employee WHERE EmployeeID=%s',(pid,))
            conn.commit(); return ok(msg='Pharmacist deleted')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

# ══════════════════════════════════════════════════════════════
#  API — BRANCHES
# ══════════════════════════════════════════════════════════════
@app.route('/api/branches')
@login_required()
def api_branches():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''SELECT b.*,e.Name AS ManagerName FROM Branch b
                         LEFT JOIN Manager m ON b.ManagerID=m.ManagerID
                         LEFT JOIN Employee e ON m.ManagerID=e.EmployeeID
                         ORDER BY b.Location''')
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/branches', methods=['POST'])
@login_required(role='manager')
def api_add_branch():
    d = request.json or {}
    if not d.get('location') or not d.get('phone'): return err('Location and phone required')
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('INSERT INTO Branch(Location,Phone,Latitude,Longitude) VALUES(%s,%s,%s,%s)',
                      (d['location'].strip(),d['phone'],d.get('lat') or None,d.get('lng') or None))
            conn.commit(); return ok(msg='Branch added',id=c.lastrowid)
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

@app.route('/api/branches/<int:bid>', methods=['PUT'])
@login_required(role='manager')
def api_update_branch(bid):
    d = request.json or {}
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('UPDATE Branch SET Location=%s,Phone=%s,Latitude=%s,Longitude=%s WHERE BranchID=%s',
                      (d.get('location'),d.get('phone'),d.get('lat') or None,d.get('lng') or None,bid))
            conn.commit(); return ok(msg='Branch updated')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

@app.route('/api/branches/<int:bid>', methods=['DELETE'])
@login_required(role='manager')
def api_delete_branch(bid):
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('SELECT COUNT(*) AS cnt FROM Employee WHERE BranchID=%s',(bid,))
            if c.fetchone()['cnt'] > 0:
                return err('Cannot delete: branch has employees assigned to it.')
            c.execute('UPDATE Branch SET ManagerID=NULL WHERE BranchID=%s',(bid,))
            c.execute('DELETE FROM BranchInventory WHERE BranchID=%s',(bid,))
            c.execute('DELETE FROM Branch WHERE BranchID=%s',(bid,))
            conn.commit(); return ok(msg='Branch deleted')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

# ══════════════════════════════════════════════════════════════
#  API — INSURANCE
# ══════════════════════════════════════════════════════════════
@app.route('/api/insurance')
@login_required()
def api_insurance():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('SELECT * FROM Insurance ORDER BY Company')
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/insurance', methods=['POST'])
@login_required(role='manager')
def api_add_insurance():
    d = request.json or {}
    if not d.get('company'): return err('Company name required')
    try:
        cov = float(d.get('coverage', 0))
        if not (0 <= cov <= 100): return err('Coverage must be between 0 and 100')
    except (ValueError, TypeError):
        return err('Invalid coverage value')
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('INSERT INTO Insurance(Company,Coverage,Phone,Email) VALUES(%s,%s,%s,%s)',
                      (d['company'].strip(),cov,d.get('phone'),d.get('email')))
            conn.commit(); return ok(msg='Insurance plan added',id=c.lastrowid)
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

@app.route('/api/insurance/<int:iid>', methods=['PUT'])
@login_required(role='manager')
def api_update_insurance(iid):
    d = request.json or {}
    if not d.get('company'): return err('Company name required')
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('UPDATE Insurance SET Company=%s,Coverage=%s,Phone=%s,Email=%s WHERE InsuranceID=%s',
                      (d['company'],d.get('coverage',0),d.get('phone'),d.get('email'),iid))
            conn.commit(); return ok(msg='Insurance plan updated')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

@app.route('/api/insurance/<int:iid>', methods=['DELETE'])
@login_required(role='manager')
def api_delete_insurance(iid):
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('UPDATE Customer SET InsuranceID=NULL WHERE InsuranceID=%s',(iid,))
            c.execute('DELETE FROM Insurance WHERE InsuranceID=%s',(iid,))
            conn.commit(); return ok(msg='Insurance plan deleted')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

# ══════════════════════════════════════════════════════════════
#  API — INVENTORY
# ══════════════════════════════════════════════════════════════
@app.route('/api/inventory')
@login_required(role='manager')
def api_inventory():
    bid = request.args.get('branchID')
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            q = '''SELECT bi.*,p.Name AS ProductName,p.Category,p.Expiry,p.Price,b.Location
                   FROM BranchInventory bi
                   JOIN Product p ON bi.ProductID=p.ProductID
                   JOIN Branch b ON bi.BranchID=b.BranchID'''
            if bid: c.execute(q+' WHERE bi.BranchID=%s ORDER BY p.Name',(bid,))
            else:   c.execute(q+' ORDER BY b.Location,p.Name')
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/inventory', methods=['POST'])
@login_required(role='manager')
def api_update_inventory():
    d = request.json or {}
    if not d.get('productID') or not d.get('branchID'): return err('Product and branch required')
    try:
        qty = int(d.get('qty', 0))
        if qty < 0: return err('Quantity cannot be negative')
    except (ValueError, TypeError):
        return err('Invalid quantity')
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''INSERT INTO BranchInventory(ProductID,BranchID,QuantityInStock,OrderDate)
                         VALUES(%s,%s,%s,CURDATE())
                         ON DUPLICATE KEY UPDATE QuantityInStock=%s,OrderDate=CURDATE()''',
                      (d['productID'],d['branchID'],qty,qty))
            conn.commit(); return ok(msg='Stock updated successfully')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

# ══════════════════════════════════════════════════════════════
#  API — ORDERS
# ══════════════════════════════════════════════════════════════
@app.route('/api/orders')
@login_required()
def api_orders():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            if session['role'] == 'customer':
                c.execute('''SELECT o.OrderID,o.OrderDate,o.PaymentMethod,o.Status,
                                    b.Location AS BranchName,
                                    COALESCE(SUM(oi.Subtotal),0) AS Total
                             FROM SalesOrder o
                             LEFT JOIN Branch b ON o.BranchID=b.BranchID
                             LEFT JOIN OrderItem oi ON o.OrderID=oi.OrderID
                             WHERE o.CustomerID=%s
                             GROUP BY o.OrderID ORDER BY o.OrderDate DESC, o.OrderID DESC''',(session['cid'],))
            else:
                c.execute('''SELECT o.OrderID,o.OrderDate,o.PaymentMethod,o.Status,
                                    c.Name AS CustomerName,b.Location AS BranchName,
                                    COALESCE(SUM(oi.Subtotal),0) AS Total
                             FROM SalesOrder o
                             LEFT JOIN Customer c ON o.CustomerID=c.CustomerID
                             LEFT JOIN Branch b ON o.BranchID=b.BranchID
                             LEFT JOIN OrderItem oi ON o.OrderID=oi.OrderID
                             GROUP BY o.OrderID ORDER BY o.OrderDate DESC, o.OrderID DESC LIMIT 500''')
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/orders/<int:oid>/items')
@login_required()
def api_order_items(oid):
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('SELECT CustomerID FROM SalesOrder WHERE OrderID=%s',(oid,))
            order = c.fetchone()
            if not order: return err('Order not found',404)
            if session['role'] == 'customer' and order['CustomerID'] != session.get('cid'):
                return err('Access denied',403)
            c.execute('''SELECT oi.*,p.Name AS ProductName FROM OrderItem oi
                         JOIN Product p ON oi.ProductID=p.ProductID WHERE oi.OrderID=%s''',(oid,))
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/orders/<int:oid>/cancel', methods=['POST'])
@login_required()
def api_cancel_order(oid):
    """Cancel an order and restore inventory."""
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            # Always fetch BranchID so inventory restore targets the correct branch
            c.execute('SELECT CustomerID,Status,BranchID FROM SalesOrder WHERE OrderID=%s',(oid,))
            order = c.fetchone()
            if not order: return err('Order not found', 404)
            if order['Status'] == 'Cancelled': return err('Order is already cancelled')

            # Permission check: customers can only cancel their own orders
            if session['role'] == 'customer':
                if order['CustomerID'] != session.get('cid'): return err('Access denied', 403)

            # Restore inventory
            c.execute('SELECT ProductID,Qty FROM OrderItem WHERE OrderID=%s',(oid,))
            items = c.fetchall()
            for item in items:
                c.execute('''UPDATE BranchInventory SET QuantityInStock=QuantityInStock+%s
                             WHERE ProductID=%s AND BranchID=%s''',
                          (item['Qty'],item['ProductID'],order['BranchID']))
                c.execute('UPDATE Product SET Quantity=Quantity+%s WHERE ProductID=%s',
                          (item['Qty'],item['ProductID']))

            c.execute("UPDATE SalesOrder SET Status='Cancelled' WHERE OrderID=%s",(oid,))
            conn.commit()
            return ok(msg='Order cancelled and stock restored')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

@app.route('/api/orders', methods=['POST'])
@login_required()
def api_create_order():
    d     = request.json or {}
    items = d.get('items',[])
    if not items: return err('Add at least one item')

    cid      = session.get('cid') if session['role']=='customer' else d.get('customerID') or None
    try:
        bid = int(d.get('branchID',1))
    except (ValueError, TypeError):
        return err('Invalid branch')
    payment  = d.get('paymentMethod','Cash')
    if payment not in ('Cash', 'Card', 'Insurance'):
        return err('Invalid payment method')

    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            discount = 0
            if cid:
                c.execute('''SELECT i.Coverage FROM Customer c
                             LEFT JOIN Insurance i ON c.InsuranceID=i.InsuranceID
                             WHERE c.CustomerID=%s''',(cid,))
                customer_insurance = c.fetchone()
                if customer_insurance and customer_insurance['Coverage'] is not None:
                    discount = float(customer_insurance['Coverage'])

            # Validate items list for duplicates
            seen_pids = set()
            for item in items:
                pid = int(item['productID'])
                if pid in seen_pids: return err('Duplicate product in order')
                seen_pids.add(pid)
                qty = int(item['quantity'])
                if qty <= 0: return err('Quantity must be at least 1')

            # Stock validation
            for item in items:
                pid = int(item['productID'])
                qty = int(item['quantity'])
                c.execute('SELECT QuantityInStock FROM BranchInventory WHERE ProductID=%s AND BranchID=%s',(pid,bid))
                inv = c.fetchone()
                if not inv:
                    c.execute('SELECT Name,Quantity FROM Product WHERE ProductID=%s',(pid,))
                    p2 = c.fetchone()
                    if not p2 or p2['Quantity'] < qty:
                        nm = p2['Name'] if p2 else f'Product #{pid}'
                        return err(f"'{nm}' is out of stock at this branch.")
                elif inv['QuantityInStock'] < qty:
                    c.execute('SELECT Name FROM Product WHERE ProductID=%s',(pid,))
                    nm = c.fetchone()['Name']
                    return err(f"Not enough '{nm}'. Available: {inv['QuantityInStock']}")

            # Create order header
            c.execute('INSERT INTO SalesOrder(CustomerID,BranchID,OrderDate,PaymentMethod,Status) VALUES(%s,%s,CURDATE(),%s,"Completed")',
                      (cid,bid,payment))
            oid = c.lastrowid

            # Insert items + deduct inventory
            for item in items:
                pid  = int(item['productID'])
                qty  = int(item['quantity'])
                disc = discount

                c.execute('SELECT Price FROM Product WHERE ProductID=%s',(pid,))
                row = c.fetchone()
                if not row: conn.rollback(); return err(f'Product #{pid} not found')
                price = float(row['Price'])

                c.execute('INSERT INTO OrderItem(OrderID,ProductID,Qty,UnitPrice,Discount) VALUES(%s,%s,%s,%s,%s)',
                          (oid,pid,qty,price,disc))

                c.execute('''UPDATE BranchInventory SET QuantityInStock=GREATEST(0,QuantityInStock-%s)
                             WHERE ProductID=%s AND BranchID=%s''',(qty,pid,bid))
                c.execute('UPDATE Product SET Quantity=GREATEST(0,Quantity-%s) WHERE ProductID=%s',(qty,pid))

            conn.commit()
            return ok(msg='Order placed successfully!', id=oid)
    except (ValueError, KeyError) as e:
        conn.rollback(); return err(f'Invalid data: {e}')
    except pymysql.Error as e:
        conn.rollback(); return err(str(e))
    finally: conn.close()

# ══════════════════════════════════════════════════════════════
#  API — REPORTS
# ══════════════════════════════════════════════════════════════
@app.route('/api/reports/summary')
@login_required(role='manager')
def api_summary():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            def one(q,*a):
                c.execute(q,a); r=c.fetchone(); return list(r.values())[0] if r else 0
            return jsonify(dict(
                products   = one('SELECT COUNT(*) FROM Product'),
                customers  = one('SELECT COUNT(*) FROM Customer'),
                branches   = one('SELECT COUNT(*) FROM Branch'),
                orders     = one('SELECT COUNT(*) FROM SalesOrder'),
                pharmacists= one('SELECT COUNT(*) FROM Pharmacist'),
                revenue    = float(one('SELECT COALESCE(SUM(Subtotal),0) FROM OrderItem oi JOIN SalesOrder o ON oi.OrderID=o.OrderID WHERE o.OrderDate>=DATE_SUB(CURDATE(),INTERVAL 30 DAY)')),
                lowStock   = one('SELECT COUNT(*) FROM (SELECT ProductID FROM BranchInventory GROUP BY ProductID HAVING SUM(QuantityInStock)<20) x'),
                expiring   = one('SELECT COUNT(*) FROM Product WHERE Expiry BETWEEN CURDATE() AND DATE_ADD(CURDATE(),INTERVAL 30 DAY)'),
            ))
    finally: conn.close()

@app.route('/api/reports/expiring')
@login_required(role='manager')
def api_expiring():
    days = int(request.args.get('days',30))
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''SELECT p.ProductID,p.Name,p.Category,p.Expiry,
                                COALESCE(SUM(bi.QuantityInStock),0) AS TotalStock,
                                GROUP_CONCAT(b.Location SEPARATOR ', ') AS Branches
                         FROM Product p
                         LEFT JOIN BranchInventory bi ON p.ProductID=bi.ProductID
                         LEFT JOIN Branch b ON bi.BranchID=b.BranchID
                         WHERE p.Expiry BETWEEN CURDATE() AND DATE_ADD(CURDATE(),INTERVAL %s DAY)
                         GROUP BY p.ProductID ORDER BY p.Expiry''',(days,))
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/reports/lowstock')
@login_required(role='manager')
def api_lowstock():
    t = int(request.args.get('threshold',20))
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''SELECT p.ProductID,p.Name,p.Category,
                                SUM(bi.QuantityInStock) AS TotalStock,
                                GROUP_CONCAT(b.Location SEPARATOR ', ') AS Branches
                         FROM Product p JOIN BranchInventory bi ON p.ProductID=bi.ProductID
                         JOIN Branch b ON bi.BranchID=b.BranchID
                         GROUP BY p.ProductID HAVING TotalStock<%s ORDER BY TotalStock''',(t,))
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/reports/top_products')
@login_required(role='manager')
def api_top_products():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''SELECT p.Name,p.Category,SUM(oi.Qty) AS TotalSold,SUM(oi.Subtotal) AS Revenue
                         FROM OrderItem oi JOIN Product p ON oi.ProductID=p.ProductID
                         GROUP BY p.ProductID ORDER BY Revenue DESC LIMIT 10''')
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/reports/branch_perf')
@login_required(role='manager')
def api_branch_perf():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''SELECT b.Location,COUNT(DISTINCT o.OrderID) AS Orders,
                                COALESCE(SUM(oi.Subtotal),0) AS Revenue,
                                COUNT(DISTINCT o.CustomerID) AS Customers
                         FROM Branch b
                         LEFT JOIN SalesOrder o ON b.BranchID=o.BranchID
                           AND o.OrderDate>=DATE_SUB(CURDATE(),INTERVAL 3 MONTH)
                         LEFT JOIN OrderItem oi ON o.OrderID=oi.OrderID
                         GROUP BY b.BranchID ORDER BY Revenue DESC''')
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/reports/cat_revenue')
@login_required(role='manager')
def api_cat_revenue():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''SELECT p.Category,SUM(oi.Subtotal) AS Revenue
                         FROM OrderItem oi JOIN Product p ON oi.ProductID=p.ProductID
                         GROUP BY p.Category ORDER BY Revenue DESC LIMIT 8''')
            return jsonify(c.fetchall())
    finally: conn.close()

# ── lookup helpers ─────────────────────────────────────────────
@app.route('/api/lookup/branches')
@login_required()
def lk_branches():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('SELECT BranchID,Location FROM Branch ORDER BY Location')
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/lookup/suppliers')
@login_required()
def lk_suppliers():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('SELECT SupplierID,Name FROM Supplier ORDER BY Name')
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/lookup/insurance')
@login_required()
def lk_insurance():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('SELECT InsuranceID,Company,Coverage FROM Insurance ORDER BY Company')
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/lookup/products')
@login_required()
def lk_products():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('SELECT ProductID,Name,Price,Quantity,RxRequired FROM Product ORDER BY Name')
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/session')
def api_session():
    if 'uid' not in session: return jsonify({'loggedIn':False})
    return jsonify({'loggedIn':True,'role':session['role'],'name':session['name'],'email':session['email']})

@app.route('/api/branches/map')
@login_required(role='manager')
def api_branches_map():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''
                SELECT b.BranchID, b.Location, b.Phone, b.Latitude, b.Longitude,
                       e.Name AS ManagerName,
                       COUNT(DISTINCT ph.PharmacistID) AS PharmacistCount,
                       COALESCE(SUM(bi.QuantityInStock),0) AS TotalStock,
                       COUNT(DISTINCT so.OrderID) AS TotalOrders,
                       COALESCE(SUM(oi.Subtotal),0) AS TotalRevenue
                FROM Branch b
                LEFT JOIN Manager m ON b.ManagerID=m.ManagerID
                LEFT JOIN Employee e ON m.ManagerID=e.EmployeeID
                LEFT JOIN Employee emp ON emp.BranchID=b.BranchID AND emp.Type='pharmacist'
                LEFT JOIN Pharmacist ph ON emp.EmployeeID=ph.PharmacistID
                LEFT JOIN BranchInventory bi ON b.BranchID=bi.BranchID
                LEFT JOIN SalesOrder so ON b.BranchID=so.BranchID
                LEFT JOIN OrderItem oi ON so.OrderID=oi.OrderID
                GROUP BY b.BranchID
                ORDER BY b.Location
            ''')
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/orders/recent')
@login_required(role='manager')
def api_recent_orders():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''
                SELECT o.OrderID, o.OrderDate, o.PaymentMethod, o.Status,
                       c.Name AS CustomerName, b.Location AS BranchName,
                       COALESCE(SUM(oi.Subtotal),0) AS Total
                FROM SalesOrder o
                LEFT JOIN Customer c ON o.CustomerID=c.CustomerID
                LEFT JOIN Branch b ON o.BranchID=b.BranchID
                LEFT JOIN OrderItem oi ON o.OrderID=oi.OrderID
                GROUP BY o.OrderID
                ORDER BY o.OrderDate DESC, o.OrderID DESC
                LIMIT 10
            ''')
            return jsonify(c.fetchall())
    finally: conn.close()

@app.route('/api/reports/trends')
@login_required(role='manager')
def api_trends():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''
                SELECT DATE_FORMAT(o.OrderDate,'%Y-%m') AS Month,
                       COUNT(DISTINCT o.OrderID) AS Orders,
                       COALESCE(SUM(oi.Subtotal),0) AS Revenue
                FROM SalesOrder o
                LEFT JOIN OrderItem oi ON o.OrderID=oi.OrderID
                WHERE o.OrderDate >= DATE_SUB(CURDATE(), INTERVAL 12 MONTH)
                  AND o.Status != 'Cancelled'
                GROUP BY DATE_FORMAT(o.OrderDate,'%Y-%m')
                ORDER BY Month ASC
            ''')
            return jsonify(c.fetchall())
    finally: conn.close()

# ── Customer order stats ───────────────────────────────────────
@app.route('/api/my-stats')
@login_required(role='customer')
def api_my_stats():
    conn = db()
    if not conn: return err('DB',500)
    try:
        with conn.cursor() as c:
            c.execute('''SELECT COUNT(*) AS total_orders,
                                COALESCE(SUM(oi.Subtotal),0) AS total_spent,
                                MAX(o.OrderDate) AS last_order
                         FROM SalesOrder o
                         LEFT JOIN OrderItem oi ON o.OrderID=oi.OrderID
                         WHERE o.CustomerID=%s AND o.Status!='Cancelled' ''',(session['cid'],))
            return jsonify(c.fetchone())
    finally: conn.close()

# ── 404 handler ────────────────────────────────────────────────
@app.errorhandler(404)
def not_found(e):
    if request.path.startswith('/api/'):
        return jsonify({'success':False,'message':'Endpoint not found'}), 404
    return redirect(url_for('home'))

@app.errorhandler(500)
def server_error(e):
    if request.path.startswith('/api/'):
        return jsonify({'success':False,'message':'Internal server error'}), 500
    return redirect(url_for('home'))

@app.route('/api/public/branches')
def public_branches():
    """Public endpoint used only during signup to list branches."""
    conn = db()
    if not conn: return jsonify([])
    try:
        with conn.cursor() as c:
            c.execute('SELECT BranchID,Location FROM Branch ORDER BY Location')
            return jsonify(c.fetchall())
    finally: conn.close()

if __name__ == '__main__':
    debug = os.environ.get('FLASK_DEBUG','0') == '1'
    app.run(debug=debug, host='0.0.0.0', port=5000)
