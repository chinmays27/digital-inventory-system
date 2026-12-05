# Digital Inventory and Sales Management System

A full-stack web application built with **Python (Flask)**, **MySQL 8**, **Bootstrap 5**, **JavaScript**, and **Chart.js** for small retail shops and local vendors to manage inventory, billing, stock alerts, and profit/loss analytics.

## Features
- **Authentication & Role-Based Access:** Secure login/logout with Werkzeug salted password hashing, route protection (`@login_required`, `@admin_required`), and Admin User Management.
- **Interactive Dashboard:** Live KPI cards (total products, stock, low-stock count, daily/monthly/total sales), recent transactions, low-stock panel, and Chart.js graphs.
- **Inventory Management:** Full CRUD (Add, View, Edit, Delete/Archive), SKU/Name/ID search, category filtering, category creation, and quick restocking.
- **Transactional Billing & Printable Invoices:** Dynamic multi-item bills, automatic price lookup, discount support, unique sequential invoice numbers (`INV-YYYYMMDD-XXXX`), MySQL ACID transactions (`FOR UPDATE`) to deduct stock safely, over-selling prevention, and print-optimized invoices.
- **Low-Stock Reminders & Audit Trail:** Automatic comparison against `min_stock_level`, out-of-stock warnings, live sidebar badge count, and `stock_movements` history (`INITIAL`, `RESTOCK`, `SALE`, `ADJUSTMENT`).
- **Sales Reports & Profit/Loss:** Daily, weekly, monthly, and custom date-range reports with COGS-based estimated profit/loss, best-selling products, and Chart.js comparisons.

## Tech Stack
- **Frontend:** HTML5, CSS3, JavaScript (ES6), Bootstrap 5.3, Chart.js 4.4
- **Backend:** Python 3, Flask 3, Werkzeug Security
- **Database:** MySQL 8 (`mysql-connector-python`, InnoDB)
- **Testing:** `pytest`

## Folder Structure
```text
digital_inventory_system/
├── app.py                  # Flask application factory & blueprint registration
├── config.py               # Loads environment settings from .env
├── database.py             # MySQL 8 connection helper & connectivity check
├── requirements.txt        # Python dependencies
├── schema.sql              # Normalized 7-table MySQL 8 schema + sample data
├── .env                    # Local DB credentials & Flask secret key
├── README.md               # Project documentation & setup guide
├── models/                 # Data access layer (MySQL SQL queries)
│   ├── __init__.py
│   ├── user.py
│   ├── product.py
│   └── sale.py
├── routes/                 # Flask Blueprints (controllers)
│   ├── __init__.py
│   ├── auth.py
│   ├── dashboard.py
│   ├── inventory.py
│   ├── billing.py
│   └── reports.py
├── templates/              # Jinja2 HTML5 templates
│   ├── base.html
│   ├── 404.html
│   ├── login.html
│   ├── users.html
│   ├── dashboard.html
│   ├── inventory.html
│   ├── add_product.html
│   ├── edit_product.html
│   ├── billing.html
│   ├── invoice.html
│   ├── low_stock.html
│   └── reports.html
├── static/
│   ├── css/style.css
│   └── js/script.js
└── tests/
    ├── test_inventory.py
    └── test_billing.py