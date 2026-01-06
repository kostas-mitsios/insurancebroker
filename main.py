from flask import Flask, render_template, redirect, url_for, request
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Customer, Package, Company, CustomerPackage
import os
from datetime import datetime

app = Flask(__name__)
app.config["SECRET_KEY"] = "CHANGE_THIS_SECRET"

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "db.sqlite")

app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{DB_PATH}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def init_db():
    with app.app_context():
        db.create_all()
        db.session.execute(db.text("PRAGMA journal_mode=WAL;"))

        if not User.query.first():
            admin = User(
                username="admin",
                password=generate_password_hash("admin123")
            )
            staff = User(
                username="staff",
                password=generate_password_hash("staff123")
            )
            db.session.add_all([admin, staff])
            db.session.commit()

init_db()

@app.route("/")
def index():
    return redirect(url_for("dashboard"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(username=request.form["username"]).first()
        if user and check_password_hash(user.password, request.form["password"]):
            login_user(user)
            return redirect(url_for("dashboard"))
    return render_template("login.html")


@app.route("/dashboard")
@login_required
def dashboard():
    total_customers = Customer.query.count()
    active_packages = Package.query.filter_by(active=True).count()
    pending_payments = CustomerPackage.query.filter_by(
        payment_status="Payment Pending"
    ).count()

    return render_template(
        "dashboard.html",
        total_customers=total_customers,
        active_packages=active_packages,
        pending_payments=pending_payments
    )

# ---------------- CUSTOMERS ----------------

@app.route("/customers")
@login_required
def customers():
    data = Customer.query.all()
    return render_template("customers.html", customers=data)

@app.route("/customers/add", methods=["GET", "POST"])
@login_required
def add_customer():
    if request.method == "POST":
        c = Customer(
            full_name=request.form["full_name"],
            email=request.form["email"],
            phone1=request.form["phone1"],
            phone2=request.form["phone2"],
            created_by=current_user.id
        )
        db.session.add(c)
        db.session.commit()
        return redirect(url_for("customers"))
    return render_template("add_customer.html")

# ---------------- PACKAGES ----------------

@app.route("/packages")
@login_required
def packages():
    return render_template("packages.html", packages=Package.query.all())

@app.route("/packages/add", methods=["GET", "POST"])
@login_required
def add_package():
    companies = Company.query.order_by(Company.name).all()

    if request.method == "POST":
        active_value = request.form.get("active") == "true"

        package = Package(
            package_name=request.form["package_name"],
            company_id=request.form["company_id"],
            default_price=request.form["price"],
            active=active_value,
            created_by=current_user.id
        )
        db.session.add(package)
        db.session.commit()
        return redirect(url_for("packages"))

    return render_template("add_package.html", companies=companies)

@app.route("/customer/<int:customer_id>/add-package", methods=["GET", "POST"])
@login_required
def add_package_to_customer(customer_id):
    show_inactive = request.args.get("show_inactive") == "true"
    customer = Customer.query.get_or_404(customer_id)

    packages_query = Package.query
    if not show_inactive:
        packages_query = packages_query.filter_by(active=True)

    packages = packages_query.all()

    if request.method == "POST":
        # Parse dates correctly
        start_date = datetime.strptime(
            request.form["start_date"], "%Y-%m-%d"
        ).date()

        end_date = datetime.strptime(
            request.form["end_date"], "%Y-%m-%d"
        ).date()

        status = request.form["payment_status"]

        # Handle payment date safely
        payment_date_raw = request.form.get("payment_date")
        payment_date = None

        if status == "Paid":
            if not payment_date_raw:
                # Paid MUST have date
                return "Payment date required for Paid status", 400

            payment_date = datetime.strptime(
                payment_date_raw, "%Y-%m-%d"
            ).date()

        # Create record
        cp = CustomerPackage(
            customer_id=customer.id,
            package_id=request.form["package_id"],
            start_date=start_date,
            end_date=end_date,
            price_at_purchase=float(request.form["price"]),
            payment_status=status,
            payment_date=payment_date,
            created_by=current_user.id
        )

        db.session.add(cp)
        db.session.commit()

        return redirect(url_for("customers"))

    return render_template(
        "add_customer_package.html",
        customer=customer,
        packages=packages,
        show_inactive=show_inactive
    )

@app.route("/customer/<int:customer_id>")
@login_required
def customer_detail(customer_id):
    customer = Customer.query.get_or_404(customer_id)

    packages = CustomerPackage.query.filter_by(
        customer_id=customer.id
    ).order_by(CustomerPackage.start_date.desc()).all()

    return render_template(
        "customer_detail.html",
        customer=customer,
        packages=packages
    )

@app.route("/customer/<int:customer_id>/edit", methods=["GET", "POST"])
@login_required
def edit_customer(customer_id):
    customer = Customer.query.get_or_404(customer_id)

    if request.method == "POST":
        customer.full_name = request.form["full_name"]
        customer.email = request.form["email"]
        customer.phone1 = request.form["phone1"]
        customer.phone2 = request.form["phone2"]

        db.session.commit()
        return redirect(url_for("customer_detail", customer_id=customer.id))

    return render_template("edit_customer.html", customer=customer)


@app.route("/customer-package/<int:cp_id>/edit", methods=["GET", "POST"])
@login_required
def edit_customer_package(cp_id):
    cp = CustomerPackage.query.get_or_404(cp_id)

    if request.method == "POST":
        status = request.form["payment_status"]
        payment_date_raw = request.form.get("payment_date")

        payment_date = None
        if status == "Paid":
            if not payment_date_raw:
                return "Payment date required", 400
            payment_date = datetime.strptime(
                payment_date_raw, "%Y-%m-%d"
            ).date()

        cp.payment_status = status
        cp.payment_date = payment_date

        db.session.commit()
        return redirect(url_for("customer_detail", customer_id=cp.customer_id))

    return render_template("edit_customer_package.html", cp=cp)

@app.route("/pending-payments")
@login_required
def pending_payments():
    records = (
        CustomerPackage.query
        .filter_by(payment_status="Payment Pending")
        .order_by(CustomerPackage.start_date.asc())
        .all()
    )

    return render_template(
        "pending_payments.html",
        records=records
    )

@app.route("/companies")
@login_required
def companies():
    companies = Company.query.order_by(Company.name).all()
    return render_template("companies.html", companies=companies)


@app.route("/companies/add", methods=["GET", "POST"])
@login_required
def add_company():
    if request.method == "POST":
        company = Company(name=request.form["name"])
        db.session.add(company)
        db.session.commit()
        return redirect(url_for("companies"))

    return render_template("add_company.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
