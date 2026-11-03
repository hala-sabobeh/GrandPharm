# GrandPharm — Professional Pharmacy Management System
## COMP333 · Birzeit University · Full-Stack Edition

---

## Quick Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Load the database
In **MySQL Workbench**: File → Open SQL Script → `grandpharm_db.sql` → Run (⚡)

Or from PowerShell:
```powershell
cmd /c "mysql -u root -p < grandpharm_db.sql"
```

### 3. Configure environment variables
If `.env` does not exist yet, create it from the template, then add your own
settings. This local file is ignored by Git and must never be committed. Generate
a private Flask key and replace the example value before deployment:
```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```
Fill in your MySQL password and use the generated value for `SECRET_KEY`:
```
SECRET_KEY=replace-with-a-long-random-string
FLASK_DEBUG=0
SESSION_COOKIE_SECURE=0
MANAGER_SIGNUP_CODE=
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your-mysql-password
DB_NAME=GrandPharmDB
```
Manager account registration is disabled unless you set a private
`MANAGER_SIGNUP_CODE` in `.env`. Give that code only to authorized staff. For HTTPS
deployment, set `SESSION_COOKIE_SECURE=1`.

### 4. Create demo accounts
```bash
python create_accounts.py
```

### 5. Run
```bash
python app.py
```
Open **http://localhost:5000**

---

## Demo Videos

### Hala Sabobeh — Manager walkthrough

<video src="https://raw.githubusercontent.com/hala-sabobeh/GrandPharm/main/demos/hala-sabobeh-manager.mp4" controls preload="metadata" width="100%"></video>

### Reema Qashoo — Customer walkthrough

<video src="https://raw.githubusercontent.com/hala-sabobeh/GrandPharm/main/demos/reema-qashoo-customer.mp4" controls preload="metadata" width="100%"></video>

---

## Login Credentials

| Role     | Email                      | Password    |
|----------|---------------------------|-------------|
| Manager  | manager@grandpharm.ps     | Admin1234!  |
| Customer | customer@example.com      | customer123 |

---

## Features

### Manager Dashboard
- Live KPI cards (products, customers, branches, orders, revenue, alerts)
- Interactive Leaflet.js branch map across Palestine
- Revenue trend chart (last 12 months)
- Recent orders table
- Clinical alerts (low stock, expiring products)

### Manager CRUD Modules
- **Products** — Full add/edit/delete with category, Rx flag, expiry, supplier
- **Customers** — Patient records with insurance linkage
- **Orders** — New order creation, view items, cancel with inventory restore
- **Suppliers** — Supplier directory
- **Pharmacists** — Staff management with license numbers
- **Branches** — Branch network with geo-coordinates
- **Insurance** — Plans with coverage %, add/edit/delete
- **Inventory** — Branch-level stock management
- **Reports** — Stock alerts, expiry reports, revenue by category, branch performance

### Customer Portal
- **Shop** — Medication catalog with cart, insurance auto-discount at checkout
- **My Orders** — Order history with per-order item view + cancel
- **My Profile** — Personal info, medical history, insurance display, account stats

---

## File Structure

```
grandpharm_full_project/
├── app.py                   Flask backend + all API routes
├── grandpharm_db.sql         MySQL schema + seed data
├── create_accounts.py        Creates demo logins
├── requirements.txt
├── .env.example              Template for required environment variables
└── templates/
    ├── login.html            Split-panel login with role registration
    ├── base_manager.html     Manager layout (sidebar nav + shared JS)
    ├── base_customer.html    Customer layout (top nav + shared JS)
    ├── dashboard.html        KPIs + branch map + trends
    ├── products.html         Product catalog CRUD
    ├── customers.html        Patient records CRUD
    ├── orders.html           Sales orders + new order modal
    ├── suppliers.html        Supplier directory CRUD
    ├── pharmacists.html      Staff management CRUD
    ├── branches.html         Branch network CRUD
    ├── insurance.html        Insurance plans — add/edit/delete
    ├── inventory.html        Branch stock levels
    ├── reports.html          Analytics dashboard
    ├── shop.html             Patient medication shop + cart
    ├── my_orders.html        Patient order history + cancel
    └── my_profile.html       Patient profile & insurance + stats
```
