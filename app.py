from datetime import date, datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func
import os

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "pharmatrace-demo-change-me")
os.makedirs(app.instance_path, exist_ok=True)
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "sqlite:///" + os.path.join(app.instance_path, "pharmatrace.db")
).replace("postgres://", "postgresql://")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

class Medicine(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(30), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(80), default="Obat")
    unit = db.Column(db.String(30), default="unit")
    min_stock = db.Column(db.Integer, default=10)
    price = db.Column(db.Float, default=0)
    batches = db.relationship("Batch", backref="medicine", cascade="all, delete-orphan")

class Batch(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    medicine_id = db.Column(db.Integer, db.ForeignKey("medicine.id"), nullable=False)
    batch_code = db.Column(db.String(50), nullable=False)
    expiry_date = db.Column(db.Date, nullable=False)
    quantity = db.Column(db.Integer, default=0)
    received_date = db.Column(db.Date, default=date.today)

class StockTransaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    medicine_id = db.Column(db.Integer, db.ForeignKey("medicine.id"), nullable=False)
    batch_id = db.Column(db.Integer, db.ForeignKey("batch.id"))
    kind = db.Column(db.String(30), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    note = db.Column(db.String(255), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    medicine = db.relationship("Medicine")
    batch = db.relationship("Batch")

class WasteRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    medicine_id = db.Column(db.Integer, db.ForeignKey("medicine.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(100), default="Expired")
    value = db.Column(db.Float, default=0)
    recorded_at = db.Column(db.Date, default=date.today)
    medicine = db.relationship("Medicine")

class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(100), nullable=False)
    detail = db.Column(db.String(255), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

def log(action, detail=""):
    db.session.add(AuditLog(action=action, detail=detail))

def seed():
    if Medicine.query.first():
        return
    samples = [
        ("MED001","Paracetamol 500 mg","Analgesik", "tablet", 100, 500),
        ("MED002","Amoxicillin 500 mg","Antibiotik","kapsul",80,1200),
        ("MED003","Cefotaxime Inj 1 g","Antibiotik","vial",40,18000),
        ("MED004","Omeprazole 20 mg","Saluran Cerna","kapsul",60,900),
        ("MED005","Metformin 500 mg","Antidiabetes","tablet",100,700),
        ("MED006","Amlodipine 5 mg","Kardiovaskular","tablet",80,800),
        ("MED007","NaCl 0.9% 500 mL","Cairan Infus","botol",30,8500),
        ("MED008","Cetirizine 10 mg","Antihistamin","tablet",50,600),
        ("MED009","Vitamin C 500 mg","Vitamin","tablet",50,500),
        ("MED010","Ondansetron Inj 4 mg","Antiemetik","ampul",30,7500),
        ("MED011","Dexamethasone 0.5 mg","Kortikosteroid","tablet",40,400),
        ("MED012","Azithromycin 500 mg","Antibiotik","tablet",30,4500),
    ]
    meds=[]
    for row in samples:
        m=Medicine(code=row[0],name=row[1],category=row[2],unit=row[3],min_stock=row[4],price=row[5])
        db.session.add(m); meds.append(m)
    db.session.flush()
    today=date.today()
    for i,m in enumerate(meds):
        for j in range(2):
            exp=today+timedelta(days=[35,90,160,240,320,55,130,210,280,18,75,190][i] + j*110)
            qty=[260,180,95,210,330,150,75,120,140,60,90,100][i]//(j+1)
            b=Batch(medicine_id=m.id,batch_code=f"BT-{i+1:02d}-{j+1:02d}",expiry_date=exp,quantity=qty)
            db.session.add(b)
            db.session.flush()
            db.session.add(StockTransaction(medicine_id=m.id,batch_id=b.id,kind="Penerimaan",quantity=qty,note="Stok awal simulasi"))
    waste_samples=[(3,18,"Expired"),(2,24,"Damaged"),(7,35,"Expired"),(1,20,"Expired"),(10,12,"Damaged"),(5,28,"Expired"),(8,50,"Expired")]
    for mid,q,reason in waste_samples:
        m=Medicine.query.get(mid)
        db.session.add(WasteRecord(medicine_id=mid,quantity=q,reason=reason,value=q*m.price,recorded_at=today-timedelta(days=(mid*11)%150)))
    log("Inisialisasi data demo","Dataset simulasi 12 obat dan batch")
    db.session.commit()

def stock_for(m):
    return sum(b.quantity for b in m.batches)

def risk_for(batch):
    days=(batch.expiry_date-date.today()).days
    if days < 0: return "Expired"
    if days <= 60: return "High Risk"
    if days <= 120: return "Medium Risk"
    return "Low Risk"

@app.context_processor
def inject_globals():
    return {"today": date.today(), "stock_for": stock_for, "risk_for": risk_for}

@app.route("/")
def dashboard():
    meds=Medicine.query.order_by(Medicine.name).all()
    batches=Batch.query.all()
    actual_units=db.session.query(func.coalesce(func.sum(WasteRecord.quantity),0)).scalar()
    actual_value=db.session.query(func.coalesce(func.sum(WasteRecord.value),0)).scalar()
    total_stock=sum(b.quantity for b in batches)
    expiry_items=sum(1 for b in batches if risk_for(b) in ("High Risk","Medium Risk"))
    high_items=sum(1 for b in batches if risk_for(b)=="High Risk")
    potential_units=sum(b.quantity for b in batches if risk_for(b) in ("High Risk","Medium Risk"))
    potential_value=sum(b.quantity*b.medicine.price for b in batches if risk_for(b) in ("High Risk","Medium Risk"))
    chart_months=[]
    chart_values=[]
    chart_units=[]
    for offset in range(5,-1,-1):
        month=(date.today().replace(day=1)-timedelta(days=offset*30))
        label=month.strftime("%b %Y")
        rows=WasteRecord.query.filter(func.strftime("%m", WasteRecord.recorded_at)==month.strftime("%m"),
                                      func.strftime("%Y", WasteRecord.recorded_at)==month.strftime("%Y")).all()
        chart_months.append(label); chart_values.append(round(sum(x.value for x in rows)))
        chart_units.append(sum(x.quantity for x in rows))
    category={}
    for w in WasteRecord.query.all():
        category[w.reason]=category.get(w.reason,0)+w.quantity
    risk_counts={"Low Risk":0,"Medium Risk":0,"High Risk":0,"Expired":0}
    for b in batches: risk_counts[risk_for(b)]+=1
    tw={}
    for w in WasteRecord.query.all(): tw[w.medicine.name]=tw.get(w.medicine.name,0)+w.quantity
    top=sorted(tw.items(),key=lambda x:x[1],reverse=True)[:10]
    return render_template("dashboard.html",meds=meds,actual_units=actual_units,actual_value=actual_value,
        total_stock=total_stock,expiry_items=expiry_items,high_items=high_items,potential_units=potential_units,
        potential_value=potential_value,chart_months=chart_months,chart_values=chart_values,chart_units=chart_units,
        category=category,risk_counts=risk_counts,estimated=actual_value+potential_value,
        top_labels=[t[0] for t in top],top_values=[t[1] for t in top],
        util_labels=[m.name for m in meds],util_stock=[stock_for(m) for m in meds],util_min=[m.min_stock for m in meds])

@app.route("/waste-identification")
def waste_identification():
    q=request.args.get("q","")
    meds=Medicine.query.filter(Medicine.name.ilike(f"%{q}%")).all() if q else Medicine.query.all()
    rows=[]
    for m in meds:
        total=stock_for(m)
        near=sum(b.quantity for b in m.batches if risk_for(b) in ("High Risk","Medium Risk","Expired"))
        rows.append({"medicine":m,"stock":total,"risk_stock":near,"status":"High Risk" if near>total*.5 else ("Monitor" if near else "Normal")})
    s=request.args.get("s","")
    counts={k:sum(1 for r in rows if r["status"]==k) for k in ("High Risk","Monitor","Normal")}
    total=len(rows)
    if s: rows=[r for r in rows if r["status"]==s]
    return render_template("waste.html",rows=rows,q=q,s=s,counts=counts,total=total)

@app.route("/expiry-risk")
def expiry_risk():
    batches=Batch.query.join(Medicine).order_by(Batch.expiry_date).all()
    rc={"Low Risk":0,"Medium Risk":0,"High Risk":0,"Expired":0}; pot_units=0; pot_val=0
    for b in batches:
        r=risk_for(b); rc[r]+=1
        if r in ("High Risk","Medium Risk"): pot_units+=b.quantity; pot_val+=b.quantity*b.medicine.price
    return render_template("expiry.html",batches=batches,rc=rc,pot_units=pot_units,pot_val=pot_val)

@app.route("/data-management")
def data_management():
    tab=request.args.get("tab","medicines")
    return render_template("data.html",tab=tab,medicines=Medicine.query.order_by(Medicine.name).all(),
        batches=Batch.query.join(Medicine).order_by(Batch.expiry_date).all(),
        transactions=StockTransaction.query.order_by(StockTransaction.created_at.desc()).limit(100).all(),
        wastes=WasteRecord.query.order_by(WasteRecord.recorded_at.desc()).all())

@app.route("/medicine/<int:mid>")
def medicine_detail(mid):
    m=Medicine.query.get_or_404(mid)
    batches=sorted(m.batches,key=lambda b:b.expiry_date)
    txs=StockTransaction.query.filter_by(medicine_id=mid).order_by(StockTransaction.created_at.desc()).limit(30).all()
    wastes=WasteRecord.query.filter_by(medicine_id=mid).order_by(WasteRecord.recorded_at.desc()).all()
    logs=AuditLog.query.filter(AuditLog.detail.like(f"%{m.name}%")).order_by(AuditLog.created_at.desc()).limit(20).all()
    stock=stock_for(m)
    status="Overstocked" if stock>m.min_stock*3 else ("Low Stock" if stock<m.min_stock else "Normal")
    return render_template("detail.html",m=m,batches=batches,txs=txs,wastes=wastes,logs=logs,stock=stock,status=status)

@app.route("/medicine/save",methods=["POST"])
def save_medicine():
    mid=request.form.get("id")
    m=Medicine.query.get(int(mid)) if mid else None
    if not m:
        m=Medicine(code=request.form["code"])
        db.session.add(m)
    m.name=request.form["name"]; m.category=request.form.get("category","Obat")
    m.unit=request.form.get("unit","unit"); m.min_stock=int(request.form.get("min_stock",0))
    m.price=float(request.form.get("price",0))
    log("Simpan master obat",m.name); db.session.commit()
    flash("Data obat berhasil disimpan.","success")
    return redirect(url_for("data_management",tab="medicines"))

@app.route("/medicine/delete/<int:mid>",methods=["POST"])
def delete_medicine(mid):
    m=Medicine.query.get_or_404(mid)
    name=m.name
    db.session.delete(m); log("Hapus master obat",name); db.session.commit()
    flash("Data obat dihapus.","success")
    return redirect(url_for("data_management",tab="medicines"))

@app.route("/batch/save",methods=["POST"])
def save_batch():
    b=Batch(medicine_id=int(request.form["medicine_id"]),batch_code=request.form["batch_code"],
        expiry_date=datetime.strptime(request.form["expiry_date"],"%Y-%m-%d").date(),
        quantity=int(request.form["quantity"]))
    db.session.add(b); db.session.flush()
    db.session.add(StockTransaction(medicine_id=b.medicine_id,batch_id=b.id,kind="Penerimaan",quantity=b.quantity,note="Batch baru"))
    log("Tambah batch",b.batch_code); db.session.commit()
    flash("Batch berhasil ditambahkan.","success")
    return redirect(url_for("data_management",tab="batches"))

@app.route("/waste/save",methods=["POST"])
def save_waste():
    m=Medicine.query.get_or_404(int(request.form["medicine_id"]))
    qty=int(request.form["quantity"])
    db.session.add(WasteRecord(medicine_id=m.id,quantity=qty,reason=request.form["reason"],value=qty*m.price))
    log("Catat actual waste",f"{m.name}: {qty} {m.unit}")
    db.session.commit()
    flash("Catatan waste berhasil disimpan.","success")
    return redirect(url_for("data_management",tab="waste"))

@app.route("/dispense",methods=["GET","POST"])
def dispense():
    if request.method=="POST":
        mid=int(request.form["medicine_id"]); qty=int(request.form["quantity"])
        remaining=qty
        batches=Batch.query.filter_by(medicine_id=mid).filter(Batch.quantity>0).order_by(Batch.expiry_date).all()
        for b in batches:
            take=min(remaining,b.quantity)
            if take:
                b.quantity-=take
                db.session.add(StockTransaction(medicine_id=mid,batch_id=b.id,kind="Dispense FEFO",quantity=-take,note="Pengeluaran FEFO"))
                remaining-=take
            if remaining==0: break
        if remaining:
            db.session.rollback(); flash("Stok tidak mencukupi untuk jumlah tersebut.","error")
        else:
            m=Medicine.query.get(mid); log("Dispense FEFO",f"{m.name}: {qty} unit")
            db.session.commit(); flash("Dispense berhasil menggunakan urutan FEFO.","success")
        return redirect(url_for("dispense"))
    return render_template("dispense.html",medicines=Medicine.query.all(),batches=Batch.query.join(Medicine).filter(Batch.quantity>0).order_by(Batch.expiry_date).all())

@app.route("/restock",methods=["GET","POST"])
def restock():
    if request.method=="POST":
        mid=int(request.form["medicine_id"]); qty=int(request.form["quantity"])
        m=Medicine.query.get_or_404(mid)
        batch=Batch(medicine_id=mid,batch_code=request.form["batch_code"],
            expiry_date=datetime.strptime(request.form["expiry_date"],"%Y-%m-%d").date(),quantity=qty)
        db.session.add(batch); db.session.flush()
        db.session.add(StockTransaction(medicine_id=mid,batch_id=batch.id,kind="Restock PBF",quantity=qty,note="Penerimaan dari PBF"))
        log("Restock PBF",f"{m.name}: {qty} unit"); db.session.commit()
        flash("Restock berhasil dicatat.","success"); return redirect(url_for("restock"))
    return render_template("restock.html",medicines=Medicine.query.all())

@app.route("/reports")
def reports():
    wastes=WasteRecord.query.order_by(WasteRecord.recorded_at.desc()).all()
    meds=Medicine.query.all()
    ranking=sorted([{"medicine":m,"stock":stock_for(m),"risk":sum(b.quantity for b in m.batches if risk_for(b) in ("High Risk","Medium Risk"))} for m in meds],key=lambda x:x["risk"],reverse=True)
    usage={}
    for t in StockTransaction.query.filter_by(kind="Dispense FEFO").all(): usage[t.medicine_id]=usage.get(t.medicine_id,0)-t.quantity
    lowest=sorted([{"medicine":m,"used":usage.get(m.id,0)} for m in meds],key=lambda x:x["used"])[:5]
    actual=sum(w.value for w in wastes)
    potential=sum(b.quantity*b.medicine.price for b in Batch.query.all() if risk_for(b) in ("High Risk","Medium Risk"))
    return render_template("reports.html",wastes=wastes,ranking=ranking,lowest=lowest,actual=actual,potential=potential)

@app.route("/audit")
def audit():
    logs=AuditLog.query.order_by(AuditLog.created_at.desc()).limit(200).all()
    return render_template("audit.html",logs=logs)

@app.route("/groups")
def groups():
    groups=db.session.query(Medicine.category,func.count(Medicine.id)).group_by(Medicine.category).all()
    return render_template("groups.html",groups=groups)

@app.route("/api/summary")
def api_summary():
    return jsonify({"medicines":Medicine.query.count(),"stock":sum(stock_for(m) for m in Medicine.query.all()),
                    "batches":Batch.query.count(),"waste_records":WasteRecord.query.count()})

with app.app_context():
    db.create_all()
    seed()

if __name__=="__main__":
    app.run(debug=True)
