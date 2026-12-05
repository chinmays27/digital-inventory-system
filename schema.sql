-- ============================================================================
-- Digital Inventory and Sales Management System
-- Database Schema Script (MySQL 8)
-- ============================================================================

CREATE DATABASE IF NOT EXISTS inventory_sales_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE inventory_sales_db;

-- ----------------------------------------------------------------------------
-- 1. USERS TABLE: Stores shop owners (admin) and billing staff accounts
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(120) UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('admin', 'staff') NOT NULL DEFAULT 'staff',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 2. CATEGORIES TABLE: Organizes products into groups
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS categories (
    category_id INT AUTO_INCREMENT PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL UNIQUE,
    description VARCHAR(255) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 3. PRODUCTS TABLE: Core inventory items with prices and stock thresholds
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS products (
    product_id INT AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(50) UNIQUE NULL,
    product_name VARCHAR(150) NOT NULL,
    category_id INT NOT NULL,
    purchase_price DECIMAL(10, 2) NOT NULL,
    selling_price DECIMAL(10, 2) NOT NULL,
    quantity_in_stock INT NOT NULL DEFAULT 0,
    min_stock_level INT NOT NULL DEFAULT 5,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT fk_products_category
        FOREIGN KEY (category_id) REFERENCES categories(category_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,

    CONSTRAINT chk_purchase_price CHECK (purchase_price >= 0),
    CONSTRAINT chk_selling_price CHECK (selling_price >= 0),
    CONSTRAINT chk_quantity_in_stock CHECK (quantity_in_stock >= 0),
    CONSTRAINT chk_min_stock_level CHECK (min_stock_level >= 0),

    INDEX idx_products_name (product_name),
    INDEX idx_products_category (category_id),
    INDEX idx_products_stock (quantity_in_stock, min_stock_level)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 4. CUSTOMERS TABLE: Stores customer details for billing
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS customers (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_name VARCHAR(120) NOT NULL,
    phone VARCHAR(20) NULL,
    email VARCHAR(120) NULL,
    address VARCHAR(255) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_customers_name (customer_name),
    INDEX idx_customers_phone (phone)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 5. SALES TABLE: Stores invoice headers (one row per bill)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sales (
    sale_id INT AUTO_INCREMENT PRIMARY KEY,
    invoice_number VARCHAR(30) NOT NULL UNIQUE,
    customer_id INT NULL,
    customer_name VARCHAR(120) NOT NULL,
    user_id INT NOT NULL,
    subtotal DECIMAL(12, 2) NOT NULL,
    discount_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    tax_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    grand_total DECIMAL(12, 2) NOT NULL,
    payment_method ENUM('Cash', 'UPI', 'Card', 'Other') NOT NULL DEFAULT 'Cash',
    sale_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_sales_customer
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        ON DELETE SET NULL
        ON UPDATE CASCADE,

    CONSTRAINT fk_sales_user
        FOREIGN KEY (user_id) REFERENCES users(user_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,

    INDEX idx_sales_date (sale_date),
    INDEX idx_sales_customer (customer_id),
    INDEX idx_sales_user (user_id)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 6. SALE_ITEMS TABLE: Stores individual line items inside each bill
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sale_items (
    sale_item_id INT AUTO_INCREMENT PRIMARY KEY,
    sale_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL,
    purchase_price_at_sale DECIMAL(10, 2) NOT NULL,
    unit_price DECIMAL(10, 2) NOT NULL,
    line_total DECIMAL(12, 2) NOT NULL,

    CONSTRAINT fk_sale_items_sale
        FOREIGN KEY (sale_id) REFERENCES sales(sale_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT fk_sale_items_product
        FOREIGN KEY (product_id) REFERENCES products(product_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,

    CONSTRAINT chk_sale_item_qty CHECK (quantity > 0),

    INDEX idx_sale_items_sale (sale_id),
    INDEX idx_sale_items_product (product_id)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 7. STOCK_MOVEMENTS TABLE: Audit log of every stock increase or decrease
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS stock_movements (
    movement_id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    user_id INT NULL,
    movement_type ENUM('INITIAL', 'RESTOCK', 'SALE', 'ADJUSTMENT') NOT NULL,
    quantity_change INT NOT NULL,
    previous_quantity INT NOT NULL,
    new_quantity INT NOT NULL,
    reference_note VARCHAR(255) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_stock_movements_product
        FOREIGN KEY (product_id) REFERENCES products(product_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT fk_stock_movements_user
        FOREIGN KEY (user_id) REFERENCES users(user_id)
        ON DELETE SET NULL
        ON UPDATE CASCADE,

    INDEX idx_stock_movements_product (product_id),
    INDEX idx_stock_movements_date (created_at)
) ENGINE=InnoDB;

-- ============================================================================
-- SAMPLE DATA (Categories, Products, Customers, Initial Stock Movements)
-- ============================================================================

INSERT IGNORE INTO categories (category_name, description) VALUES
('Groceries', 'Daily food essentials, grains, and cooking items'),
('Electronics', 'Computer accessories, cables, and small gadgets'),
('Stationery', 'Notebooks, pens, and office supplies'),
('Beverages', 'Tea, coffee, and packaged drinks'),
('Personal Care', 'Soaps, shampoos, and hygiene products');

INSERT IGNORE INTO products (sku, product_name, category_id, purchase_price, selling_price, quantity_in_stock, min_stock_level) VALUES
('SKU-1001', 'Basmati Rice 1kg', 1, 85.00, 110.00, 40, 10),
('SKU-1002', 'Sunflower Oil 1L', 1, 125.00, 155.00, 6, 10),
('SKU-2001', 'Wireless Optical Mouse', 2, 320.00, 499.00, 15, 5),
('SKU-2002', 'USB-C Fast Charging Cable', 2, 110.00, 199.00, 3, 8),
('SKU-3001', 'A4 Ruled Notebook (200 Pages)', 3, 45.00, 75.00, 50, 15),
('SKU-3002', 'Blue Ballpoint Pens (Pack of 10)', 3, 60.00, 95.00, 0, 10),
('SKU-4001', 'Green Tea Box (25 Bags)', 4, 115.00, 160.00, 22, 8),
('SKU-5001', 'Herbal Shampoo 200ml', 5, 130.00, 185.00, 18, 6);

INSERT IGNORE INTO customers (customer_name, phone, email, address) VALUES
('Walk-in Customer', NULL, NULL, 'Store Counter'),
('Rahul Sharma', '9876543210', 'rahul@example.com', 'MG Road, Sector 4'),
('Priya Verma', '9811223344', 'priya@example.com', 'Park View Colony');

INSERT INTO stock_movements (product_id, user_id, movement_type, quantity_change, previous_quantity, new_quantity, reference_note)
SELECT p.product_id, NULL, 'INITIAL', p.quantity_in_stock, 0, p.quantity_in_stock, 'Initial sample inventory setup'
FROM products p
WHERE p.quantity_in_stock > 0
  AND NOT EXISTS (
      SELECT 1 FROM stock_movements sm WHERE sm.product_id = p.product_id
  );