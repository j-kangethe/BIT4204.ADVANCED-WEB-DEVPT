from flask import Flask, request, redirect, url_for, render_template, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from flask_wtf.csrf import CSRFProtect

from models import app, db, Admin, Customer, Product, Order

app = Flask(__name__)
app.config['SECRET_KEY'] = 'fhifhiuhwifhiu239u24981u23904u9rdiejhfiwfwef' 
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:%40Kangethe1@localhost:5432/VoYe'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
csrf = CSRFProtect(app)

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = 'admin_login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(admin_id):
    return Admin.query.get(int(admin_id))

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/register', methods=['GET', 'POST'])
def admin_register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        fullname = request.form.get('fullname')
        email = request.form.get('email')
        phone_number = request.form.get('phone_number') 
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return redirect(url_for('admin_register'))
        
        if Admin.query.filter_by(email=email).first():
            flash('Email already registered.', 'error')
            return redirect(url_for('admin_register'))
        
        hashed_pw = generate_password_hash(password, method='pbkdf2:sha256')

        new_admin = Admin(
            fullname=fullname,
            email=email,
            phone_number=phone_number,
            password=hashed_pw
        )

        db.session.add(new_admin)
        db.session.commit()

        flash('Admin account created! You can now log in.', 'success')
        return redirect(url_for('admin_login'))
    return render_template('auth/register.html')

@app.route('/login', methods=['GET', 'POST'])
def admin_login():
    if current_user.is_authenticated:
        return redirect(url_for('/admin/dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        admin = Admin.query.filter_by(email=email).first()

        if not admin or not check_password_hash(admin.password, password):
            flash('Invalid email or password.', 'error')
            return redirect(url_for('admin_login'))

        login_user(admin)
        flash('Logged in successfully!', 'success')
        return redirect(url_for('/admin/dashboard'))
    
    return render_template('auth/login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully.', 'success')
    return redirect(url_for('admin_login'))

@app.route('/admin/dashboard')
@login_required
def dashboard():
    total_products = Product.query.count()
    total_orders = Order.query.count()
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(5).all()

    return render_template(
        'admin/dashboard.html', 
        total_products=total_products,
        total_orders=total_orders,
        recent_orders=recent_orders
    )

@app.route('/admin/products')
@login_required
def products_list():
    # Fetch all products from the database, newest first
    products = Product.query.order_by(Product.created_at.desc()).all()
    return render_template('admin/products_list.html', products=products)


@app.route('/admin/product/add', methods=['GET', 'POST'])
@login_required
def add_product():
    if request.method == 'POST':
        # Get data from the form
        name = request.form.get('name')
        description = request.form.get('description')
        price = request.form.get('price')
        stock_quantity = request.form.get('stock_quantity')
        image_url = request.form.get('image_url')

        # Create a new Product object
        new_product = Product(
            name=name,
            description=description,
            price=price,
            stock_quantity=stock_quantity,
            image_url=image_url
        )

        # Save to the database
        db.session.add(new_product)
        db.session.commit()

        flash('Product added to catalog successfully!', 'success')
        return redirect(url_for('products_list')) 

    # If it's a GET request, just show the form
    return render_template('admin/add_product.html')

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        print("PostgreSQL Database tables created successfully!")
        
    app.run(debug=True)