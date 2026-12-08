import os
import sqlite3
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from openpyxl import Workbook, load_workbook
from io import BytesIO

def get_setting(key, default=""):
   settings = {
       "store_name": "Click & collect",
       "store_address": "123 rue exeplmple",
       "store_phone": "01 23 24 22 22",
       "store_email": "contact@panievert@gmail.clom"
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
    conn = get_db()
    c = conn.cursor()
    c.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL,
            password TEXT NOT NULL,
            is_admin INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            sort_order INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_id INTEGER,
            name TEXT NOT NULL,
            description TEXT,
            price REAL NOT NULL,
            promo_price REAL,
            price_2kg REAL,
            stock REAL DEFAULT 0,
            unit TEXT DEFAULT 'kg',
            image TEXT,
            FOREIGN KEY (category_id) REFERENCES categories(id)
        );
        CREATE TABLE IF NOT EXISTS product_suggestions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            suggested_product_id INTEGER NOT NULL,
            message TEXT,
            FOREIGN KEY (product_id) REFERENCES products(id),
            FOREIGN KEY (suggested_product_id) REFERENCES products(id)
        );
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            status TEXT DEFAULT 'en_attente',
            pickup_date TEXT,
            pickup_slot TEXT,
            total REAL DEFAULT 0,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity REAL NOT NULL,
            price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id),
            FOREIGN KEY (product_id) REFERENCES products(id)
        );
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        );
    ''')
    # Ensure price_2kg column exists
    try:
        c.execute("ALTER TABLE products ADD COLUMN price_2kg REAL")
    except sqlite3.OperationalError:
        pass
    # Default settings
    defaults = {
        'available_days': '1,2,3,4,5,6',
        'open_time': '09:00',
        'close_time': '18:00',
        'slot_duration': '30',
        'store_name': 'Fruits & Légumes Click & Collect',
        'store_address': '12 Rue des Maraîchers, 49000 Angers',
        'store_phone': '02 41 00 00 00',
        'store_email': 'contact@magasin.fr',
        'store_hours': 'Ouvert du mardi au samedi 8h30-13h / 15h-19h'
    }
    for k, v in defaults.items():
        c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))
    # Admin
    c.execute("SELECT id FROM users WHERE is_admin=1")
    if not c.fetchone():
        c.execute("INSERT INTO users (name, email, phone, password, is_admin) VALUES (?, ?, ?, ?, 1)",
                  ('Administrateur', 'admin@magasin.fr', '0600000000', generate_password_hash('admin123')))
    # Categories
    cats = [('Fruits', 1), ('Légumes', 2), ('Épicerie', 3), ('Boissons', 4), ('Fromages', 5), ('Yaourts & Frais', 6), ('Promos', 99)]
    for name, order in cats:
        c.execute("INSERT OR IGNORE INTO categories (name, sort_order) VALUES (?, ?)", (name, order))
    # Sample products with price_2kg
    c.execute("SELECT COUNT(*) FROM products")
    if c.fetchone()[0] == 0:
        samples = [
            (1, 'Pommes Golden', 'Pommes croquantes de saison', 2.50, 1.99, 1.70, 50, 'kg', ''),
            (1, 'Bananes', 'Bananes mûres', 1.80, None, 1.50, 30, 'kg', ''),
            (2, 'Tomates', 'Tomates grappe', 3.20, 2.50, 2.20, 40, 'kg', ''),
            (2, 'Carottes', 'Carottes bio', 1.50, None, 1.20, 60, 'kg', ''),
            (3, 'Pâtes', 'Pâtes sèches 500g', 1.20, None, None, 100, 'paquet', ''),
            (4, 'Vin rouge local', 'Vin de pays 75cl', 8.90, 7.50, None, 15, 'bouteille', ''),
            (5, 'Camembert', 'Camembert de Normandie', 4.20, None, None, 25, 'pièce', ''),
            (6, 'Yaourt nature', 'Yaourt fermier x4', 2.80, 2.20, None, 40, 'pack', ''),
        ]
        for s in samples:
            c.execute('''INSERT INTO products (category_id, name, description, price, promo_price, price_2kg, stock, unit, image)
                         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''', s)
    conn.commit()
    conn.close()

def get_effective_price(product, quantity):
    """Calcule le prix unitaire effectif selon promo et promo 2kg"""
    price = product['price']
    if product['promo_price'] and product['promo_price'] < price:
        price = product['promo_price']
    if product['unit'] == 'kg' and quantity >= 2 and product['price_2kg'] and product['price_2kg'] < price:
        price = product['price_2kg']
    return price

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session or not session.get('is_admin'):
            flash('Accès réservé à l\'administration', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated

@app.context_processor
def inject_store_info():
    return {
        'store_info': {
            'name': get_setting('store_name'),
            'address': get_setting('store_address'),
            'phone': get_setting('store_phone'),
            'email': get_setting('store_email'),
            'hours': get_setting('store_hours')
        },
        'store_name': get_setting('store_name')
    }


    conn = get_db()
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    conn.close()
    return row['value'] if row else default

def get_available_slots(date_str):
    open_t = get_setting('open_time', '09:00')
    close_t = get_setting('close_time', '18:00')
    duration = int(get_setting('slot_duration', '30'))
    slots = []
    try:
        start = datetime.strptime(open_t, '%H:%M')
        end = datetime.strptime(close_t, '%H:%M')
        current = start
        while current + timedelta(minutes=duration) <= end:
            slots.append(current.strftime('%H:%M') + ' - ' + (current + timedelta(minutes=duration)).strftime('%H:%M'))
            current += timedelta(minutes=duration)
    except:
        slots = ['09:00 - 09:30', '10:00 - 10:30', '14:00 - 14:30', '16:00 - 16:30']
    return slots

@app.route('/')
def index():
    conn = get_db()
    promos = conn.execute("SELECT p.*, c.name as cat_name FROM products p JOIN categories c ON p.category_id=c.id WHERE p.promo_price IS NOT NULL AND p.promo_price < p.price AND p.stock > 0").fetchall()
    products = conn.execute("SELECT p.*, c.name as cat_name FROM products p JOIN categories c ON p.category_id=c.id WHERE p.stock > 0 ORDER BY c.sort_order, p.name").fetchall()
    # Suggestions for display (simplified)
    suggestions = {}
    for p in products:
        sugs = conn.execute('''SELECT s.message, sp.name, sp.id, sp.price, sp.promo_price, sp.unit 
                               FROM product_suggestions s 
                               JOIN products sp ON s.suggested_product_id = sp.id 
                               WHERE s.product_id=? AND sp.stock > 0 LIMIT 2''', (p['id'],)).fetchall()
        if sugs:
            suggestions[p['id']] = sugs
    conn.close()
    store_info = {
        'name': 'click & collect',
        'address': get_setting('store_address'),
        'phone': get_setting('store_phone'),
        'hours': get_setting('store_hours')
    }
    return render_template('index.html', products=products, promos=promos, suggestions=suggestions, store_info=store_info, store_name=store_info['name'])

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name'].strip()
        email = request.form['email'].strip().lower()
        phone = request.form['phone'].strip()
        password = request.form['password']
        if not all([name, email, phone, password]):
            flash('Tous les champs sont obligatoires', 'danger')
            return redirect(url_for('register'))
        conn = get_db()
        try:
            conn.execute("INSERT INTO users (name, email, phone, password) VALUES (?, ?, ?, ?)",
                         (name, email, phone, generate_password_hash(password)))
            conn.commit()
            flash('Compte créé avec succès ! Connectez-vous.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Cet email est déjà utilisé', 'danger')
        finally:
            conn.close()
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].strip().lower()
        password = request.form['password']
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['name'] = user['name']
            session['is_admin'] = bool(user['is_admin'])
            flash(f'Bienvenue {user["name"]} !', 'success')
            return redirect(url_for('admin_dashboard') if user['is_admin'] else url_for('index'))
        flash('Email ou mot de passe incorrect', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/add_to_cart', methods=['POST'])
@login_required
def add_to_cart():
    product_id = int(request.form['product_id'])
    qty = float(request.form.get('quantity', 1))
    if 'cart' not in session:
        session['cart'] = {}
    cart = session['cart']
    key = str(product_id)
    cart[key] = cart.get(key, 0) + qty
    session['cart'] = cart
    flash('Ajouté au panier', 'success')
    return redirect(request.referrer or url_for('index'))

@app.route('/cart')
@login_required
def cart():
    cart = session.get('cart', {})
    items = []
    total = 0
    conn = get_db()
    all_suggestions = []
    for pid, qty in cart.items():
        p = conn.execute("SELECT * FROM products WHERE id=?", (int(pid),)).fetchone()
        if p:
            price = get_effective_price(p, qty)
            sub = price * qty
            total += sub
            items.append({'product': p, 'qty': qty, 'price': price, 'sub': sub})
            # Collect suggestions
            sugs = conn.execute('''SELECT DISTINCT sp.id, sp.name, sp.price, sp.promo_price, sp.unit, s.message
                                   FROM product_suggestions s
                                   JOIN products sp ON s.suggested_product_id = sp.id
                                   WHERE s.product_id=? AND sp.stock > 0 AND sp.id NOT IN ({})'''.format(','.join(['?']*len(cart)) or '0'),
                                [int(pid)] + [int(k) for k in cart.keys()]).fetchall()
            all_suggestions.extend(sugs)
    conn.close()
    # Unique suggestions
    seen = set()
    unique_sugs = []
    for s in all_suggestions:
        if s['id'] not in seen:
            seen.add(s['id'])
            unique_sugs.append(s)
    return render_template('cart.html', items=items, total=total, suggestions=unique_sugs[:3])

@app.route('/update_cart', methods=['POST'])
@login_required
def update_cart():
    cart = session.get('cart', {})
    for key in list(cart.keys()):
        qty = float(request.form.get(f'qty_{key}', 0))
        if qty <= 0:
            del cart[key]
        else:
            cart[key] = qty
    session['cart'] = cart
    return redirect(url_for('cart'))

@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    cart = session.get('cart', {})
    if not cart:
        flash('Votre panier est vide', 'warning')
        return redirect(url_for('index'))
    available_days = [int(d) for d in get_setting('available_days', '1,2,3,4,5,6').split(',') if d]
    today = datetime.now().date()
    dates = []
    for i in range(1, 8):
        d = today + timedelta(days=i)
        if (d.weekday() + 1) in available_days or d.weekday() in available_days:
            dates.append(d.strftime('%Y-%m-%d'))
    if request.method == 'POST':
        pickup_date = request.form['pickup_date']
        pickup_slot = request.form['pickup_slot']
        notes = request.form.get('notes', '')
        conn = get_db()
        total = 0
        items_data = []
        for pid, qty in cart.items():
            p = conn.execute("SELECT * FROM products WHERE id=?", (int(pid),)).fetchone()
            if p and p['stock'] >= qty:
                price = get_effective_price(p, qty)
                total += price * qty
                items_data.append((int(pid), qty, price))
                conn.execute("UPDATE products SET stock = stock - ? WHERE id=?", (qty, int(pid)))
            else:
                flash(f'Stock insuffisant pour {p["name"] if p else pid}', 'danger')
                conn.close()
                return redirect(url_for('cart'))
        c = conn.cursor()
        c.execute("INSERT INTO orders (user_id, status, pickup_date, pickup_slot, total, notes) VALUES (?, 'en_attente', ?, ?, ?, ?)",
                  (session['user_id'], pickup_date, pickup_slot, total, notes))
        order_id = c.lastrowid
        for pid, qty, price in items_data:
            c.execute("INSERT INTO order_items (order_id, product_id, quantity, price) VALUES (?, ?, ?, ?)",
                      (order_id, pid, qty, price))
        conn.commit()
        conn.close()
        session.pop('cart', None)
        flash(f'Commande #{order_id} enregistrée ! Retrait le {pickup_date} à {pickup_slot}', 'success')
        return redirect(url_for('my_orders'))
    slots = get_available_slots(dates[0] if dates else '')
    store_info = {
        'address': get_setting('store_address'),
        'phone': get_setting('store_phone'),
        'hours': get_setting('store_hours')
    }
    return render_template('checkout.html', dates=dates, slots=slots, store_info=store_info)

@app.route('/my_orders')
@login_required
def my_orders():
    conn = get_db()
    orders = conn.execute("SELECT * FROM orders WHERE user_id=? ORDER BY created_at DESC", (session['user_id'],)).fetchall()
    order_details = {}
    for o in orders:
        items = conn.execute('''SELECT oi.*, p.name, p.unit FROM order_items oi
                                JOIN products p ON oi.product_id = p.id WHERE oi.order_id=?''', (o['id'],)).fetchall()
        order_details[o['id']] = items
    conn.close()
    return render_template('orders.html', orders=orders, order_details=order_details)

@app.route('/modify_order/<int:order_id>', methods=['GET', 'POST'])
@login_required
def modify_order(order_id):
    conn = get_db()
    order = conn.execute("SELECT * FROM orders WHERE id=? AND user_id=?", (order_id, session['user_id'])).fetchone()
    if not order or order['status'] not in ('en_attente', 'en_preparation'):
        flash('Impossible de modifier cette commande', 'danger')
        return redirect(url_for('my_orders'))
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'cancel':
            conn.execute("UPDATE orders SET status='annulee', updated_at=CURRENT_TIMESTAMP WHERE id=?", (order_id,))
            items = conn.execute("SELECT product_id, quantity FROM order_items WHERE order_id=?", (order_id,)).fetchall()
            for it in items:
                conn.execute("UPDATE products SET stock = stock + ? WHERE id=?", (it['quantity'], it['product_id']))
            conn.commit()
            flash('Commande annulée', 'success')
        elif action == 'notes':
            conn.execute("UPDATE orders SET notes=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (request.form['notes'], order_id))
            conn.commit()
            flash('Notes mises à jour', 'success')
        conn.close()
        return redirect(url_for('my_orders'))
    items = conn.execute("SELECT oi.*, p.name FROM order_items oi JOIN products p ON oi.product_id=p.id WHERE oi.order_id=?", (order_id,)).fetchall()
    conn.close()
    return render_template('modify_order.html', order=order, items=items)

# ========== ADMIN ==========
@app.route('/admin')
@admin_required
def admin_dashboard():
    conn = get_db()
    pending = conn.execute("SELECT COUNT(*) FROM orders WHERE status IN ('en_attente', 'en_preparation')").fetchone()[0]
    ready = conn.execute("SELECT COUNT(*) FROM orders WHERE status='pret'").fetchone()[0]
    today_orders = conn.execute("SELECT COUNT(*) FROM orders WHERE date(created_at)=date('now')").fetchone()[0]
    low_stock = conn.execute("SELECT * FROM products WHERE stock < 5 AND stock > 0").fetchall()
    conn.close()
    return render_template('admin/dashboard.html', pending=pending, ready=ready, today_orders=today_orders, low_stock=low_stock)

@app.route('/admin/products', methods=['GET', 'POST'])
@admin_required
def admin_products():
    conn = get_db()
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'add':
            price_2kg = request.form.get('price_2kg')
            price_2kg = float(price_2kg) if price_2kg else None
            conn.execute('''INSERT INTO products (category_id, name, description, price, promo_price, price_2kg, stock, unit)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                         (request.form['category_id'], request.form['name'], request.form['description'],
                          float(request.form['price']), float(request.form['promo_price'] or 0) or None,
                          price_2kg, float(request.form['stock']), request.form['unit']))
            flash('Produit ajouté', 'success')
        elif action == 'edit':
            pid = int(request.form['product_id'])
            promo = float(request.form['promo_price'] or 0) or None
            price_2kg = float(request.form.get('price_2kg') or 0) or None
            conn.execute('''UPDATE products SET category_id=?, name=?, description=?, price=?, promo_price=?, price_2kg=?, stock=?, unit=?
                            WHERE id=?''',
                         (request.form['category_id'], request.form['name'], request.form['description'],
                          float(request.form['price']), promo, price_2kg, float(request.form['stock']), request.form['unit'], pid))
            flash('Produit mis à jour', 'success')
        elif action == 'delete':
            conn.execute("DELETE FROM products WHERE id=?", (request.form['product_id'],))
            flash('Produit supprimé', 'success')
        elif action == 'add_suggestion':
            conn.execute("INSERT INTO product_suggestions (product_id, suggested_product_id, message) VALUES (?, ?, ?)",
                         (request.form['product_id'], request.form['suggested_id'], request.form.get('message', 'Se marie bien avec')))
            flash('Suggestion ajoutée', 'success')
        elif action == 'del_suggestion':
            conn.execute("DELETE FROM product_suggestions WHERE id=?", (request.form['sug_id'],))
            flash('Suggestion supprimée', 'success')
        conn.commit()
    categories = conn.execute("SELECT * FROM categories ORDER BY sort_order").fetchall()
    products = conn.execute("SELECT p.*, c.name as cat FROM products p JOIN categories c ON p.category_id=c.id ORDER BY c.sort_order, p.name").fetchall()
    all_products = conn.execute("SELECT id, name FROM products ORDER BY name").fetchall()
    suggestions = conn.execute('''SELECT s.*, p1.name as from_name, p2.name as to_name 
                                  FROM product_suggestions s
                                  JOIN products p1 ON s.product_id=p1.id
                                  JOIN products p2 ON s.suggested_product_id=p2.id''').fetchall()
    conn.close()
    return render_template('admin/products.html', categories=categories, products=products, all_products=all_products, suggestions=suggestions)

