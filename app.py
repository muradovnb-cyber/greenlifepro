from flask import Flask, jsonify, request, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from flask_cors import CORS
from datetime import datetime, timedelta
import os, hashlib, json

app = Flask(__name__, static_folder='static', template_folder='templates')
app.config['SECRET_KEY'] = 'floracare-pro-secret-2025'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///floracare.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JWT_SECRET_KEY'] = 'floracare-jwt-secret'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(days=7)

db = SQLAlchemy(app)
jwt = JWTManager(app)
CORS(app)

# ─── Models ───────────────────────────────────────────────────────────────────

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    password_hash = db.Column(db.String(256))
    role = db.Column(db.String(20), nullable=False)  # client, employee, agent, manager
    avatar = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)

    def set_password(self, pw):
        self.password_hash = hashlib.sha256(pw.encode()).hexdigest()

    def check_password(self, pw):
        return self.password_hash == hashlib.sha256(pw.encode()).hexdigest()

    def to_dict(self):
        return {'id': self.id, 'name': self.name, 'email': self.email,
                'phone': self.phone, 'role': self.role, 'avatar': self.avatar}


class Subscription(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    plan = db.Column(db.String(20), nullable=False)  # light, standard, max
    status = db.Column(db.String(20), default='active')  # active, paused, cancelled
    start_date = db.Column(db.DateTime, default=datetime.utcnow)
    end_date = db.Column(db.DateTime)
    price = db.Column(db.Integer)
    visits_per_month = db.Column(db.Integer)
    address = db.Column(db.String(300))
    notes = db.Column(db.Text)
    agent_id = db.Column(db.Integer, db.ForeignKey('user.id'))

    client = db.relationship('User', foreign_keys=[client_id], backref='subscriptions')
    agent = db.relationship('User', foreign_keys=[agent_id])

    def to_dict(self):
        return {
            'id': self.id, 'client_id': self.client_id, 'plan': self.plan,
            'status': self.status, 'price': self.price,
            'visits_per_month': self.visits_per_month, 'address': self.address,
            'start_date': self.start_date.isoformat() if self.start_date else None,
            'client_name': self.client.name if self.client else None
        }


class Plant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(100))
    species = db.Column(db.String(100))
    location = db.Column(db.String(100))
    health_status = db.Column(db.String(20), default='good')  # good, needs_attention, critical
    last_watered = db.Column(db.DateTime)
    last_fertilized = db.Column(db.DateTime)
    notes = db.Column(db.Text)
    photo = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    client = db.relationship('User', backref='plants')

    def to_dict(self):
        return {
            'id': self.id, 'name': self.name, 'species': self.species,
            'location': self.location, 'health_status': self.health_status,
            'last_watered': self.last_watered.isoformat() if self.last_watered else None,
            'last_fertilized': self.last_fertilized.isoformat() if self.last_fertilized else None,
            'notes': self.notes, 'photo': self.photo
        }


class Visit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    employee_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    scheduled_date = db.Column(db.DateTime, nullable=False)
    completed_date = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='scheduled')  # scheduled, completed, cancelled
    work_done = db.Column(db.Text)
    recommendations = db.Column(db.Text)
    photos = db.Column(db.Text)  # JSON array of photo URLs
    rating = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    client = db.relationship('User', foreign_keys=[client_id], backref='client_visits')
    employee = db.relationship('User', foreign_keys=[employee_id], backref='employee_visits')

    def to_dict(self):
        return {
            'id': self.id, 'client_id': self.client_id,
            'employee_id': self.employee_id,
            'scheduled_date': self.scheduled_date.isoformat(),
            'completed_date': self.completed_date.isoformat() if self.completed_date else None,
            'status': self.status, 'work_done': self.work_done,
            'recommendations': self.recommendations,
            'photos': json.loads(self.photos) if self.photos else [],
            'rating': self.rating,
            'client_name': self.client.name if self.client else None,
            'employee_name': self.employee.name if self.employee else None
        }


class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    from_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    to_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    sender = db.relationship('User', foreign_keys=[from_id])
    receiver = db.relationship('User', foreign_keys=[to_id])

    def to_dict(self):
        return {
            'id': self.id, 'from_id': self.from_id, 'to_id': self.to_id,
            'content': self.content, 'is_read': self.is_read,
            'created_at': self.created_at.isoformat(),
            'sender_name': self.sender.name if self.sender else None
        }


