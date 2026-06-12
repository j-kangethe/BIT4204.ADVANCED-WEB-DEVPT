from flask import Flask, request, redirect, url_for, render_template, flash, session, jsonify
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from flask_wtf.csrf import CSRFProtect
import os
from werkzeug.utils import secure_filename
import requests
import uuid                                                     
from datetime import datetime




from models import app, db, Admin, Customer, Product, Order, ProductImage, OrderItem

app = Flask(__name__)
app.config['SECRET_KEY'] = 'fhifhiuhwifhiu239u24981u23904u9rdiejhfiwfwef' 
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:%40Kangethe1@localhost:5432/VoYe'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['WTF_CSRF_TRUSTED_ORIGINS'] = ['https://*.ngrok-free.dev']
app.config['WTF_CSRF_TRUSTED_ORIGINS'] = ['https://unrevokable-delbert-hyperfastidiously.ngrok-free.dev/']


app.config['WTF_CSRF_SSL_STRICT'] = False

app.config['WTF_CSRF_ENABLED'] = True

# Pesapal V3 Sandbox (Testing) Credentials
PESAPAL_CONSUMER_KEY = "qkio1BGGYAXTu2JOfm7XSXNruoZsrqEW"
PESAPAL_CONSUMER_SECRET = "osGQ364R49cXKeOYSpaOnT++rHs="
PESAPAL_BASE_URL = "https://cybqa.pesapal.com/pesapalv3" # Sandbox URL

csrf = CSRFProtect(app)

UPLOAD_FOLDER = os.path.join('static', 'uploads', 'products')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = 'admin_login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(session_token):
    if not session_token or '_' not in session_token:
        return None
    try:
        user_type, user_id = session_token.split('_', 1)
        user_id = int(user_id)

        if user_type == 'admin':
            return Admin.query.get(user_id)
        elif user_type == 'customer':
            return Customer.query.get(user_id)
        
    except (ValueError, TypeError):
        return None
    
    return None

@app.route('/')
def index():
    products = Product.query.filter_by(is_active=True).order_by(Product.created_at.desc()).all()

    cart = session.get('cart', {})
    cart_total = sum(cart.values())

    wishlist = session.get('wishlist', [])
    
    return render_template('home.html', products=products, cart_total=cart_total, wishlist=wishlist)

@app.route('/add-to-cart/<int:product_id>', methods=['POST'])
def add_to_cart(product_id):
    product = Product.query.get_or_404(product_id)

    if 'cart' not in session:
        session['cart'] = {}

    cart = session['cart']
    prod_id_str = str(product_id)

    current_qty = cart.get(prod_id_str, 0)

    if current_qty >= product.stock_quantity:
        return jsonify({
            'success': False,
            'message': f'Sorry, only {product.stock_quantity} available in stock.'
        })
    
    cart[prod_id_str] = current_qty + 1
    session.modified = True

    total_items = sum(cart.values())
    return jsonify({
        'success': True,
        'total_items': total_items
    })
            
@app.route('/toggle-wishlist/<int:product_id>', methods=['POST'])
def toggle_wishlist(product_id):
    if 'wishlist' not in session:
        session['wishlist'] = []
    
    wishlist = session['wishlist']
    is_liked = False

    if product_id in wishlist:
        wishlist.remove(product_id)
    else:
        wishlist.append(product_id)
        is_liked = True

    session.modified = True
    return jsonify({'success': True, 'is_liked': is_liked})


@app.route('/get-cart')
def get_cart():
    cart_session = session.get('cart', {})
    cart_items = []
    cart_subtotal = 0

    for pid, qty in cart_session.items():
        product = Product.query.get(int(pid))
        if product:
            item_total = product.price * qty
            cart_subtotal += item_total
            
            # Securely get the image URL if one exists
            image_url = url_for('static', filename=product.images[0].image_path) if product.images else ''
            
            cart_items.append({
                'id': product.id,
                'name': product.name,
                'price': float(product.price),
                'quantity': qty,
                'total': float(item_total),
                'image': image_url
            })

    return jsonify({
        'items': cart_items,
        'subtotal': float(cart_subtotal),
        'total_items': sum(cart_session.values())
    })


