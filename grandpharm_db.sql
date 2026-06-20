-- ============================================================
-- GrandPharm Full-Stack DB  —  run this ONCE in MySQL
-- ============================================================
DROP DATABASE IF EXISTS GrandPharmDB;
CREATE DATABASE GrandPharmDB CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE GrandPharmDB;

-- ── core tables with no FK deps ──────────────────────────────
CREATE TABLE Branch (
  BranchID    INT AUTO_INCREMENT PRIMARY KEY,
  Location    VARCHAR(100) NOT NULL,
  Phone       VARCHAR(50)  NOT NULL,
  ManagerID   INT NULL,
  Latitude    DECIMAL(10,6),
  Longitude   DECIMAL(10,6)
);

CREATE TABLE Users (
  UserID        INT AUTO_INCREMENT PRIMARY KEY,
  Email         VARCHAR(255) NOT NULL UNIQUE,
  PasswordHash  VARCHAR(255) NOT NULL,
  Role          ENUM('customer','manager') NOT NULL,
  FullName      VARCHAR(100) NOT NULL,
  CreatedAt     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE Supplier (
  SupplierID INT AUTO_INCREMENT PRIMARY KEY,
  Name       VARCHAR(100) NOT NULL,
  Email      VARCHAR(100),
  Phone      VARCHAR(30)  NOT NULL,
  Address    VARCHAR(255),
  Drugs      VARCHAR(500)
);

CREATE TABLE Insurance (
  InsuranceID INT AUTO_INCREMENT PRIMARY KEY,
  Company     VARCHAR(255) NOT NULL,
  Coverage    DECIMAL(5,2) NOT NULL DEFAULT 0,
  Phone       VARCHAR(30),
  Email       VARCHAR(100)
);

-- ── employee / manager / pharmacist ──────────────────────────
CREATE TABLE Employee (
  EmployeeID   INT AUTO_INCREMENT PRIMARY KEY,
  Name         VARCHAR(100) NOT NULL,
  Salary       DECIMAL(10,2) NOT NULL,
  HireDate     DATE NOT NULL,
  Phone        VARCHAR(30) NOT NULL,
  Email        VARCHAR(100) UNIQUE,
  Address      VARCHAR(255),
  BranchID     INT NOT NULL,
  Type         ENUM('pharmacist','manager') NOT NULL,
  UserID       INT NULL,
  FOREIGN KEY (BranchID) REFERENCES Branch(BranchID) ON DELETE RESTRICT,
  FOREIGN KEY (UserID)   REFERENCES Users(UserID)    ON DELETE SET NULL
);

CREATE TABLE Manager (
  ManagerID    INT PRIMARY KEY,
  OfficeNumber VARCHAR(30) NOT NULL,
  FOREIGN KEY (ManagerID) REFERENCES Employee(EmployeeID) ON DELETE CASCADE
);

ALTER TABLE Branch ADD CONSTRAINT fk_branch_mgr
  FOREIGN KEY (ManagerID) REFERENCES Manager(ManagerID) ON DELETE SET NULL;

CREATE TABLE Pharmacist (
  PharmacistID  INT PRIMARY KEY,
  LicenseNumber VARCHAR(50) NOT NULL UNIQUE,
  FOREIGN KEY (PharmacistID) REFERENCES Employee(EmployeeID) ON DELETE CASCADE
);

-- ── product ──────────────────────────────────────────────────
CREATE TABLE Product (
  ProductID   INT AUTO_INCREMENT PRIMARY KEY,
  Name        VARCHAR(100) NOT NULL,
  Category    VARCHAR(50),
  Price       DECIMAL(10,2) NOT NULL,
  Quantity    INT DEFAULT 0,
  Expiry      DATE,
  RxRequired  ENUM('Yes','No') DEFAULT 'No',
  Instructions VARCHAR(500),
  SupplierID  INT NULL,
  FOREIGN KEY (SupplierID) REFERENCES Supplier(SupplierID) ON DELETE SET NULL
);

-- ── customer ─────────────────────────────────────────────────
CREATE TABLE Customer (
  CustomerID  INT AUTO_INCREMENT PRIMARY KEY,
  Name        VARCHAR(100) NOT NULL,
  DOB         DATE,
  Phone       VARCHAR(30),
  Email       VARCHAR(100),
  Address     VARCHAR(255),
  Gender      VARCHAR(10),
  Medical     VARCHAR(500),
  InsuranceID INT NULL,
  UserID      INT NULL,
  FOREIGN KEY (InsuranceID) REFERENCES Insurance(InsuranceID) ON DELETE SET NULL,
  FOREIGN KEY (UserID)      REFERENCES Users(UserID)          ON DELETE SET NULL
);

-- ── inventory ─────────────────────────────────────────────────
CREATE TABLE BranchInventory (
  ProductID       INT NOT NULL,
  BranchID        INT NOT NULL,
  QuantityInStock INT NOT NULL DEFAULT 0,
  OrderDate       DATE,
  PRIMARY KEY (ProductID, BranchID),
  FOREIGN KEY (ProductID) REFERENCES Product(ProductID) ON DELETE CASCADE,
  FOREIGN KEY (BranchID)  REFERENCES Branch(BranchID)  ON DELETE CASCADE
);

-- ── sales ─────────────────────────────────────────────────────
CREATE TABLE SalesOrder (
  OrderID       INT AUTO_INCREMENT PRIMARY KEY,
  CustomerID    INT NULL,
  BranchID      INT NULL,
  OrderDate     DATE NOT NULL,
  PaymentMethod VARCHAR(50),
  Status        ENUM('Pending','Completed','Cancelled') DEFAULT 'Completed',
  FOREIGN KEY (CustomerID) REFERENCES Customer(CustomerID) ON DELETE SET NULL,
  FOREIGN KEY (BranchID)   REFERENCES Branch(BranchID)    ON DELETE SET NULL
);

CREATE TABLE OrderItem (
  OrderID   INT NOT NULL,
  ProductID INT NOT NULL,
  Qty       INT NOT NULL,
  UnitPrice DECIMAL(10,2) NOT NULL,
  Discount  DECIMAL(5,2)  DEFAULT 0,
  Subtotal  DECIMAL(10,2) GENERATED ALWAYS AS (Qty * UnitPrice * (1 - Discount/100)) STORED,
  PRIMARY KEY (OrderID, ProductID),
  FOREIGN KEY (OrderID)   REFERENCES SalesOrder(OrderID)  ON DELETE CASCADE,
  FOREIGN KEY (ProductID) REFERENCES Product(ProductID)   ON DELETE RESTRICT
);

-- ============================================================
-- SEED DATA
-- ============================================================

-- Branches (no ManagerID yet)
INSERT INTO Branch (Location,Phone,Latitude,Longitude) VALUES
('Central Ramallah Branch','02-1234567',31.9022,35.2034),
('Al-Bireh Main Branch','02-2424242',31.9157,35.2217),
('Nablus Downtown Branch','09-2345678',32.2211,35.2544),
('Hebron Old City Branch','02-2212345',31.5238,35.0946),
('Gaza City Branch','08-2876543',31.5017,34.4669),
('Jerusalem Branch','02-6281234',31.7857,35.2007),
('Bethlehem Main Branch','02-2745678',31.7054,35.2025);

-- Suppliers
INSERT INTO Supplier(Name,Email,Phone,Address,Drugs) VALUES
('Al-Quds Medical Supplies','contact@alquds.ps','+970-2-2971234','Al-Bireh','Paracetamol,Ibuprofen,Amoxicillin'),
('Ramallah Pharma Dist.','info@rmpharma.ps','+970-2-2985678','Al-Masyoun','Metformin,Atorvastatin,Salbutamol'),
('Nablus Health Traders','sales@nbhealth.ps','+970-9-2348765','Al-Jenin St','Azithromycin,Lisinopril,Insulin'),
('Hebron Care Supplies','support@hebroncare.ps','+970-2-2213456','Old City','Prednisone,Clopidogrel'),
('Bethlehem Pharma Co.','bth@pharmaco.ps','+970-2-2741122','Manger Square','Ciprofloxacin,Losartan');

-- Insurance
INSERT INTO Insurance(Company,Coverage,Phone,Email) VALUES
('National Health Palestine',90,'+970-2-2976543','info@nhp.ps'),
('Al-Amal Medical Insurance',75,'+970-8-2865432','support@alamal.ps'),
('PalCare Health Plan',80,'+970-9-2567890','service@palcare.ps'),
('Al-Wataniya Health',70,'+970-2-2987654','contact@wataniya.ps'),
('Al-Shifa Medical Coverage',85,'+970-8-2876543','help@shifa.ps');

-- Products
INSERT INTO Product(Name,Category,Price,Quantity,Expiry,RxRequired,Instructions,SupplierID) VALUES
('Paracetamol 500mg','Pain Relief',5.50,200,'2027-06-30','No','Take 1-2 tablets every 4-6 hrs',1),
('Amoxicillin 500mg','Antibiotic',18.75,120,'2026-09-30','Yes','Take 1 capsule every 8 hrs for 7 days',1),
('Metformin 850mg','Diabetes',12.00,150,'2026-11-30','Yes','Take 1 tablet twice daily with meals',2),
('Omeprazole 20mg','Acid Reducer',12.99,100,'2027-03-31','No','Take 1 capsule daily before breakfast',1),
('Ibuprofen 400mg','Pain Relief',7.25,180,'2027-05-31','No','Take 1 tablet every 6-8 hrs with food',1),
('Atorvastatin 20mg','Cholesterol',24.50,80,'2026-08-31','Yes','Take 1 tablet daily at bedtime',2),
('Salbutamol Inhaler','Respiratory',35.00,60,'2026-05-31','Yes','Inhale 1-2 puffs as needed',2),
('Lisinopril 10mg','Blood Pressure',9.99,90,'2026-07-31','Yes','Take 1 tablet daily in the morning',3),
('Diclofenac 50mg','Pain Relief',8.75,75,'2026-09-30','No','Take 1 tablet 2-3 times daily with food',3),
('Insulin Glargine','Diabetes',45.00,40,'2026-11-30','Yes','Inject 10 units subcutaneously at bedtime',3),
('Azithromycin 500mg','Antibiotic',22.00,65,'2026-10-31','Yes','Take 1 tablet daily for 3 days',3),
('Ciprofloxacin 500mg','Antibiotic',19.50,55,'2026-08-31','Yes','Take 1 tablet twice daily for 7 days',5),
('Loratadine 10mg','Antihistamine',8.50,120,'2027-01-31','No','Take 1 tablet daily',1),
('Prednisone 5mg','Steroid',11.25,70,'2026-09-30','Yes','Take as directed by physician',4),
('Clopidogrel 75mg','Blood Thinner',32.99,45,'2026-10-31','Yes','Take 1 tablet daily',4),
('Vitamin C 1000mg','Vitamins',4.50,250,'2027-12-31','No','Take 1 tablet daily',1),
('Vitamin D3 5000IU','Vitamins',8.00,130,'2027-10-31','No','Take 1 capsule daily',2),
('Omega-3 Fish Oil','Supplements',15.00,90,'2027-08-31','No','Take 2 capsules daily with meals',2),
('Zinc 50mg','Vitamins',3.75,8,'2027-11-30','No','Take 1 tablet daily — LOW STOCK',1),
('Cetirizine 10mg','Antihistamine',6.99,140,'2027-04-30','No','Take 1 tablet daily at bedtime',1);

-- Employees: managers first (7 for 7 branches)
INSERT INTO Employee(Name,Salary,HireDate,Phone,Email,Address,BranchID,Type) VALUES
('Omar Al-Faruq',3500,'2018-06-10','+970-59-1122334','omar.m@grandpharm.ps','Ramallah',1,'manager'),
('Layla Hamdan',3700,'2019-03-15','+970-59-2233445','layla.m@grandpharm.ps','Al-Bireh',2,'manager'),
('Tariq Nabulsi',3600,'2020-01-20','+970-59-3344556','tariq.m@grandpharm.ps','Nablus',3,'manager'),
('Nadia Salameh',3400,'2021-07-05','+970-59-4455667','nadia.m@grandpharm.ps','Hebron',4,'manager'),
('Karim Jaber',3550,'2019-11-12','+970-59-5566778','karim.m@grandpharm.ps','Gaza',5,'manager'),
('Sami Khalidi',3650,'2020-05-10','+970-59-6677889','sami.m@grandpharm.ps','Jerusalem',6,'manager'),
('Dina Barakat',3500,'2021-09-01','+970-59-7788990','dina.m@grandpharm.ps','Bethlehem',7,'manager');

INSERT INTO Manager(ManagerID,OfficeNumber) VALUES(1,'RAM-101'),(2,'ALB-201'),(3,'NAB-301'),(4,'HEB-401'),(5,'GAZ-501'),(6,'JER-601'),(7,'BTH-701');
UPDATE Branch SET ManagerID=1 WHERE BranchID=1;
UPDATE Branch SET ManagerID=2 WHERE BranchID=2;
UPDATE Branch SET ManagerID=3 WHERE BranchID=3;
UPDATE Branch SET ManagerID=4 WHERE BranchID=4;
UPDATE Branch SET ManagerID=5 WHERE BranchID=5;
UPDATE Branch SET ManagerID=6 WHERE BranchID=6;
UPDATE Branch SET ManagerID=7 WHERE BranchID=7;

-- Pharmacists
INSERT INTO Employee(Name,Salary,HireDate,Phone,Email,Address,BranchID,Type) VALUES
('Dr. Mahmoud Al-Hashimi',2500,'2020-05-15','+970-59-6677889','mahmoud.p@grandpharm.ps','Ramallah',1,'pharmacist'),
('Dr. Fatima Nasser',2300,'2021-02-20','+970-59-7788990','fatima.p@grandpharm.ps','Gaza',5,'pharmacist'),
('Dr. Khalid Abu Warda',2400,'2019-11-10','+970-59-8899001','khalid.p@grandpharm.ps','Hebron',4,'pharmacist'),
('Dr. Samir Khoury',2600,'2021-06-18','+970-59-5533445','samir.p@grandpharm.ps','Ramallah',1,'pharmacist'),
('Dr. Hala Zaqout',2450,'2020-09-25','+970-59-4444332','hala.p@grandpharm.ps','Gaza',5,'pharmacist');
INSERT INTO Pharmacist(PharmacistID,LicenseNumber) VALUES(8,'PAL-12345'),(9,'PAL-67890'),(10,'PAL-54321'),(11,'PAL-11223'),(12,'PAL-44556');

-- Inventory
INSERT INTO BranchInventory(ProductID,BranchID,QuantityInStock,OrderDate) VALUES
(1,1,50,'2025-01-10'),(2,1,30,'2025-01-10'),(3,1,25,'2025-01-10'),(4,1,20,'2025-01-10'),
(5,2,40,'2025-01-15'),(6,2,15,'2025-01-15'),(13,2,30,'2025-01-15'),
(7,3,10,'2025-02-01'),(8,3,35,'2025-02-01'),
(9,4,20,'2025-02-05'),(10,4,8,'2025-02-05'),
(11,5,25,'2025-02-10'),(12,5,18,'2025-02-10'),
(16,1,80,'2025-03-01'),(17,1,50,'2025-03-01'),(18,1,35,'2025-03-01'),
(19,2,8,'2025-03-01'),(20,2,50,'2025-03-01'),
(1,3,30,'2025-03-05'),(5,3,25,'2025-03-05'),(13,3,40,'2025-03-05'),
(14,4,15,'2025-03-05'),(15,4,12,'2025-03-05'),
(16,5,40,'2025-03-10'),(20,5,25,'2025-03-10');

-- Sample sales
INSERT INTO SalesOrder(CustomerID,BranchID,OrderDate,PaymentMethod,Status) VALUES
(NULL,1,'2025-03-01','Cash','Completed'),
(NULL,2,'2025-03-05','Card','Completed'),
(NULL,3,'2025-03-10','Insurance','Completed'),
(NULL,1,'2025-03-15','Cash','Completed'),
(NULL,1,'2025-03-20','Cash','Completed');

INSERT INTO OrderItem(OrderID,ProductID,Qty,UnitPrice,Discount) VALUES
(1,1,2,5.50,0),(1,4,1,12.99,0),
(2,6,1,24.50,10),
(3,7,1,35.00,0),
(4,1,3,5.50,0),(4,5,2,7.25,5),
(5,13,2,8.50,0);
