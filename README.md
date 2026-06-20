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
Copy `.env.example` to `.env` and fill in your own values (never commit `.env`):
```bash
cp .env.example .env
```
```
SECRET_KEY=replace-with-a-long-random-string
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your-mysql-password
DB_NAME=GrandPharmDB
```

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

### Technical Fixes Applied
- `login.html` uses public `/api/public/branches` endpoint during signup (was calling auth-guarded route → 401 error)
- Insurance module: added **Edit** functionality (was missing; only Add/Delete existed)
- Order cancellation: new `POST /api/orders/<id>/cancel` endpoint with inventory restoration
- Customer stats: new `/api/my-stats` endpoint (previously fetched ALL orders for stats — inefficient)
- Product delete: blocks deletion if product has order history (prevents DB constraint errors)
- Branch delete: blocks deletion if branch has employees assigned
- Pharmacist add: checks for duplicate license number before inserting
- `session.clear()` on login (was missing — stale session data from prior login could persist)
- Email normalized to lowercase on signup and login
- Password minimum length (8 chars) enforced on signup
- Insurance coverage validation (0–100 range) added server-side
- `api_suppliers` search extended to include email field
- Trends query excludes cancelled orders from revenue figures
- `autocommit=False` set explicitly in DB config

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
    ├── insurance.html        Insurance plans — add/edit/delete ✓
    ├── inventory.html        Branch stock levels
    ├── reports.html          Analytics dashboard
    ├── shop.html             Patient medication shop + cart
    ├── my_orders.html        Patient order history + cancel ✓
    └── my_profile.html       Patient profile & insurance + stats ✓
```