@app.route('/admin/import', methods=['GET', 'POST'])
@admin_required
def admin_import():
    if request.method == 'POST':
        file = request.files.get('file')
        if not file or not file.filename.endswith('.xlsx'):
            flash('Veuillez uploader un fichier .xlsx', 'danger')
            return redirect(url_for('admin_import'))
        try:
            wb = load_workbook(file)
            ws = wb.active
            headers = [cell.value for cell in ws[1]]
            # Expected flexible headers
            conn = get_db()
            count = 0
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row[0]:
                    continue
                data = dict(zip(headers, row))
                name = data.get('Nom') or data.get('nom') or data.get('Name')
                if not name:
                    continue
                price = float(data.get('Prix_unitaire') or data.get('Prix') or data.get('prix') or 0)
                price_kg = data.get('Prix_kg') or data.get('Prix au kilo') or data.get('prix_kg')
                price_2kg = data.get('Prix_2kg') or data.get('prix_2kg')
                stock = float(data.get('Stock') or data.get('Quantite') or data.get('Poids') or 0)
                unit = data.get('Unite') or data.get('Unité') or 'kg'
                cat_name = data.get('Categorie') or data.get('Catégorie') or 'Épicerie'
                # Find or create category
                cat = conn.execute("SELECT id FROM categories WHERE name=?", (cat_name,)).fetchone()
                if not cat:
                    conn.execute("INSERT INTO categories (name) VALUES (?)", (cat_name,))
                    cat_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
                else:
                    cat_id = cat['id']
                # Upsert product by name
                existing = conn.execute("SELECT id FROM products WHERE name=?", (name,)).fetchone()
                promo = float(data.get('Prix_promo') or 0) or None
                p2kg = float(price_2kg) if price_2kg else None
                pkg = float(price_kg) if price_kg else None
                if existing:
                    conn.execute('''UPDATE products SET category_id=?, price=?, promo_price=?, price_2kg=?, stock=?, unit=?
                                    WHERE id=?''',
                                 (cat_id, price or pkg or 0, promo, p2kg, stock, unit, existing['id']))
                else:
                    conn.execute('''INSERT INTO products (category_id, name, price, promo_price, price_2kg, stock, unit)
                                    VALUES (?, ?, ?, ?, ?, ?, ?)''',
                                 (cat_id, name, price or pkg or 0, promo, p2kg, stock, unit))
                count += 1
            conn.commit()
            conn.close()
            flash(f'{count} produits importés / mis à jour avec succès', 'success')
        except Exception as e:
            flash(f'Erreur lors de l\'import : {str(e)}', 'danger')
        return redirect(url_for('admin_import'))
    return render_template('admin/import.html')