@app.route('/update-cart/<int:product_id>', methods=['POST'])
def update_cart(product_id):
    action = request.json.get('action') # 'increase', 'decrease', or 'remove'
    cart = session.get('cart', {})
    prod_id_str = str(product_id)

    if prod_id_str in cart:
        if action == 'increase':
            cart[prod_id_str] += 1
        elif action == 'decrease':
            cart[prod_id_str] -= 1
            if cart[prod_id_str] <= 0:
                cart.pop(prod_id_str) # Remove if it hits 0
        elif action == 'remove':
            cart.pop(prod_id_str)
            
        session.modified = True

    # Recalculate totals
    cart_subtotal = 0
    item_total = 0
    for pid, qty in cart.items():
        p = Product.query.get(int(pid))
        if p:
            cart_subtotal += p.price * qty
            if pid == prod_id_str:
                item_total = p.price * qty

    shipping_fee = 500 if cart_subtotal > 0 else 0
    final_total = cart_subtotal + shipping_fee

    return jsonify({
        'success': True,
        'total_items': sum(cart.values()),
        'cart_subtotal': cart_subtotal,
        'shipping_fee': shipping_fee,
        'final_total': final_total,
        'item_qty': cart.get(prod_id_str, 0),
        'item_total': item_total
    })


@app.route('/payment-callback')
def payment_callback():
    # Pesapal sends the user back here after payment
    order_tracking_id = request.args.get('OrderTrackingId')
    order_merchant_reference = request.args.get('OrderMerchantReference')
    
    # Normally, you would check the database to mark the order as 'Paid' here!
    flash('Payment successful! Your order is being processed.', 'success')
    return redirect(url_for('index'))

@app.route('/ipn')
def pesapal_ipn():
    tracking_id = request.args.get('OrderTrackingId')
    merchant_reference = request.args.get('OrderMerchantReference')
    notification_type = request.args.get('OrderNotificationType')

    print(f"--- IPN PING RECEIVED: Order {merchant_reference} ---")

    if merchant_reference:
        order = Order.query.filter_by(mpesa_receipt=merchant_reference).first()

        if order:
            if order.status != 'Paid':
                order.status = 'Paid'

                for item in order.items:
                    product = Product.query.get(item.product_id)
                    if product:
                        product.stock_quantity -= item.quantity

                        if product.stock_quantity < 0:
                            product.stock_quantity = 0
                    
                db.session.commit()
                print(f"SUCCESS: Order {merchant_reference} has been marked as paid.")
            else:
                print(f"WARNING: Received IPN for unknown order: {merchant_reference}")
        else:
            print(f"WARNING: Received IPN for unknown order: {merchant_reference}")

    return jsonify({
        "orderNotificationType": notification_type,
        "orderTrackingId": tracking_id,
        "orderMerchantReference": merchant_reference,
        "status": 200
    })


