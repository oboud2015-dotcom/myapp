from flask import Flask, render_template_string, request, redirect, url_for, send_file
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_sqlalchemy import SQLAlchemy
import hashlib, datetime, io, csv, os
from reportlab.pdfgen import canvas

app = Flask(__name__)
app.secret_key = "secret123"

# SQLite (يشتغل على Render مباشرة)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///db.sqlite3'
db = SQLAlchemy(app)

login_manager = LoginManager(app)

# ===== Models =====
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String, unique=True)
    password = db.Column(db.String)
    role = db.Column(db.String)

class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String)
    date = db.Column(db.String)
    price = db.Column(db.Float)
    cost = db.Column(db.Float)
    profit = db.Column(db.Float)
    deleted = db.Column(db.Integer, default=0)

# ===== Utils =====
def hash_pw(p):
    return hashlib.sha256(p.encode()).hexdigest()

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ===== Setup =====
@app.before_first_request
def create():
    db.create_all()
    if not User.query.filter_by(username="admin").first():
        db.session.add(User(username="admin", password=hash_pw("123456"), role="admin"))
        db.session.commit()

# ===== Login =====
@app.route("/", methods=["GET","POST"])
def login():
    if request.method == "POST":
        u = request.form["user"]
        p = request.form["pass"]

        user = User.query.filter_by(username=u).first()
        if user and user.password == hash_pw(p):
            login_user(user)
            return redirect("/dashboard")

    return render_template_string("""
    <style>
    body{background:#121212;color:white;text-align:center;font-family:Arial}
    input,button{padding:10px;margin:5px}
    </style>

    <h2>Login</h2>
    <form method="post">
    <input name="user" placeholder="Username"><br>
    <input name="pass" type="password"><br>
    <button>Login</button>
    </form>
    """)

# ===== Dashboard =====
@app.route("/dashboard", methods=["GET","POST"])
@login_required
def dashboard():

    if request.method == "POST":
        name = request.form["name"]
        price = float(request.form["price"])
        workers = float(request.form["workers"])
        engineer = float(request.form["engineer"])
        car = float(request.form["car"])

        cost = workers + engineer + car
        profit = price - cost

        db.session.add(Event(
            name=name,
            date=str(datetime.date.today()),
            price=price,
            cost=cost,
            profit=profit
        ))
        db.session.commit()

    events = Event.query.filter_by(deleted=0).all()
    total = sum(e.profit for e in events)

    return render_template_string("""
    <style>
    body{background:#121212;color:white;text-align:center}
    input,button{padding:10px;margin:5px}
    </style>

    <h2>Dashboard</h2>

    <p>عدد الحفلات: {{events|length}}</p>
    <p>إجمالي الأرباح: {{total}}</p>

    <form method="post">
    <input name="name" placeholder="اسم الحفلة"><br>
    <input name="price" placeholder="السعر"><br>
    <input name="workers" placeholder="عمال"><br>
    <input name="engineer" placeholder="مهندس"><br>
    <input name="car" placeholder="سيارة"><br>
    <button>إضافة</button>
    </form>

    <h3>الحفلات</h3>
    {% for e in events %}
    <p>
    {{e.id}} | {{e.name}} | {{e.profit}}
    {% if role in ['admin','manager'] %}
    <a href="/delete/{{e.id}}">🗑️</a>
    {% endif %}
    <a href="/invoice/{{e.id}}">📄 PDF</a>
    </p>
    {% endfor %}

    <a href="/export">📥 CSV</a><br>
    <a href="/logout">خروج</a>
    """, events=events, total=total, role=current_user.role)

# ===== Delete =====
@app.route("/delete/<int:id>")
@login_required
def delete(id):
    if current_user.role not in ["admin","manager"]:
        return "ممنوع"

    e = Event.query.get(id)
    e.deleted = 1
    db.session.commit()

    return redirect("/dashboard")

# ===== PDF =====
@app.route("/invoice/<int:id>")
@login_required
def invoice(id):
    e = Event.query.get(id)

    file = f"invoice_{id}.pdf"
    c = canvas.Canvas(file)

    c.drawString(100,750,f"Event: {e.name}")
    c.drawString(100,730,f"Date: {e.date}")
    c.drawString(100,710,f"Profit: {e.profit}")

    c.save()
    return send_file(file, as_attachment=True)

# ===== CSV =====
@app.route("/export")
@login_required
def export():
    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(["name","profit"])

    for e in Event.query.filter_by(deleted=0):
        writer.writerow([e.name, e.profit])

    output.seek(0)

    return send_file(
        io.BytesIO(output.read().encode()),
        mimetype="text/csv",
        as_attachment=True,
        download_name="report.csv"
    )

@app.route("/logout")
def logout():
    logout_user()
    return redirect("/")

# مهم لـ Render
if __name__ == "__main__":
    app.run()