@app.route('/admin/orders')
@admin_required
def admin_orders():
    conn = get_db()
    orders = conn.execute('''SELECT o.*, u.name, u.phone, u.email FROM orders o
                             JOIN users u ON o.user_id=u.id ORDER BY o.created_at DESC''').fetchall()
    details = {}
    for o in orders:
        details[o['id']] = conn.execute('''SELECT oi.*, p.name, p.unit FROM order_items oi
                                          JOIN products p ON oi.product_id=p.id WHERE oi.order_id=?''', (o['id'],)).fetchall()
    conn.close()
    return render_template('admin/orders.html', orders=orders, details=details)

@app.route('/admin/order_status/<int:order_id>', methods=['POST'])
@admin_required
def admin_order_status(order_id):
    status = request.form['status']
    conn = get_db()
    conn.execute("UPDATE orders SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (status, order_id))
    conn.commit()
    conn.close()
    flash(f'Statut mis à jour : {status}', 'success')
    if status == 'pret':
        flash('Le client est notifié que sa commande est prête', 'info')
    return redirect(url_for('admin_orders'))

@app.route('/admin/settings', methods=['GET', 'POST'])
@admin_required
def admin_settings():
    if request.method == 'POST':
        conn = get_db()
        keys = ['available_days', 'open_time', 'close_time', 'slot_duration', 'store_name',
                'store_address', 'store_phone', 'store_email', 'store_hours']
        for key in keys:
            if key in request.form:
                conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, request.form[key]))
        conn.commit()
        conn.close()
        flash('Paramètres enregistrés', 'success')
        return redirect(url_for('admin_settings'))
    settings = {k: get_setting(k) for k in ['available_days', 'open_time', 'close_time', 'slot_duration',
                                            'store_name', 'store_address', 'store_phone', 'store_email', 'store_hours']}
    return render_template('admin/settings.html', settings=settings)

