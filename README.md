# 🛠️ Repair Shop & Service Center Management System

A bilingual (**English / العربية** with automatic **LTR / RTL** switching) operational management web application built with **Python**, **SQLite**, **Streamlit**, and **Pandas** for managing repair tickets, tracking device progress, auditing spare parts inventory, and generating customer receipts & notifications.

## ✨ Key Features
- **Customer Repair Tracker:** Look up repair status by tracking code (e.g., `REP-1001`) with a progress bar, technician notes, spare parts breakdown, and downloadable receipt.
- **New Repair Ticket Intake:** Register devices, customer contact info, issue descriptions, initial diagnostic fees, and technician notes with automatic tracking code generation.
- **Ticket & Repair Management:** Search by code, customer name, phone, or device; filter by status; update status & technician notes; assign spare parts with automatic stock deduction and cost calculation; view customer repair history; and generate WhatsApp/copyable customer updates.
- **Inventory, Audit Log & Analytics:** Track active repairs, delivered revenue, inventory valuation, and low-stock alerts; inspect the full inventory movement audit log (`INITIAL_STOCK`, `NEW_PART`, `RESTOCK`, `DEDUCTED`); export CSV reports; and customize shop name and currency.

## 🧱 Project Structure
```text
repair_system/
├── app.py              # Streamlit UI, localization & RTL/LTR layout
├── database.py         # SQLite schema, migrations, seed data & tracking code generator
├── operations.py       # Business logic, audit logging, receipts & notifications
├── translations.py     # English & Arabic UI dictionaries
└── repair_shop_en.db   # SQLite database (auto-generated on run)
🚀 How to Run Locally
1.Install dependencies:
pip install streamlit pandas

2.Run the application:
streamlit run app.py
(Or on Windows: py -m streamlit run app.py)

3.Sample Tracking Codes to Test:
REP-1001, REP-1002, REP-1003