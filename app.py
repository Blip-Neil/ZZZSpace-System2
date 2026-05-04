import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "replace-with-a-secure-key"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "zzzpace.db")

CATEGORY_LABELS = ["All", "Dormitory", "Boarding House", "Apartment"]


def get_db_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    conn = get_db_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT UNIQUE,
            password TEXT,
            user_type TEXT,
            university TEXT,
            company TEXT,
            phone TEXT,
            profile_image TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS listings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            type TEXT,
            location TEXT,
            price REAL,
            description TEXT,
            image_url TEXT,
            rooms_available INTEGER,
            size TEXT,
            landlord_id INTEGER,
            FOREIGN KEY (landlord_id) REFERENCES users (id)
        )
        """
    )

    existing_columns = [row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()]
    if "profile_image" not in existing_columns:
        conn.execute("ALTER TABLE users ADD COLUMN profile_image TEXT")

    existing_columns_listings = [row[1] for row in conn.execute("PRAGMA table_info(listings)").fetchall()]
    if "landlord_id" not in existing_columns_listings:
        conn.execute("ALTER TABLE listings ADD COLUMN landlord_id INTEGER REFERENCES users(id)")

    # Insert sample landlord if none exist
    if conn.execute("SELECT COUNT(*) FROM users WHERE user_type = 'landlord'").fetchone()[0] == 0:
        cursor = conn.execute(
            "INSERT INTO users (name, email, password, user_type, company, phone) VALUES (?, ?, ?, ?, ?, ?)",
            ("Sample Landlord", "landlord@zzzspace.com", generate_password_hash("password123"), "landlord", "ZZZ Properties", "+1-555-0123"),
        )
        sample_landlord_id = cursor.lastrowid
    else:
        sample_landlord_id = conn.execute("SELECT id FROM users WHERE user_type = 'landlord' LIMIT 1").fetchone()[0]
    
    # Insert default admin if none exist
    if conn.execute("SELECT COUNT(*) FROM users WHERE user_type = 'admin'").fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO users (name, email, password, user_type, company, phone) VALUES (?, ?, ?, ?, ?, ?)",
            ("System Admin", "admin@zzzspace.com", generate_password_hash("admin123"), "admin", "ZZZSpace System", "+1-000-0000"),
        )
    
    # Update existing listings without landlord_id
    conn.execute("UPDATE listings SET landlord_id = ? WHERE landlord_id IS NULL", (sample_landlord_id,))

    # Insert sample listings if none exist
    if conn.execute("SELECT COUNT(*) FROM listings").fetchone()[0] == 0:
        sample_listings = [
            (
                "Southview Student Dorm",
                "Dormitory",
                "Campus Road, Metro City",
                220.0,
                "A bright dormitory with reliable Wi-Fi, shared study spaces, and friendly roommate vibes.",
                "https://images.unsplash.com/photo-1505693416388-ac5ce068fe85?auto=format&fit=crop&w=900&q=80",
                3,
                "16 sqm",
                sample_landlord_id,
            ),
            # ... all other listings with sample_landlord_id added
        ]
        conn.executemany(
            "INSERT INTO listings (title, type, location, price, description, image_url, rooms_available, size, landlord_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            sample_listings,
        )
    # Update existing listings without landlord_id
    conn.execute("UPDATE listings SET landlord_id = ? WHERE landlord_id IS NULL", (sample_landlord_id,))
    
    # Add additional listings if they don't already exist
    additional_listings = [
        (
            "Ocean Breeze Dormitory",
            "Dormitory",
            "Coastal Road, Beachside Campus",
            240.0,
            "Refreshing dormitory with ocean views, beach access, and marine biology facilities.",
            "https://images.unsplash.com/photo-1555854877-bab0e564b8d5?auto=format&fit=crop&w=900&q=80",
            3,
            "20 sqm",
        ),
        (
            "City Lights Boarding House",
            "Boarding House",
            "Downtown Boulevard, Entertainment District",
            330.0,
            "Vibrant boarding house in the heart of the city with nightlife access and urban amenities.",
            "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?auto=format&fit=crop&w=900&q=80",
            2,
            "24 sqm",
        ),
        (
            "Executive Suite Apartment",
            "Apartment",
            "Financial Plaza, Corporate Center",
            550.0,
            "Professional apartment with business center, conference rooms, and executive services.",
            "https://images.unsplash.com/photo-1522708323590-d24dbb6b0267?auto=format&fit=crop&w=900&q=80",
            1,
            "38 sqm",
        ),
        (
            "Forest Retreat Dormitory",
            "Dormitory",
            "Woodland Path, Nature Reserve",
            210.0,
            "Serene dormitory surrounded by forests, with hiking trails and environmental studies focus.",
            "https://images.unsplash.com/photo-1505693416388-ac5ce068fe85?auto=format&fit=crop&w=900&q=80",
            4,
            "18 sqm",
        ),
        (
            "Historic Manor Boarding House",
            "Boarding House",
            "Estate Grounds, Heritage Site",
            1000.0,
            "Elegant boarding house in a historic manor with gardens, library, and cultural events.",
            "https://images.unsplash.com/photo-1494526585095-c41746248156?auto=format&fit=crop&w=900&q=80",
            3,
            "26 sqm",
        ),
        (
            "Sunset Terrace Apartment",
            "Apartment",
            "Sunset Boulevard, City Center",
            520.0,
            "Stylish apartment that is currently fully booked, located near campus and nightlife.",
            "https://images.unsplash.com/photo-1522708323590-d24dbb6b0267?auto=format&fit=crop&w=900&q=80",
            0,
            "32 sqm",
        ),
    ]
    
    for listing in additional_listings:
        if not conn.execute("SELECT 1 FROM listings WHERE title = ?", (listing[0],)).fetchone():
            conn.execute(
                "INSERT INTO listings (title, type, location, price, description, image_url, rooms_available, size, landlord_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                listing + (sample_landlord_id,),
            )
    
    conn.commit()
    conn.close()
@app.route('/listing/<int:listing_id>')
def listing_detail(listing_id):
    conn = get_db_connection()
    listing = conn.execute('SELECT l.*, u.name as landlord_name, u.email as landlord_email, u.phone as landlord_phone FROM listings l LEFT JOIN users u ON l.landlord_id = u.id WHERE l.id = ?', (listing_id,)).fetchone()
    conn.close()
    if listing is None:
        flash('Listing not found.', 'danger')
        return redirect(url_for('listings'))
    return render_template('listing_detail.html', listing=listing)

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/home')
def home():
    category = request.args.get('category', 'All')
    conn = get_db_connection()
    
    if category == 'All' or category == '':
        listings = conn.execute('SELECT * FROM listings ORDER BY id DESC LIMIT 6').fetchall()
    else:
        listings = conn.execute('SELECT * FROM listings WHERE type = ? ORDER BY id DESC LIMIT 6', (category,)).fetchall()
    
    conn.close()
    return render_template('home.html', listings=listings, categories=CATEGORY_LABELS, selected_category=category)

@app.route('/listings')
def listings():
    q = request.args.get('q', '').strip()
    conn = get_db_connection()
    if q:
        terms = [term.strip() for term in q.split() if term.strip()]
        params = []
        conditions = []
        for term in terms:
            wildcard = f'%{term.lower()}%'
            conditions.append('(lower(title) LIKE ? OR lower(location) LIKE ? OR lower(type) LIKE ? OR lower(description) LIKE ?)')
            params.extend([wildcard, wildcard, wildcard, wildcard])
        sql = 'SELECT * FROM listings WHERE ' + ' AND '.join(conditions) + ' ORDER BY id DESC'
        listings = conn.execute(sql, params).fetchall()
    else:
        listings = conn.execute('SELECT * FROM listings ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('listings.html', listings=listings, query=q)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()

        if not email or not password:
            flash('Please enter email and password.', 'warning')
            return redirect(url_for('login'))

        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['user_type'] = user['user_type']
            session['user_name'] = user['name']
            session['profile_image'] = user['profile_image']
            flash(f'Logged in successfully. Welcome back, {user["name"]}!', 'success')
            if user['user_type'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('home'))
        else:
            flash('Invalid email or password.', 'danger')
            return redirect(url_for('login'))

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/register-student', methods=['GET', 'POST'])
def register_student():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        confirm_password = request.form.get('confirm_password', '').strip()
        university = request.form.get('university', '').strip()
        phone = request.form.get('phone', '').strip()
        eula = request.form.get('eula')
        profile_image = request.files.get('profile_image')

        if not name or not email or not password or not confirm_password or not university or not phone:
            flash('Please fill out all required fields.', 'warning')
            return redirect(url_for('register_student'))

        if password != confirm_password:
            flash('Passwords do not match.', 'warning')
            return redirect(url_for('register_student'))

        if not eula:
            flash('You must accept the EULA.', 'warning')
            return redirect(url_for('register_student'))

        image_url = None
        if profile_image and profile_image.filename:
            import os
            upload_folder = os.path.join(app.root_path, 'static', 'uploads')
            os.makedirs(upload_folder, exist_ok=True)
            filename = f'{email}_{profile_image.filename}'
            filepath = os.path.join(upload_folder, filename)
            profile_image.save(filepath)
            image_url = f'uploads/{filename}'

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()
        try:
            conn.execute(
                'INSERT INTO users (name, email, password, user_type, university, phone, profile_image) VALUES (?, ?, ?, ?, ?, ?, ?)',
                (name, email, hashed_password, 'student', university, phone, image_url),
            )
            conn.commit()
            flash('Registration successful. Please log in.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Email already registered.', 'danger')
            return redirect(url_for('register_student'))
        finally:
            conn.close()

    return render_template('register_student.html')

@app.route('/register-landlord', methods=['GET', 'POST'])
def register_landlord():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        confirm_password = request.form.get('confirm_password', '').strip()
        company = request.form.get('company', '').strip()
        phone = request.form.get('phone', '').strip()

        if not name or not email or not password or not confirm_password or not company or not phone:
            flash('Please fill out all required fields.', 'warning')
            return redirect(url_for('register_landlord'))

        if password != confirm_password:
            flash('Passwords do not match.', 'warning')
            return redirect(url_for('register_landlord'))

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()
        try:
            conn.execute(
                'INSERT INTO users (name, email, password, user_type, company, phone) VALUES (?, ?, ?, ?, ?, ?)',
                (name, email, hashed_password, 'landlord', company, phone),
            )
            conn.commit()
            flash('Registration successful. Please log in.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Email already registered.', 'danger')
            return redirect(url_for('register_landlord'))
        finally:
            conn.close()

    return render_template('register_landlord.html')

@app.route('/add-listing', methods=['GET', 'POST'])
def add_listing():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        listing_type = request.form.get('type', '').strip()
        location = request.form.get('location', '').strip()
        price = request.form.get('price', '').strip()
        description = request.form.get('description', '').strip()

        if not title or not listing_type or not location or not price or not description:
            flash('Please fill out all required fields.', 'warning')
            return redirect(url_for('add_listing'))

        try:
            price_value = float(price)
        except ValueError:
            flash('Please enter a valid price.', 'warning')
            return redirect(url_for('add_listing'))

        landlord_id = session.get('user_id') if session.get('user_type') == 'landlord' else None

        conn = get_db_connection()
        conn.execute(
            'INSERT INTO listings (title, type, location, price, description, image_url, rooms_available, size, landlord_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (
                title,
                listing_type,
                location,
                price_value,
                description,
                'https://images.unsplash.com/photo-1512917774080-9991f1c4c750?auto=format&fit=crop&w=900&q=80',
                1,
                '20 sqm',
                landlord_id,
            ),
        )
        conn.commit()
        conn.close()
        flash('Listing added successfully.', 'success')
        return redirect(url_for('listings'))

    return render_template('add_listing.html')

@app.route('/landlord-dashboard')
def landlord_dashboard():
    if not session.get('user_id') or session.get('user_type') != 'landlord':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))

    conn = get_db_connection()
    listings = conn.execute('SELECT * FROM listings WHERE landlord_id = ? ORDER BY id DESC', (session['user_id'],)).fetchall()
    conn.close()
    return render_template('landlord_dashboard.html', listings=listings)

@app.route('/admin-dashboard')
def admin_dashboard():
    if not session.get('user_id') or session.get('user_type') != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    
    conn = get_db_connection()
    users = conn.execute('SELECT * FROM users ORDER BY id DESC').fetchall()
    listings = conn.execute('SELECT l.*, u.name as landlord_name FROM listings l LEFT JOIN users u ON l.landlord_id = u.id ORDER BY l.id DESC').fetchall()
    total_users = len(users)
    total_listings = len(listings)
    conn.close()
    
    return render_template('admin_dashboard.html', users=users, listings=listings, total_users=total_users, total_listings=total_listings)

@app.route('/admin/delete-user/<int:user_id>')
def delete_user(user_id):
    if not session.get('user_id') or session.get('user_type') != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    
    conn = get_db_connection()
    # Delete user's listings first
    conn.execute('DELETE FROM listings WHERE landlord_id = ?', (user_id,))
    # Delete user
    conn.execute('DELETE FROM users WHERE id = ?', (user_id,))
    conn.commit()
    conn.close()
    
    flash('User deleted successfully.', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete-listing/<int:listing_id>')
def delete_listing(listing_id):
    if not session.get('user_id') or session.get('user_type') != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
    
    conn = get_db_connection()
    conn.execute('DELETE FROM listings WHERE id = ?', (listing_id,))
    conn.commit()
    conn.close()
    
    flash('Listing deleted successfully.', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/edit-listing/<int:listing_id>', methods=['GET', 'POST'])
def admin_edit_listing(listing_id):
    if not session.get('user_id') or session.get('user_type') != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))

    conn = get_db_connection()
    listing = conn.execute('SELECT * FROM listings WHERE id = ?', (listing_id,)).fetchone()
    landlords = conn.execute('SELECT id, name, email FROM users WHERE user_type = ? ORDER BY name', ('landlord',)).fetchall()

    if listing is None:
        conn.close()
        flash('Listing not found.', 'danger')
        return redirect(url_for('admin_dashboard'))

    if request.method == 'POST':
        listing_type = request.form.get('type', '').strip()
        location = request.form.get('location', '').strip()
        price = request.form.get('price', '').strip()
        landlord_id = request.form.get('landlord_id')

        if not listing_type or not location or not price:
            flash('Please fill out all required fields.', 'warning')
            conn.close()
            return redirect(url_for('admin_edit_listing', listing_id=listing_id))

        try:
            price_value = float(price)
        except ValueError:
            flash('Please enter a valid price.', 'warning')
            conn.close()
            return redirect(url_for('admin_edit_listing', listing_id=listing_id))

        landlord_id_value = int(landlord_id) if landlord_id else None
        conn.execute(
            'UPDATE listings SET type = ?, location = ?, price = ?, landlord_id = ? WHERE id = ?',
            (listing_type, location, price_value, landlord_id_value, listing_id),
        )
        conn.commit()
        conn.close()

        flash('Listing updated successfully.', 'success')
        return redirect(url_for('admin_dashboard'))

    conn.close()
    return render_template('admin_edit_listing.html', listing=listing, landlords=landlords, listing_types=CATEGORY_LABELS[1:])

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
