import os
import sqlite3
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from openpyxl import Workbook
from io import BytesIO

def get_setting(key, default=""):
settings = {
"store_name": "Click & Collect",
"store_address": "123 rue exemple, 75000 Paris",
"store_phone": "01 23 24 22 22",
"store_email": "contact@panievert@gmail.com"
}
return settings.get(key, default)

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key-change-me-in-production-2026')
DATABASE = os.path.join(os.path.dirname(__file__), 'clickcollect.db')

def get_db():
conn = sqlite3.connect(DATABASE)
conn.row_factory = sqlite3.Row
return conn

def init_db():
db = get_db()
db.execute('''
CREATE TABLE IF NOT EXISTS products (
id INTEGER PRIMARY KEY AUTOINCREMENT,
name TEXT NOT NULL,
description TEXT,
price REAL NOT NULL,
stock INTEGER DEFAULT 0,
image TEXT
)
''')
db.execute('''
CREATE TABLE IF NOT EXISTS orders (
id INTEGER PRIMARY KEY AUTOINCREMENT,
customer_name TEXT NOT NULL,
customer_phone TEXT,
customer_email TEXT,
total REAL NOT NULL,
status TEXT DEFAULT 'en_attente',
pickup_time TEXT,
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
''')
db.execute('''
CREATE TABLE IF NOT EXISTS order_items (
id INTEGER PRIMARY KEY AUTOINCREMENT,
order_id INTEGER,
product_id INTEGER,
quantity INTEGER,
price REAL,
FOREIGN KEY (order_id) REFERENCES orders(id),
FOREIGN KEY (product_id) REFERENCES products(id)
)
''')
# Produits de démo
count = db.execute('SELECT COUNT(*) as c FROM products').fetchone()['c']
if count == 0:
demo_products = [
('Pain au chocolat', 'Délicieux pain au chocolat', 1.20, 50),
('Croissant', 'Croissant beurre', 1.00, 40),
('Baguette tradition', 'Baguette fraîche', 1.10, 30),
('Sandwich jambon beurre', 'Sandwich classique', 4.50, 25),
('Café expresso', 'Café serré', 1.80, 100),
('Tarte aux pommes', 'Part de tarte', 3.50, 15),
]
db.executemany(
'INSERT INTO products (name, description, price, stock) VALUES (?, ?, ?, ?)',
demo_products
)
db.commit()
db.close()

@app.route('/')
def index():
db = get_db()
products = db.execute('SELECT * FROM products WHERE stock > 0 ORDER BY name').fetchall()
db.close()
return render_template('index.html',
store_name=get_setting('store_name'),
store_address=get_setting('store_address'),
store_phone=get_setting('store_phone'),
store_email=get_setting('store_email'),
products=products)

@app.route('/order', methods=['GET', 'POST'])
def order():
if request.method == 'POST':
name = request.form.get('name', '').strip()
phone = request.form.get('phone', '').strip()
email = request.form.get('email', '').strip()

if not name or not phone:
flash('Nom et téléphone sont obligatoires', 'error')
return redirect(url_for('order'))

# Pour l'instant on enregistre une commande simple
db = get_db()
db.execute(
'INSERT INTO orders (customer_name, customer_phone, customer_email, total, status) VALUES (?, ?, ?, ?, ?)',
(name, phone, email, 0.0, 'en_attente')
)
db.commit()
db.close()

flash('Votre commande a été enregistrée ! Nous vous contacterons quand elle sera prête.', 'success')
return redirect(url_for('index'))

return render_template('order.html',
store_name=get_setting('store_name'))

@app.route('/admin')
def admin():
db = get_db()
orders = db.execute('SELECT * FROM orders ORDER BY created_at DESC').fetchall()
products = db.execute('SELECT * FROM products').fetchall()
db.close()
return render_template('admin.html', orders=orders, products=products)

if __name__ == '__main__':
init_db()
port = int(os.environ.get('PORT', 8080))
app.run(host='0.0.0.0', port=port)