class Lead(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    agent_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    status = db.Column(db.String(30), default='new')  # new, contacted, interested, converted, lost
    source = db.Column(db.String(50))
    notes = db.Column(db.Text)
    interested_plan = db.Column(db.String(20))
    converted_client_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    agent = db.relationship('User', foreign_keys=[agent_id])

    def to_dict(self):
        return {
            'id': self.id, 'name': self.name, 'phone': self.phone,
            'email': self.email, 'status': self.status, 'source': self.source,
            'notes': self.notes, 'interested_plan': self.interested_plan,
            'created_at': self.created_at.isoformat(),
            'agent_name': self.agent.name if self.agent else None
        }


class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    subscription_id = db.Column(db.Integer, db.ForeignKey('subscription.id'))
    amount = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), default='paid')  # paid, pending, failed
    method = db.Column(db.String(30))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    client = db.relationship('User', backref='payments')

    def to_dict(self):
        return {
            'id': self.id, 'client_id': self.client_id, 'amount': self.amount,
            'status': self.status, 'method': self.method,
            'created_at': self.created_at.isoformat(),
            'client_name': self.client.name if self.client else None
        }


# ─── Routes ───────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return send_from_directory('templates', 'index.html')


@app.route('/app')
def spa():
    return send_from_directory('templates', 'app.html')


# Auth
@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.json
    user = User.query.filter_by(email=data.get('email')).first()
    if user and user.check_password(data.get('password', '')):
        token = create_access_token(identity=str(user.id))
        return jsonify({'token': token, 'user': user.to_dict()})
    return jsonify({'error': 'Неверный email или пароль'}), 401


@app.route('/api/auth/me', methods=['GET'])
@jwt_required()
def me():
    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    return jsonify(user.to_dict())


@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.json
    if User.query.filter_by(email=data['email']).first():
        return jsonify({'error': 'Email уже зарегистрирован'}), 400
    user = User(name=data['name'], email=data['email'],
                phone=data.get('phone'), role='client')
    user.set_password(data['password'])
    db.session.add(user)
    db.session.commit()
    token = create_access_token(identity=str(user.id))
    return jsonify({'token': token, 'user': user.to_dict()}), 201


# Client endpoints
@app.route('/api/client/dashboard', methods=['GET'])
@jwt_required()
def client_dashboard():
    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    plants = Plant.query.filter_by(client_id=uid).all()
    upcoming = Visit.query.filter_by(client_id=uid, status='scheduled')\
        .order_by(Visit.scheduled_date).limit(3).all()
    recent_visits = Visit.query.filter_by(client_id=uid, status='completed')\
        .order_by(Visit.completed_date.desc()).limit(5).all()
    sub = Subscription.query.filter_by(client_id=uid, status='active').first()
    unread = Message.query.filter_by(to_id=uid, is_read=False).count()
    return jsonify({
        'plants': [p.to_dict() for p in plants],
        'upcoming_visits': [v.to_dict() for v in upcoming],
        'recent_visits': [v.to_dict() for v in recent_visits],
        'subscription': sub.to_dict() if sub else None,
        'unread_messages': unread
    })


@app.route('/api/client/plants', methods=['GET', 'POST'])
@jwt_required()
def client_plants():
    uid = int(get_jwt_identity())
    if request.method == 'GET':
        plants = Plant.query.filter_by(client_id=uid).all()
        return jsonify([p.to_dict() for p in plants])
    data = request.json
    plant = Plant(client_id=uid, name=data['name'], species=data.get('species'),
                  location=data.get('location'), notes=data.get('notes'))
    db.session.add(plant)
    db.session.commit()
    return jsonify(plant.to_dict()), 201


@app.route('/api/client/visits', methods=['GET'])
@jwt_required()
def client_visits():
    uid = int(get_jwt_identity())
    visits = Visit.query.filter_by(client_id=uid)\
        .order_by(Visit.scheduled_date.desc()).all()
    return jsonify([v.to_dict() for v in visits])


@app.route('/api/client/messages', methods=['GET', 'POST'])
@jwt_required()
def client_messages():
    uid = int(get_jwt_identity())
    if request.method == 'GET':
        msgs = Message.query.filter(
            (Message.from_id == uid) | (Message.to_id == uid)
        ).order_by(Message.created_at).all()
        Message.query.filter_by(to_id=uid, is_read=False).update({'is_read': True})
        db.session.commit()
        return jsonify([m.to_dict() for m in msgs])
    data = request.json
    msg = Message(from_id=uid, to_id=data['to_id'], content=data['content'])
    db.session.add(msg)
    db.session.commit()
    return jsonify(msg.to_dict()), 201