@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    cart_session = session.get('cart', {})
    if not cart_session:
        flash("Your Cart is empty. <a href='{}'>Continue Shopping</a>".format(url_for('index')), 'error')
        return redirect(url_for('index'))
    
    cart_items = []
    cart_subtotal = 0
    for pid, qty in cart_session.items():
        product = db.session.get(Product, int(pid))
        if product:
            item_total = product.price * qty
            cart_subtotal += item_total
            cart_items.append({
                'product': product,
                'quantity': qty,
                'total': item_total
            })

    shipping_fee = 0
    final_total = cart_subtotal + shipping_fee

    # Pay now
    if request.method == 'POST':
        for pid, qty in cart_session.items():
            check_product = db.session.get(Product, int(pid))
            if not check_product:
                flash("An item in your cart is no longer available.", "error")
                return redirect(url_for('checkout'))
            
            if check_product.stock_quantity < qty:
                cart_session[pid] = check_product.stock_quantity
                session['cart'] = cart_session
                session.modified = True

                flash(f"We adjusted your cart! We only had {check_product.stock_quantity} '{check_product.name}' left in stock.", "warning")
                return redirect(url_for('checkout'))
            
        email = request.form.get('email') or 'customer@voye.ke'
        first_name = request.form.get('first_name') or 'Customer'
        last_name = request.form.get('last_name') or 'Customer'
        phone = request.form.get('phone') or '0722000000'
        address = request.form.get('address') or 'Nairobi, Kenya'
        city = request.form.get('city') or 'Nairobi'

        try:
            print("--STARTING PESAPALM TRANSACTION--")

            auth_url = f"{PESAPAL_BASE_URL}/api/Auth/RequestToken"
            auth_payload = {"consumer_key": PESAPAL_CONSUMER_KEY, "consumer_secret": PESAPAL_CONSUMER_SECRET}
            auth_response = requests.post(auth_url, json=auth_payload, headers={"Accept": "application/json"}).json()

            token = auth_response.get('token')
            if not token:
                flash("Payment gateway error. Please try again.", "error")
                return redirect(url_for('checkout'))
            
            headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

            ipn_url = f"{PESAPAL_BASE_URL}/api/URLSetup/RegisterIPN"
            ipn_payload = {
                "url": url_for('pesapal_ipn', _external=True, _scheme='https'),
                "ipn_notification_type": "GET"
            }

            ipn_response = requests.post(ipn_url, json=ipn_payload, headers=headers).json()
            ipn_id = ipn_response.get('ipn_id')
            if not ipn_id:
                flash("Payment gateway error. Please try again.", "error")
                return redirect(url_for('checkout'))
            
            order_url = f"{PESAPAL_BASE_URL}/api/Transactions/SubmitOrderRequest"
            order_reference = str(uuid.uuid4())

            order_payload = {
                "id": order_reference,
                "currency": "KES",
                "amount": float(final_total),
                "description": f"Voye Order for {first_name}",
                "callback_url": url_for('payment_callback', _external=True, _scheme='https'),
                "notification_id": ipn_id,
                "billing_address": {
                    "email_address": email,
                    "phone_number": phone,
                    "country_code": "KE",
                    "first_name": first_name,
                    "last_name": last_name,
                    "line_1": address,
                    "line_2": "",       
                    "city": city,
                    "state": "",        
                    "postal_code": "",  
                    "zip_code": ""  
                }
            }

            order_response = requests.post(order_url, json=order_payload, headers=headers).json()
            print(f"3. Order Response: {order_response}")

            if "redirect_url" in order_response:
                customer = Customer.query.filter_by(email=email).first()
                if not customer:
                    combined_name = f"{first_name} {last_name}"
                    customer = Customer(
                        full_name=combined_name,
                        email=email,
                        phone_number=phone
                    )
                    db.session.add(customer)
                    db.session.flush()

                new_order = Order(
                    user_id=customer.id,
                    total_amount=final_total,
                    status="Pending",
                    mpesa_receipt=order_reference
                )
                db.session.add(new_order)
                db.session.flush()

                for pid, qty in cart_session.items():
                    product = db.session.get(Product, int(pid))
                    if product:
                        new_item = OrderItem(
                            order_id=new_order.id,
                            product_id=product.id,
                            quantity=qty,
                            price=product.price
                        )
                        db.session.add(new_item)
                
                db.session.commit()
                
                print("SUCCESS! Redirecting to Pesapal...")
                session.pop('cart', None)
                return redirect(order_response['redirect_url'])
            else:
                print("ERROR: Missing redirect_url in Pesapal response.")
                flash("Payment gateway error. Please try again.", "error")
                return redirect(url_for('checkout'))
            
        except Exception as e:
            print(f"CRITICAL PYTHON ERROR: {e}")
            flash("An error occurred during checkout.", "error")
            return redirect(url_for('checkout'))
    
    return render_template('checkout.html',
                           cart_items=cart_items,
                           cart_subtotal=cart_subtotal, 
                           shipping_fee=shipping_fee, 
                           final_total=final_total)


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
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        admin = Admin.query.filter_by(email=email).first()

        if not admin or not check_password_hash(admin.password, password):
            flash('Invalid email or password.', 'error')
            return redirect(url_for('admin_login'))

        login_user(admin)
        flash('Logged in successfully!', 'success')
        return redirect(url_for('dashboard'))
    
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
    search_query = request.args.get('q', '')
    page = request.args.get('page', 1, type=int)

    query = Product.query
    if search_query:
        query = query.filter(
            (Product.name.ilike(f'%{search_query}%')) |
            (Product.description.ilike(f'%{search_query}%'))
        )
    
    pagination = query.order_by(Product.created_at.desc()).paginate(page=page, per_page=5, error_out=False)

    return render_template('admin/products_list.html', pagination=pagination, search_query=search_query)


