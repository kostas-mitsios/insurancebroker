from flask import Flask, render_template, redirect, url_for, request
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from app.models import db, User, Customer, Package, Company, PackageLog

app = Flask(__name__)
app.config["SECRET_KEY"] = "CHANGE_THIS_SECRET"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///db.sqlite"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.before_first_request
def setup():
    db.create_all()
    db.engine.execute("PRAGMA journal_mode=WAL;")

    # Create default users
    if not User.query.first():
        u1 = User(username="admin", password=generate_password_hash("admin123"))
        u2 = User(username="staff", password=generate_password_hash("staff123"))
        db.session.add_all([u1, u2])
        db.session.commit()

@app.route("/", methods=["GET", "POST"])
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
    return render_template("dashboard.html")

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
    companies = Company.query.all()
    if request.method == "POST":
        company_name = request.form["company"]
        company = Company.query.filter_by(company=company_name).first()
        if not company:
            company = Company(company=company_name)
            db.session.add(company)
            db.session.commit()

        p = Package(
            package_name=request.form["package_name"],
            company_id=company.id,
            price=float(request.form["price"]),
            created_by=current_user.id
        )
        db.session.add(p)
        db.session.commit()
        return redirect(url_for("packages"))

    return render_template("add_package.html", companies=companies)

# ---------------- PACKAGE LOG ----------------

@app.route("/log-package/<int:customer_id>", methods=["GET", "POST"])
@login_required
def log_package(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    packages = Package.query.all()

    if request.method == "POST":
        pkg = Package.query.get(int(request.form["package_id"]))
        log = PackageLog(
            customer_id=customer.id,
            package_id=pkg.id,
            price=pkg.price,
            logged_by=current_user.id
        )
        customer.packages_bought += 1

        db.session.add(log)
        db.session.commit()
        return redirect(url_for("customers"))

    return render_template("log_package.html", customer=customer, packages=packages)

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
