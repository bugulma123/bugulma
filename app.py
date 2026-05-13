from flask import Flask, render_template, request, jsonify, Response
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import csv
import io

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///equipment.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

class Equipment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    inventory_number = db.Column(db.String(50), unique=True, nullable=False)  # инвентарный номер
    name = db.Column(db.String(200), nullable=False)  # наименование
    classroom = db.Column(db.String(100), nullable=True)  # кабинет/класс
    quantity = db.Column(db.Integer, nullable=False, default=1)
    status = db.Column(db.String(50), nullable=False, default='исправно')
    notes = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

ALLOWED_STATUSES = ['исправно', 'требует ремонта', 'неисправно', 'в ремонте']


def validate_inventory_number(v: str) -> bool:
    v = (v or '').strip()
    return len(v) > 0 and len(v) <= 50


def validate_name(v: str) -> bool:
    v = (v or '').strip()
    return len(v) > 0 and len(v) <= 200


def validate_quantity(q_str: str) -> bool:
    try:
        q = int(q_str)
        return 1 <= q <= 10000
    except Exception:
        return False


def validate_status(s: str) -> bool:
    s = (s or '').strip().lower()
    return s in ALLOWED_STATUSES


def normalize_status(s: str) -> str:
    return (s or '').strip().lower()


@app.route('/', methods=['GET'])
def index():
    return render_template('form.html')

@app.route('/submit', methods=['POST'])
def submit():
    data = request.form

    inventory_number = data.get('inventory_number', '').strip()
    name = data.get('name', '').strip()
    classroom = data.get('classroom', '').strip()
    quantity_str = data.get('quantity', '').strip()
    status = (data.get('status', '') or '').strip().lower()
    notes = data.get('notes', '').strip()

    errors = []

    if not validate_inventory_number(inventory_number):
        errors.append('Инвентарный номер обязателен и не должен быть слишком длинным (до 50 символов).')
    if not validate_name(name):
        errors.append('Наименование обязателно (до 200 символов).')
    if classroom and len(classroom) > 100:
        errors.append('Кабинет должен быть до 100 символов.')
    if not validate_quantity(quantity_str):
        errors.append('Количество должно быть целым числом от 1 до 10000.')
    if status and status not in ALLOWED_STATUSES:
        errors.append('Состояние выбрано неверно.')
    if not status:
        errors.append('Состояние обязательно.')

    if errors:
        return jsonify({'success': False, 'errors': errors})

    try:
        eq = Equipment(
            inventory_number=inventory_number,
            name=name,
            classroom=classroom or None,
            quantity=int(quantity_str),
            status=normalize_status(status),
            notes=notes or None
        )
        db.session.add(eq)
        db.session.commit()
    except Exception:
        return jsonify({'success': False, 'errors': ['Ошибка базы данных (возможен дубль инвентарного номера).']})

    return jsonify({
        'success': True,
        'message': f'Запись добавлена: {inventory_number}.'
    })


@app.route('/inventory', methods=['GET'])
def inventory_page():
    return render_template('users_list.html')


# Backward compatible route for existing link in UI template
@app.route('/users-list', methods=['GET'])
def users_list():
    return render_template('users_list.html')



@app.route('/equipment', methods=['GET'])
def get_equipment():
    items = Equipment.query.order_by(Equipment.created_at.desc()).limit(500).all()
    items_json = [
        {
            'id': x.id,
            'inventory_number': x.inventory_number,
            'name': x.name,
            'classroom': x.classroom or '',
            'quantity': x.quantity,
            'status': x.status,
            'notes': x.notes or '',
            'created_at': x.created_at.strftime('%Y-%m-%d %H:%M')
        }
        for x in items
    ]
    return jsonify({'items': items_json})


@app.route('/report', methods=['GET'])
def report():
    all_items = Equipment.query.all()
    by_status = {s: 0 for s in ALLOWED_STATUSES}
    total_qty = 0
    total_records = len(all_items)

    for x in all_items:
        by_status[x.status] = by_status.get(x.status, 0) + int(x.quantity)
        total_qty += int(x.quantity)

    return jsonify({
        'total_records': total_records,
        'total_quantity': total_qty,
        'by_status': by_status
    })


@app.route('/export/csv', methods=['GET'])
def export_csv():
    items = Equipment.query.order_by(Equipment.created_at.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Инвентарный номер', 'Наименование', 'Кабинет', 'Количество', 'Состояние', 'Примечание'])

    for x in items:
        writer.writerow([
            x.inventory_number,
            x.name,
            x.classroom or '',
            x.quantity,
            x.status,
            x.notes or ''
        ])

    csv_data = output.getvalue()
    output.close()

    return Response(
        csv_data,
        mimetype='text/csv; charset=utf-8',
        headers={'Content-Disposition': 'attachment; filename=equipment_report.csv'}
    )


with app.app_context():
    db.create_all()

# Fix: remove legacy /users route references (if any) by ensuring only current routes are used.

if __name__ == '__main__':
    app.run(debug=True, port=5000)