@app.route('/admin/product/add', methods=['GET', 'POST'])
@login_required
def add_product():
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        price = request.form.get('price')
        stock_quantity = request.form.get('stock_quantity')

        new_product = Product(
            name=name,
            description=description,
            price=price,
            stock_quantity=stock_quantity
        )
        db.session.add(new_product)
        db.session.flush()

        files = request.files.getlist('product_images')

        for index, file in enumerate(files):
            if file and file.filename != '':
                filename = secure_filename(file.filename)

                file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(file_path)

                new_image = ProductImage(
                    product_id=new_product.id,
                    image_path=f"uploads/products/{filename}", # Store relative path
                    is_primary=(index == 0)
                )
                db.session.add(new_image)

        db.session.commit()
        flash('Product added successfully!', 'success')
        return redirect(url_for('products_list'))
    return render_template('admin/add_product.html')

@app.route('/admin/product/delete/<int:product_id>', methods=['POST'])
@login_required
def delete_product(product_id):
    product = Product.query.get_or_404(product_id)

    for image in product.images:
        image_path = os.path.join(app.config['UPLOAD_FOLDER'], os.path.basename(image.image_path))
        if os.path.exists(image_path):
            os.remove(image_path)

    db.session.delete(product)
    db.session.commit()

    flash(f'Product "{product.name}" deleted successfully.', 'success')
    return redirect(url_for('products_list'))



@app.route('/admin/product/edit/<int:product_id>', methods=['GET','POST'])
@login_required
def edit_product(product_id):
    product = Product.query.get_or_404(product_id)

    if request.method == 'POST':
        product.name = request.form.get('name')
        product.description = request.form.get('description')
        product.price = request.form.get('price')
        product.stock_quantity = request.form.get('stock_quantity')
        
        product.is_active = 'is_active' in request.form

        db.session.commit()
        flash(f'Product "{product.name}" updated successfully!', 'success')
        return redirect(url_for('products_list'))
    return render_template('admin/edit_product.html', product=product)

@app.route('/admin/order/<int:order_id>', methods=['GET', 'POST'])
@login_required
def order_details(order_id):
    order = Order.query.get_or_404(order_id)

    customer = Customer.query.get(order.user_id)

    order_items = OrderItem.query.filter_by(order_id=order.id).all()

    if request.method == 'POST':
        new_status = request.form.get('status')
        courier_name = request.form.get('courier_name')
        tracking_number = request.form.get('tracking_number')
        
        if new_status == 'Paid' and order.status != 'Paid':
            for item in order_items:
                product = Product.query.get(item.product_id)

                if product:
                    product.stock_quantity -= item.quantity

                    if product.stock_quantity < 0:
                        product.stock_quantity = 0

        
        if new_status in ['Pending', 'Paid', 'Dispatched', 'Delivered', 'Cancelled']:
            order.status = new_status
        if courier_name:
            order.courier_name = courier_name
        if tracking_number:
            order.tracking_number = tracking_number

        db.session.commit()
        flash(f'Order #{order.id} delivery details updated and stock adjusted.', 'success')
        return redirect(url_for('order_details', order_id=order.id))
    
    return render_template(
        'admin/order_details.html',
        order=order,
        customer=customer,
        order_items=order_items
    )


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        print("PostgreSQL Database tables created successfully!")
        
    app.run(debug=True)