@app.route('/admin/export_clients')
@admin_required
def admin_export_clients():
    conn = get_db()
    users = conn.execute("SELECT name, email, phone, created_at FROM users WHERE is_admin=0 ORDER BY created_at DESC").fetchall()
    conn.close()
    wb = Workbook()
    ws = wb.active
    ws.title = "Clients"
    ws.append(['Nom', 'Email', 'Téléphone', 'Date inscription'])
    for u in users:
        ws.append([u['name'], u['email'], u['phone'], u['created_at']])
    bio = BytesIO()
    wb.save(bio)
    bio.seek(0)
    return send_file(bio, as_attachment=True, download_name='clients_click_collect.xlsx',
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.route('/api/slots')
def api_slots():
    date = request.args.get('date')
    return jsonify(get_available_slots(date))

@app.route('/manifest.json')
def manifest():
    return jsonify({
        "name": get_setting('store_name', 'Click & Collect Fruits'),
        "short_name": "ClickCollect",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#ffffff",
        "theme_color": "#28a745",
        "icons": [
            {"src": "/static/images/icon.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/static/images/icon.png", "sizes": "512x512", "type": "image/png"}
        ]
    })

@app.route('/sw.js')
def service_worker():
    return app.send_static_file('sw.js')

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
else:
    init_db()