@app.route('/api/client/new-subscription', methods=['POST'])
@jwt_required()
def client_new_subscription():
    uid = int(get_jwt_identity())
    data = request.json
    plans = {'light': 720000, 'standard': 990000, 'max': 1490000}
    visits = {'light': 1, 'standard': 2, 'max': 4}
    plan = data.get('plan', 'standard')
    # Cancel any existing
    Subscription.query.filter_by(client_id=uid, status='active').update({'status': 'cancelled'})
    sub = Subscription(
        client_id=uid, plan=plan, status='active',
        price=plans.get(plan, 990000),
        visits_per_month=visits.get(plan, 2),
        address=data.get('address', '')
    )
    db.session.add(sub)
    db.session.commit()
    return jsonify(sub.to_dict()), 201


@app.route('/api/client/subscription', methods=['GET', 'PUT'])
@jwt_required()
def client_subscription():
    uid = int(get_jwt_identity())
    sub = Subscription.query.filter_by(client_id=uid, status='active').first()
    if request.method == 'GET':
        return jsonify(sub.to_dict() if sub else None)
    if sub:
        data = request.json
        if 'status' in data:
            sub.status = data['status']
        db.session.commit()
    return jsonify(sub.to_dict() if sub else None)


# Employee endpoints
@app.route('/api/employee/schedule', methods=['GET'])
@jwt_required()
def employee_schedule():
    uid = int(get_jwt_identity())
    today = datetime.utcnow().date()
    visits = Visit.query.filter_by(employee_id=uid)\
        .order_by(Visit.scheduled_date).all()
    return jsonify([v.to_dict() for v in visits])


@app.route('/api/employee/visits/<int:visit_id>/complete', methods=['PUT'])
@jwt_required()
def complete_visit(visit_id):
    visit = Visit.query.get_or_404(visit_id)
    data = request.json
    visit.status = 'completed'
    visit.completed_date = datetime.utcnow()
    visit.work_done = data.get('work_done')
    visit.recommendations = data.get('recommendations')
    visit.photos = json.dumps(data.get('photos', []))
    db.session.commit()
    return jsonify(visit.to_dict())


@app.route('/api/employee/clients', methods=['GET'])
@jwt_required()
def employee_clients():
    uid = int(get_jwt_identity())
    client_ids = db.session.query(Visit.client_id)\
        .filter_by(employee_id=uid).distinct().all()
    client_ids = [c[0] for c in client_ids]
    clients = User.query.filter(User.id.in_(client_ids)).all()
    result = []
    for c in clients:
        sub = Subscription.query.filter_by(client_id=c.id, status='active').first()
        plants_count = Plant.query.filter_by(client_id=c.id).count()
        result.append({**c.to_dict(), 'subscription': sub.to_dict() if sub else None,
                       'plants_count': plants_count})
    return jsonify(result)


# Agent endpoints
@app.route('/api/agent/leads', methods=['GET', 'POST'])
@jwt_required()
def agent_leads():
    uid = int(get_jwt_identity())
    if request.method == 'GET':
        leads = Lead.query.filter_by(agent_id=uid)\
            .order_by(Lead.created_at.desc()).all()
        return jsonify([l.to_dict() for l in leads])
    data = request.json
    lead = Lead(agent_id=uid, name=data['name'], phone=data.get('phone'),
                email=data.get('email'), source=data.get('source'),
                notes=data.get('notes'), interested_plan=data.get('interested_plan'))
    db.session.add(lead)
    db.session.commit()
    return jsonify(lead.to_dict()), 201


@app.route('/api/agent/leads/<int:lead_id>', methods=['PUT'])
@jwt_required()
def update_lead(lead_id):
    lead = Lead.query.get_or_404(lead_id)
    data = request.json
    for k, v in data.items():
        if hasattr(lead, k):
            setattr(lead, k, v)
    lead.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify(lead.to_dict())


@app.route('/api/agent/stats', methods=['GET'])
@jwt_required()
def agent_stats():
    uid = int(get_jwt_identity())
    leads = Lead.query.filter_by(agent_id=uid).all()
    total = len(leads)
    converted = sum(1 for l in leads if l.status == 'converted')
    by_status = {}
    for l in leads:
        by_status[l.status] = by_status.get(l.status, 0) + 1
    return jsonify({'total': total, 'converted': converted,
                    'conversion_rate': round(converted/total*100, 1) if total else 0,
                    'by_status': by_status})


