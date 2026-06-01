import os
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'clave-desarrollo-cambiar')

# Por defecto usa SQLite. Para MySQL/RDS use DATABASE_URL en .env
# Ejemplo MySQL: mysql+pymysql://usuario:password@host:3306/inventarios
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///inventarios.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


class Producto(db.Model):
    __tablename__ = 'productos'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(120), nullable=False)
    categoria = db.Column(db.String(80), nullable=False, default='General')
    descripcion = db.Column(db.Text, nullable=True)
    cantidad = db.Column(db.Integer, nullable=False, default=0)
    precio = db.Column(db.Float, nullable=False, default=0.0)
    creado_en = db.Column(db.DateTime, default=datetime.utcnow)

    movimientos = db.relationship('Movimiento', backref='producto', lazy=True, cascade='all, delete-orphan')

    @property
    def valor_total(self):
        return self.cantidad * self.precio


class Movimiento(db.Model):
    __tablename__ = 'movimientos'

    id = db.Column(db.Integer, primary_key=True)
    producto_id = db.Column(db.Integer, db.ForeignKey('productos.id'), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)  # entrada o salida
    cantidad = db.Column(db.Integer, nullable=False)
    observacion = db.Column(db.String(255), nullable=True)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)


@app.before_request
def crear_tablas():
    db.create_all()
    if Producto.query.count() == 0:
        productos_iniciales = [
            Producto(nombre='Laptop Lenovo', categoria='Computadores', descripcion='Equipo portátil para oficina', cantidad=10, precio=2500000),
            Producto(nombre='Mouse inalámbrico', categoria='Accesorios', descripcion='Mouse óptico USB', cantidad=35, precio=65000),
            Producto(nombre='Teclado mecánico', categoria='Accesorios', descripcion='Teclado retroiluminado', cantidad=18, precio=180000),
            Producto(nombre='Monitor 24 pulgadas', categoria='Pantallas', descripcion='Monitor Full HD', cantidad=12, precio=720000),
            Producto(nombre='Disco SSD 1TB', categoria='Almacenamiento', descripcion='Unidad de estado sólido', cantidad=20, precio=320000),
            Producto(nombre='Memoria RAM 16GB', categoria='Componentes', descripcion='DDR4 3200 MHz', cantidad=15, precio=210000),
            Producto(nombre='Router WiFi', categoria='Redes', descripcion='Router doble banda', cantidad=8, precio=190000),
            Producto(nombre='Impresora láser', categoria='Impresoras', descripcion='Impresora monocromática', cantidad=5, precio=680000),
            Producto(nombre='Cable HDMI', categoria='Cables', descripcion='Cable HDMI 2 metros', cantidad=50, precio=25000),
            Producto(nombre='Webcam HD', categoria='Accesorios', descripcion='Cámara para videoconferencia', cantidad=14, precio=130000),
        ]
        db.session.add_all(productos_iniciales)
        db.session.commit()


@app.route('/')
def dashboard():
    productos = Producto.query.order_by(Producto.nombre).all()
    total_productos = len(productos)
    bajo_stock = Producto.query.filter(Producto.cantidad <= 5).count()
    valor_inventario = sum(p.valor_total for p in productos)
    total_unidades = sum(p.cantidad for p in productos)
    ultimos_movimientos = Movimiento.query.order_by(Movimiento.fecha.desc()).limit(8).all()
    return render_template('dashboard.html', productos=productos, total_productos=total_productos,
                           bajo_stock=bajo_stock, valor_inventario=valor_inventario,
                           total_unidades=total_unidades, ultimos_movimientos=ultimos_movimientos)


@app.route('/productos')
def listar_productos():
    q = request.args.get('q', '').strip()
    consulta = Producto.query
    if q:
        consulta = consulta.filter(Producto.nombre.ilike(f'%{q}%') | Producto.categoria.ilike(f'%{q}%'))
    productos = consulta.order_by(Producto.nombre).all()
    return render_template('productos.html', productos=productos, q=q)


@app.route('/productos/nuevo', methods=['GET', 'POST'])
def nuevo_producto():
    if request.method == 'POST':
        producto = Producto(
            nombre=request.form['nombre'],
            categoria=request.form.get('categoria', 'General'),
            descripcion=request.form.get('descripcion', ''),
            cantidad=int(request.form.get('cantidad', 0)),
            precio=float(request.form.get('precio', 0))
        )
        db.session.add(producto)
        db.session.commit()
        flash('Producto creado correctamente.', 'success')
        return redirect(url_for('listar_productos'))
    return render_template('form_producto.html', producto=None)


@app.route('/productos/<int:id>/editar', methods=['GET', 'POST'])
def editar_producto(id):
    producto = Producto.query.get_or_404(id)
    if request.method == 'POST':
        producto.nombre = request.form['nombre']
        producto.categoria = request.form.get('categoria', 'General')
        producto.descripcion = request.form.get('descripcion', '')
        producto.cantidad = int(request.form.get('cantidad', 0))
        producto.precio = float(request.form.get('precio', 0))
        db.session.commit()
        flash('Producto actualizado correctamente.', 'success')
        return redirect(url_for('listar_productos'))
    return render_template('form_producto.html', producto=producto)


@app.route('/productos/<int:id>/eliminar', methods=['POST'])
def eliminar_producto(id):
    producto = Producto.query.get_or_404(id)
    db.session.delete(producto)
    db.session.commit()
    flash('Producto eliminado correctamente.', 'info')
    return redirect(url_for('listar_productos'))


@app.route('/movimientos', methods=['GET', 'POST'])
def movimientos():
    productos = Producto.query.order_by(Producto.nombre).all()
    if request.method == 'POST':
        producto_id = int(request.form['producto_id'])
        tipo = request.form['tipo']
        cantidad = int(request.form['cantidad'])
        observacion = request.form.get('observacion', '')
        producto = Producto.query.get_or_404(producto_id)

        if cantidad <= 0:
            flash('La cantidad debe ser mayor que cero.', 'danger')
            return redirect(url_for('movimientos'))

        if tipo == 'salida' and producto.cantidad < cantidad:
            flash('No hay existencias suficientes para registrar la salida.', 'danger')
            return redirect(url_for('movimientos'))

        if tipo == 'entrada':
            producto.cantidad += cantidad
        elif tipo == 'salida':
            producto.cantidad -= cantidad
        else:
            flash('Tipo de movimiento no válido.', 'danger')
            return redirect(url_for('movimientos'))

        movimiento = Movimiento(producto_id=producto.id, tipo=tipo, cantidad=cantidad, observacion=observacion)
        db.session.add(movimiento)
        db.session.commit()
        flash('Movimiento registrado correctamente.', 'success')
        return redirect(url_for('movimientos'))

    lista_movimientos = Movimiento.query.order_by(Movimiento.fecha.desc()).all()
    return render_template('movimientos.html', productos=productos, movimientos=lista_movimientos)


@app.route('/salud')
def salud():
    return {'estado': 'ok', 'servicio': 'app-inventarios-cloud'}


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.getenv('PORT', 5000)), debug=True)
