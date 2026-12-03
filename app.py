# -*- coding: utf-8 -*-
import os
from datetime import datetime, date
from zoneinfo import ZoneInfo
from functools import wraps

from flask import Flask, request, jsonify, session, redirect, url_for, render_template
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "CHANGE-THIS-SECRET-KEY-BEFORE-DEPLOY")
db_url = os.environ.get("DATABASE_URL", "sqlite:///market.db")
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)


class Market(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    market_id = db.Column(db.Integer, db.ForeignKey("market.id"), nullable=False, index=True)
    username = db.Column(db.String(80), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="seller")
    active = db.Column(db.Boolean, nullable=False, default=True)
    __table_args__ = (db.UniqueConstraint("market_id", "username", name="uq_market_username"),)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    market_id = db.Column(db.Integer, db.ForeignKey("market.id"), nullable=False, index=True)
    barcode = db.Column(db.String(80), nullable=False)
    name = db.Column(db.String(160), nullable=False)
    cost = db.Column(db.Float, nullable=False, default=0)
    price = db.Column(db.Float, nullable=False, default=0)
    discount_price = db.Column(db.Float, nullable=True)
    stock = db.Column(db.Integer, nullable=False, default=0)
    __table_args__ = (db.UniqueConstraint("market_id", "barcode", name="uq_market_barcode"),)


class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    market_id = db.Column(db.Integer, db.ForeignKey("market.id"), nullable=False, index=True)
    seller_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    seller_name = db.Column(db.String(80), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(ZoneInfo('Asia/Baku')).replace(tzinfo=None), index=True)
    total = db.Column(db.Float, nullable=False, default=0)
    profit = db.Column(db.Float, nullable=False, default=0)


class SaleItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sale_id = db.Column(db.Integer, db.ForeignKey("sale.id"), nullable=False, index=True)
    product_id = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(160), nullable=False)
    barcode = db.Column(db.String(80), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    cost_each = db.Column(db.Float, nullable=False)
    original_price = db.Column(db.Float, nullable=False)
    sold_price = db.Column(db.Float, nullable=False)
    line_total = db.Column(db.Float, nullable=False)
    line_profit = db.Column(db.Float, nullable=False)


def current_user():
    if not session.get("user_id"):
        return None
    return db.session.get(User, session["user_id"])


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        u = current_user()
        if not u or not u.active:
            session.clear()
            return redirect(url_for("home"))
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        u = current_user()
        if not u or not u.active:
            session.clear()
            return jsonify(error="Daxil olun"), 401
        if u.role != "admin":
            return jsonify(error="Bu bölmə yalnız admin üçündür"), 403
        return fn(*args, **kwargs)
    return wrapper


def money(x):
    return round(float(x or 0), 2)


@app.get("/")
def home():
    if current_user():
        return redirect(url_for("dashboard"))
    return render_template("index.html")


@app.post("/register")
def register():
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""
    market_name = (request.form.get("market_name") or "").strip()
    if not all([username, password, market_name]):
        return render_template("index.html", error="Bütün xanaları doldurun.")
    if len(password) < 8:
        return render_template("index.html", error="Şifrə ən azı 8 simvol olmalıdır.")
    market = Market(name=market_name)
    db.session.add(market)
    db.session.flush()
    user = User(market_id=market.id, username=username,
                password_hash=generate_password_hash(password),
                role="admin", active=True)
    db.session.add(user)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return render_template("index.html", error="Bu istifadəçi adı həmin marketdə artıq mövcuddur.")
    session["user_id"] = user.id
    return redirect(url_for("dashboard"))


@app.post("/login")
def login():
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""
    market_name = (request.form.get("market_name") or "").strip()
    market = Market.query.filter(func.lower(Market.name) == market_name.lower()).first()
    user = User.query.filter_by(market_id=market.id, username=username).first() if market else None
    if not user or not user.active or not check_password_hash(user.password_hash, password):
        return render_template("index.html", error="Market adı, istifadəçi adı və ya şifrə yanlışdır.")
    session.clear()
    session["user_id"] = user.id
    return redirect(url_for("dashboard"))


@app.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.get("/dashboard")
@login_required
def dashboard():
    u = current_user()
    market = db.session.get(Market, u.market_id)
    return render_template("dashboard.html", user=u, market=market)


@app.get("/api/products")
@login_required
def products():
    u = current_user()
    # Satıcıya alış qiyməti və mümkün qazanc heç vaxt göndərilmir.
    rows = Product.query.filter_by(market_id=u.market_id).order_by(Product.name).all()
    data = []
    for p in rows:
        item = {"id": p.id, "barcode": p.barcode, "name": p.name,
                "price": money(p.price), "discount_price": money(p.discount_price) if p.discount_price is not None else None,
                "stock": p.stock}
        if u.role == "admin":
            item["cost"] = money(p.cost)
        data.append(item)
    return jsonify(products=data)


@app.post("/api/products")
@admin_required
def add_product():
    u = current_user()
    d = request.get_json(force=True)
    try:
        name = str(d.get("name", "")).strip()
        barcode = str(d.get("barcode", "")).strip()
        cost, price = float(d.get("cost", 0)), float(d.get("price", 0))
        stock = int(d.get("stock", 0))
        discount = d.get("discount_price")
        discount = None if discount in (None, "") else float(discount)
        if not name or not barcode or cost < 0 or price < 0 or stock < 0:
            raise ValueError()
        if discount is not None and (discount < 0 or discount > price):
            return jsonify(error="Endirimli qiymət 0-dan kiçik və satış qiymətindən böyük ola bilməz."), 400
    except (ValueError, TypeError):
        return jsonify(error="Məlumatları düzgün daxil edin."), 400
    p = Product(market_id=u.market_id, name=name, barcode=barcode, cost=cost,
                price=price, discount_price=discount, stock=stock)
    db.session.add(p)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify(error="Bu barkod artıq mövcuddur."), 400
    return jsonify(ok=True)


@app.put("/api/products/<int:pid>")
@admin_required
def update_product(pid):
    u = current_user()
    p = Product.query.filter_by(id=pid, market_id=u.market_id).first_or_404()
    d = request.get_json(force=True)
    try:
        p.name = str(d.get("name", p.name)).strip()
        p.barcode = str(d.get("barcode", p.barcode)).strip()
        p.cost = float(d.get("cost", p.cost))
        p.price = float(d.get("price", p.price))
        p.stock = int(d.get("stock", p.stock))
        discount = d.get("discount_price")
        p.discount_price = None if discount in (None, "") else float(discount)
        if not p.name or not p.barcode or min(p.cost, p.price, p.stock) < 0:
            raise ValueError()
        if p.discount_price is not None and (p.discount_price < 0 or p.discount_price > p.price):
            raise ValueError()
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify(error="Məlumatlar düzgün deyil və ya barkod təkrarlanır."), 400
    return jsonify(ok=True)


@app.delete("/api/products/<int:pid>")
@admin_required
def delete_product(pid):
    u = current_user()
    p = Product.query.filter_by(id=pid, market_id=u.market_id).first_or_404()
    db.session.delete(p)
    db.session.commit()
    return jsonify(ok=True)


@app.post("/api/sales")
@login_required
def make_sale():
    u = current_user()
    d = request.get_json(force=True)
    items = d.get("items", [])
    if not items:
        return jsonify(error="Satış siyahısı boşdur."), 400
    prepared, total, profit = [], 0.0, 0.0
    try:
        for item in items:
            pid, qty = int(item["product_id"]), int(item["quantity"])
            if qty < 1:
                raise ValueError()
            p = Product.query.filter_by(id=pid, market_id=u.market_id).with_for_update().first()
            if not p or p.stock < qty:
                return jsonify(error=f"{p.name if p else 'Məhsul'} üçün stok kifayət etmir."), 400
            sold_price = p.discount_price if p.discount_price is not None else p.price
            line_total = sold_price * qty
            line_profit = (sold_price - p.cost) * qty
            prepared.append((p, qty, sold_price, line_total, line_profit))
            total += line_total
            profit += line_profit
        sale = Sale(market_id=u.market_id, seller_id=u.id, seller_name=u.username,
                    total=money(total), profit=money(profit))
        db.session.add(sale)
        db.session.flush()
        for p, qty, sold_price, line_total, line_profit in prepared:
            p.stock -= qty
            db.session.add(SaleItem(sale_id=sale.id, product_id=p.id, name=p.name,
                barcode=p.barcode, quantity=qty, cost_each=p.cost,
                original_price=p.price, sold_price=sold_price,
                line_total=money(line_total), line_profit=money(line_profit)))
        db.session.commit()
        return jsonify(ok=True, sale_id=sale.id, total=money(total))
    except (KeyError, ValueError, TypeError):
        db.session.rollback()
        return jsonify(error="Satış məlumatları düzgün deyil."), 400
    except Exception:
        db.session.rollback()
        return jsonify(error="Satış zamanı xəta baş verdi. Yenidən yoxlayın."), 500


@app.get("/api/history")
@admin_required
def history():
    u = current_user()
    day = request.args.get("date", date.today().isoformat())
    try:
        chosen = date.fromisoformat(day)
    except ValueError:
        return jsonify(error="Tarix düzgün deyil."), 400
    start = datetime.combine(chosen, datetime.min.time())
    end = datetime.combine(chosen, datetime.max.time())
    sales = Sale.query.filter(Sale.market_id == u.market_id,
        Sale.created_at >= start, Sale.created_at <= end).order_by(Sale.created_at.desc()).all()
    result = []
    for s in sales:
        items = SaleItem.query.filter_by(sale_id=s.id).all()
        result.append({"time": s.created_at.strftime("%H:%M:%S"), "seller": s.seller_name,
            "total": money(s.total), "profit": money(s.profit),
            "items": [{"name": i.name, "barcode": i.barcode, "quantity": i.quantity,
                       "sold_price": money(i.sold_price), "original_price": money(i.original_price)}
                      for i in items]})
    return jsonify(sales=result, total=money(sum(s.total for s in sales)),
                   profit=money(sum(s.profit for s in sales)))


@app.get("/api/stock-profit")
@admin_required
def stock_profit():
    u = current_user()
    rows = Product.query.filter_by(market_id=u.market_id).all()
    cost_total = sum(p.cost * p.stock for p in rows)
    sale_total = sum((p.discount_price if p.discount_price is not None else p.price) * p.stock for p in rows)
    return jsonify(stock_count=sum(p.stock for p in rows), cost_total=money(cost_total),
                   sale_total=money(sale_total), possible_profit=money(sale_total-cost_total))


@app.get("/api/sellers")
@admin_required
def sellers():
    u = current_user()
    rows = User.query.filter_by(market_id=u.market_id, role="seller").order_by(User.username).all()
    return jsonify(sellers=[{"id": x.id, "username": x.username, "active": x.active} for x in rows])


@app.post("/api/sellers")
@admin_required
def add_seller():
    u = current_user()
    d = request.get_json(force=True)
    username, password = str(d.get("username", "")).strip(), str(d.get("password", ""))
    if not username or len(password) < 8:
        return jsonify(error="İstifadəçi adı yazın, şifrə ən azı 8 simvol olsun."), 400
    user = User(market_id=u.market_id, username=username,
                password_hash=generate_password_hash(password), role="seller")
    db.session.add(user)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify(error="Bu satıcı adı artıq mövcuddur."), 400
    return jsonify(ok=True)


@app.delete("/api/sellers/<int:sid>")
@admin_required
def delete_seller(sid):
    u = current_user()
    seller = User.query.filter_by(id=sid, market_id=u.market_id, role="seller").first_or_404()
    seller.active = False
    db.session.commit()
    return jsonify(ok=True)


@app.get("/health")
def health():
    return {"status": "ok"}


with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