# Manager endpoints
@app.route('/api/manager/analytics', methods=['GET'])
@jwt_required()
def manager_analytics():
    total_clients = User.query.filter_by(role='client', is_active=True).count()
    total_employees = User.query.filter_by(role='employee', is_active=True).count()
    total_agents = User.query.filter_by(role='agent', is_active=True).count()
    active_subs = Subscription.query.filter_by(status='active').count()
    total_visits = Visit.query.count()
    completed_visits = Visit.query.filter_by(status='completed').count()
    total_revenue = db.session.query(db.func.sum(Payment.amount))\
        .filter_by(status='paid').scalar() or 0
    total_plants = Plant.query.count()
    total_leads = Lead.query.count()
    converted_leads = Lead.query.filter_by(status='converted').count()
    return jsonify({
        'total_clients': total_clients, 'total_employees': total_employees,
        'total_agents': total_agents, 'active_subscriptions': active_subs,
        'total_visits': total_visits, 'completed_visits': completed_visits,
        'total_revenue': total_revenue, 'total_plants': total_plants,
        'total_leads': total_leads, 'converted_leads': converted_leads
    })


@app.route('/api/manager/users', methods=['GET'])
@jwt_required()
def manager_users():
    role = request.args.get('role')
    q = User.query
    if role:
        q = q.filter_by(role=role)
    users = q.order_by(User.created_at.desc()).all()
    result = []
    for u in users:
        ud = u.to_dict()
        if u.role == 'client':
            sub = Subscription.query.filter_by(client_id=u.id, status='active').first()
            ud['subscription'] = sub.to_dict() if sub else None
            ud['plants_count'] = Plant.query.filter_by(client_id=u.id).count()
        elif u.role == 'employee':
            ud['completed_visits'] = Visit.query.filter_by(employee_id=u.id, status='completed').count()
        elif u.role == 'agent':
            ud['total_leads'] = Lead.query.filter_by(agent_id=u.id).count()
            ud['converted'] = Lead.query.filter_by(agent_id=u.id, status='converted').count()
        result.append(ud)
    return jsonify(result)


@app.route('/api/manager/users', methods=['POST'])
@jwt_required()
def create_user():
    data = request.json
    if User.query.filter_by(email=data['email']).first():
        return jsonify({'error': 'Email уже существует'}), 400
    user = User(name=data['name'], email=data['email'],
                phone=data.get('phone'), role=data['role'])
    user.set_password(data.get('password', '1234'))
    db.session.add(user)
    db.session.commit()
    if data['role'] == 'client' and data.get('plan'):
        plans = {'light': 720000, 'standard': 990000, 'max': 1490000}
        visits = {'light': 1, 'standard': 2, 'max': 4}
        sub = Subscription(client_id=user.id, plan=data['plan'],
                           price=plans.get(data['plan'], 990000),
                           visits_per_month=visits.get(data['plan'], 2),
                           address=data.get('address'))
        db.session.add(sub)
        db.session.commit()
    return jsonify(user.to_dict()), 201


@app.route('/api/manager/visits', methods=['GET', 'POST'])
@jwt_required()
def manager_visits():
    if request.method == 'GET':
        visits = Visit.query.order_by(Visit.scheduled_date.desc()).limit(50).all()
        return jsonify([v.to_dict() for v in visits])
    data = request.json
    visit = Visit(client_id=data['client_id'], employee_id=data.get('employee_id'),
                  scheduled_date=datetime.fromisoformat(data['scheduled_date']))
    db.session.add(visit)
    db.session.commit()
    return jsonify(visit.to_dict()), 201


@app.route('/api/manager/payments', methods=['GET'])
@jwt_required()
def manager_payments():
    payments = Payment.query.order_by(Payment.created_at.desc()).limit(50).all()
    return jsonify([p.to_dict() for p in payments])


