import json
import os
import re
import secrets
from decimal import Decimal
from urllib.parse import quote

from flask import Flask, Response, abort, flash, redirect, render_template, request, session, url_for

app = Flask(__name__, static_folder="wwwroot", static_url_path="/assets")
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "development-only-change-me")
app.config.update(SESSION_COOKIE_NAME=".Mashtal.Session", SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024 + 64 * 1024


@app.context_processor
def csrf_context():
    token = session.setdefault("csrf_token", secrets.token_urlsafe(32))
    return {"csrf_token": token}


@app.before_request
def protect_posts():
    if request.method == "POST":
        expected = session.get("csrf_token", "")
        supplied = request.form.get("csrf_token", "")
        if not expected or not secrets.compare_digest(expected, supplied):
            abort(400)


def connection():
    dsn = os.environ.get("ConnectionStrings__Neon") or os.environ.get("DATABASE_URL")
    if not dsn:
        return None
    import psycopg
    return psycopg.connect(dsn, row_factory=__import__("psycopg.rows", fromlist=["dict_row"]).dict_row)


def catalog(scope="plants", kind=None, search=None):
    db = connection()
    if db is None:
        return []
    category = {"honey": "honey", "vinegar": "vinegar", "oils": "oil", "oil": "oil"}.get(kind)
    where = ["is_visible = true"]
    params = []
    if scope == "natural":
        where.append("category <> 'plant'")
        if category:
            where.append("category = %s"); params.append(category)
    else:
        where.append("category = 'plant'")
    if search and search.strip():
        where.append("name ILIKE %s ESCAPE '\\'")
        params.append("%" + re.sub(r"([%_\\])", r"\\\1", search.strip()) + "%")
    with db:
        with db.cursor() as cur:
            cur.execute("SELECT id,name,category,description,price,is_visible,is_available FROM product WHERE " + " AND ".join(where) + " ORDER BY name", params)
            return cur.fetchall()


def product(pid, available_only=False):
    db = connection()
    if db is None: return None
    with db:
        with db.cursor() as cur:
            cur.execute("SELECT id,name,category,description,price,is_visible,is_available FROM product WHERE id=%s AND is_visible=true" + (" AND is_available=true" if available_only else ""), (pid,))
            return cur.fetchone()


def admin_required():
    if not os.environ.get("ADMIN_PASSWORD"):
        abort(503, "إدارة الصور غير مفعّلة؛ عيّن ADMIN_PASSWORD أولاً.")
    if not session.get("admin_authenticated"):
        return redirect(url_for("admin_login"))
    return None


@app.get("/media/products/<int:id>")
def product_image(id):
    db = connection()
    if db is None:
        abort(404)
    with db:
        with db.cursor() as cur:
            cur.execute("SELECT image_data,image_mime_type FROM product WHERE id=%s AND is_visible=true", (id,))
            row = cur.fetchone()
    if not row or not row["image_data"]:
        return app.send_static_file("images/fixed.png")
    return Response(bytes(row["image_data"]), mimetype=row["image_mime_type"], headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"})


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if not os.environ.get("ADMIN_PASSWORD"):
        abort(503, "عيّن ADMIN_PASSWORD لتفعيل إدارة الصور.")
    if request.method == "POST":
        supplied = request.form.get("password", "")
        if secrets.compare_digest(supplied, os.environ["ADMIN_PASSWORD"]):
            session["admin_authenticated"] = True
            return redirect(url_for("admin_products"))
        flash("كلمة المرور غير صحيحة.")
    return render_template("admin_login.html", title="دخول الإدارة")


@app.post("/admin/logout")
def admin_logout():
    session.pop("admin_authenticated", None)
    return redirect(url_for("admin_login"))


@app.route("/admin/products", methods=["GET", "POST"])
def admin_products():
    denied = admin_required()
    if denied:
        return denied
    db = connection()
    if db is None:
        abort(503, "قاعدة البيانات غير مربوطة.")
    if request.method == "POST":
        try:
            product_id = int(request.form.get("product_id", "0"))
        except ValueError:
            abort(400)
        upload = request.files.get("image")
        raw = upload.read(5 * 1024 * 1024 + 1) if upload else b""
        signatures = [(b"\x89PNG\r\n\x1a\n", "image/png"), (b"\xff\xd8\xff", "image/jpeg"), (b"RIFF", "image/webp"), (b"GIF87a", "image/gif"), (b"GIF89a", "image/gif")]
        mime = next((kind for magic, kind in signatures if raw.startswith(magic)), None)
        if not raw or len(raw) > 5 * 1024 * 1024 or not mime or (mime == "image/webp" and raw[8:12] != b"WEBP"):
            flash("اختار صورة PNG أو JPG أو WEBP أو GIF، وحجمها أقل من 5 ميغابايت.")
        else:
            with db:
                with db.cursor() as cur:
                    cur.execute("UPDATE product SET image_data=%s,image_mime_type=%s WHERE id=%s", (raw, mime, product_id))
                    if cur.rowcount:
                        flash("انحفظت الصورة بقاعدة البيانات.")
                    else:
                        flash("ما لكيت هذا المنتج.")
        return redirect(url_for("admin_products"))
    with db:
        with db.cursor() as cur:
            cur.execute("SELECT id,name,image_data IS NOT NULL AS has_image FROM product WHERE is_visible=true ORDER BY name")
            products = cur.fetchall()
    return render_template("admin_products.html", title="إدارة صور المنتجات", products=products)


def cart_lines():
    lines=[]
    for pid, qty in list(session.get("store-cart", {}).items()):
        p=product(int(pid), True)
        if p: lines.append({"product":p,"quantity":qty,"total":p["price"]*qty})
    return lines


@app.context_processor
def common():
    return {"db_configured": bool(os.environ.get("ConnectionStrings__Neon") or os.environ.get("DATABASE_URL"))}


@app.get("/")
def index(): return render_template("index.html", title="مشتل العائلة")


@app.get("/Home/Catalog")
def catalog_page():
    scope="natural" if request.args.get("scope")=="natural" else "plants"
    kind=request.args.get("type"); q=request.args.get("q", "").strip()
    return render_template("catalog.html", title="المنتجات الطبيعية" if scope=="natural" else "الزرع", scope=scope, kind=kind, query=q, products=catalog(scope,kind,q))


@app.get("/Home/Product/<int:id>")
@app.get("/Home/Product")
def product_page(id=None): return render_template("product.html", title="تفاصيل المنتج", item=product(id) if id else None)


@app.get("/Home/Cart")
def cart_page():
    lines=cart_lines(); return render_template("cart.html", title="السلة", lines=lines, total=sum((x["total"] for x in lines),Decimal(0)), errors=[])


def read_cart(): return session.setdefault("store-cart", {})


@app.post("/Home/AddToCart")
def add_to_cart():
    pid=int(request.form.get("productId",0)); qty=int(request.form.get("quantity",1))
    if qty < 1 or qty > 20: flash("اختار كمية بين 1 و20."); return redirect(url_for("product_page",id=pid))
    p=product(pid)
    if not p or not p["is_available"]: flash("هذا المنتج غير متوفر حالياً."); return redirect(url_for("catalog_page"))
    c=read_cart(); c[str(pid)]=min(20,int(c.get(str(pid),0))+qty); session.modified=True
    return redirect(url_for("cart_page"))


@app.post("/Home/UpdateCart")
def update_cart():
    c=read_cart(); pid=str(request.form.get("productId")); qty=int(request.form.get("quantity",0))
    if qty<=0: c.pop(pid,None)
    elif qty<=20 and pid in c: c[pid]=qty
    session.modified=True; return redirect(url_for("cart_page"))


@app.post("/Home/RemoveFromCart")
def remove_cart(): read_cart().pop(str(request.form.get("productId")),None); session.modified=True; return redirect(url_for("cart_page"))


@app.post("/Home/SubmitOrder")
def submit_order():
    name=request.form.get("CustomerName","").strip(); phone=request.form.get("CustomerPhone","").strip(); errors=[]
    if not name: errors.append("اكتب الاسم")
    if len(name)>160: errors.append("الاسم طويل جداً")
    if not re.fullmatch(r"\+?[0-9\s()\-]{7,24}",phone): errors.append("اكتب رقم هاتف صحيح")
    lines=cart_lines(); total=sum((x["total"] for x in lines),Decimal(0))
    if errors: return render_template("cart.html",title="السلة",lines=lines,total=total,errors=errors,name=name,phone=phone)
    db=connection()
    if db is None: errors=["قاعدة البيانات غير مربوطة حالياً؛ لم يتم إرسال الطلب."]; return render_template("cart.html",title="السلة",lines=lines,total=total,errors=errors,name=name,phone=phone)
    c=read_cart()
    if not lines or len(lines)!=len(c): errors=["السلة فارغة أو تغيّر توفر أحد المنتجات؛ راجع السلة قبل الإرسال."]; return render_template("cart.html",title="السلة",lines=lines,total=total,errors=errors,name=name,phone=phone)
    with db:
        with db.cursor() as cur:
            cur.execute("INSERT INTO buy_request(customer_name,customer_phone,status,total,created_at) VALUES(%s,%s,'pending',%s,now()) RETURNING id",(name,phone,total)); order_id=cur.fetchone()["id"]
            for line in lines:
                p=line["product"]; cur.execute("INSERT INTO buy_request_item(buy_request_id,product_id,product_name,quantity,unit_price,line_total) VALUES(%s,%s,%s,%s,%s,%s)",(order_id,p["id"],p["name"],line["quantity"],p["price"],line["total"]))
    digits="".join(filter(str.isdigit,os.environ.get("WhatsApp__BusinessPhone","")))
    msg=f"طلب شراء رقم {order_id}\nالاسم: {name}\nالهاتف: {phone}\n"+"\n".join(f"{x['product']['name']} × {x['quantity']} = {x['total']:,.0f} د.ع" for x in lines)+f"\nالمجموع: {total:,.0f} د.ع"
    session.pop("store-cart",None); session["saved_order"]={"id":order_id,"wa":f"https://wa.me/{digits}?text={quote(msg)}" if 8<=len(digits)<=15 else None}
    return redirect(url_for("order_submitted",id=order_id))


@app.get("/Home/OrderSubmitted/<int:id>")
def order_submitted(id):
    saved=session.pop("saved_order",None)
    if not saved or saved["id"]!=id: return redirect(url_for("cart_page"))
    return render_template("submitted.html",title="تم حفظ الطلب",order_id=id,wa=saved["wa"])


@app.get("/Home/Privacy")
def privacy(): return render_template("privacy.html",title="Privacy Policy")


if __name__ == "__main__": app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)))