# Seed data
def seed_db():
    if User.query.count() > 0:
        return
    users_data = [
        ('Алия Каримова', 'manager@flora.uz', '+998901234567', 'manager', '1234'),
        ('Сотрудник Бахром', 'employee@flora.uz', '+998901234568', 'employee', '1234'),
        ('Агент Нилуфар', 'agent@flora.uz', '+998901234569', 'agent', '1234'),
        ('Клиент Дмитрий', 'client@flora.uz', '+998901234570', 'client', '1234'),
        ('Клиент Зарина', 'zarina@flora.uz', '+998901234571', 'client', '1234'),
        ('Клиент Иван', 'ivan@flora.uz', '+998901234572', 'client', '1234'),
    ]
    users = []
    for name, email, phone, role, pw in users_data:
        u = User(name=name, email=email, phone=phone, role=role)
        u.set_password(pw)
        db.session.add(u)
        users.append(u)
    db.session.commit()

    client1 = users[3]
    client2 = users[4]
    client3 = users[5]
    employee = users[1]
    agent = users[2]

    # Subscriptions
    subs = [
        Subscription(client_id=client1.id, plan='standard', status='active',
                     price=990000, visits_per_month=2, address='Чиланзар, ул. Навои 12',
                     agent_id=agent.id),
        Subscription(client_id=client2.id, plan='max', status='active',
                     price=1490000, visits_per_month=4, address='Юнусабад, пр. Амира Темура 55'),
        Subscription(client_id=client3.id, plan='light', status='active',
                     price=720000, visits_per_month=1, address='Мирзо-Улугбек, ул. Ферганская 8'),
    ]
    for s in subs:
        db.session.add(s)
    db.session.commit()

    # Plants
    plants_data = [
        (client1.id, 'Монстера', 'Monstera deliciosa', 'Гостиная', 'good'),
        (client1.id, 'Фикус', 'Ficus lyrata', 'Кабинет', 'good'),
        (client1.id, 'Орхидея', 'Phalaenopsis', 'Спальня', 'needs_attention'),
        (client2.id, 'Пальма', 'Dypsis lutescens', 'Зал', 'good'),
        (client2.id, 'Юкка', 'Yucca elephantipes', 'Коридор', 'good'),
        (client3.id, 'Алоэ', 'Aloe vera', 'Кухня', 'good'),
    ]
    for cid, name, species, loc, health in plants_data:
        p = Plant(client_id=cid, name=name, species=species, location=loc,
                  health_status=health,
                  last_watered=datetime.utcnow() - timedelta(days=3),
                  last_fertilized=datetime.utcnow() - timedelta(days=14))
        db.session.add(p)
    db.session.commit()

    # Visits
    now = datetime.utcnow()
    visits_data = [
        (client1.id, employee.id, now + timedelta(days=2), 'scheduled', None, None),
        (client1.id, employee.id, now - timedelta(days=5), 'completed', 'Полив, удобрение, диагностика монстеры', 'Рекомендуем увеличить полив'),
        (client2.id, employee.id, now + timedelta(days=1), 'scheduled', None, None),
        (client2.id, employee.id, now - timedelta(days=7), 'completed', 'Полный уход 5 растений, пересадка пальмы', 'Всё в норме'),
        (client3.id, employee.id, now + timedelta(days=5), 'scheduled', None, None),
    ]
    for cid, eid, date, status, work, recs in visits_data:
        v = Visit(client_id=cid, employee_id=eid, scheduled_date=date, status=status,
                  work_done=work, recommendations=recs,
                  completed_date=date if status == 'completed' else None,
                  photos=json.dumps(['https://images.unsplash.com/photo-1416879595882-3373a0480b5b?w=400']) if status == 'completed' else None)
        db.session.add(v)
    db.session.commit()

    # Leads
    leads_data = [
        (agent.id, 'Марина Ефимова', '+998901112233', 'instagram', 'new', 'standard'),
        (agent.id, 'Бизнес-центр Плаза', '+998901112244', 'referral', 'interested', 'max'),
        (agent.id, 'Тимур Рашидов', '+998901112255', 'website', 'contacted', 'light'),
        (agent.id, 'Гульнара Хан', '+998901112266', 'instagram', 'converted', 'standard'),
        (agent.id, 'Ресторан Green', '+998901112277', 'cold_call', 'lost', 'max'),
    ]
    for aid, name, phone, source, status, plan in leads_data:
        l = Lead(agent_id=aid, name=name, phone=phone, source=source,
                 status=status, interested_plan=plan)
        db.session.add(l)
    db.session.commit()

    # Messages
    msgs = [
        Message(from_id=client1.id, to_id=employee.id, content='Здравствуйте! Когда планируете следующий визит?'),
        Message(from_id=employee.id, to_id=client1.id, content='Добрый день! Буду у вас через 2 дня, в 10:00. Всё в силе?'),
        Message(from_id=client1.id, to_id=employee.id, content='Отлично, жду!'),
    ]
    for m in msgs:
        db.session.add(m)

    # Payments
    for sub in subs:
        for i in range(3):
            p = Payment(client_id=sub.client_id, subscription_id=sub.id,
                        amount=sub.price, status='paid', method='card',
                        created_at=datetime.utcnow() - timedelta(days=30*i))
            db.session.add(p)
    db.session.commit()
    print("Database seeded OK!")


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_db()
    app.run(debug=True, port=5000)
