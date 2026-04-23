from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash # <--- NUEVO: Para encriptar claves

app = Flask(__name__)

# CONFIGURACIÓN CRÍTICA:
# 1. Necesitas una clave secreta para que 'session' y 'flash' funcionen.
app.config['SECRET_KEY'] = 'mi_clave_secreta_muy_segura'
# 2. Configuración de la base de datos SQLite
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///datos.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# DEFINICIÓN DE MODELOS (Lo que faltaba para que Usuario y Vehiculo existan)
class Usuario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100))
    apellido = db.Column(db.String(100))
    apartamento = db.Column(db.String(20))
    correo = db.Column(db.String(120), unique=True, nullable=False)
    telefono = db.Column(db.String(20))
    telefono_sec = db.Column(db.String(20))
    username = db.Column(db.String(80), unique=True)
    password = db.Column(db.String(200))
    # Relación con vehículos
    vehiculos = db.relationship('Vehiculo', backref='propietario', lazy=True)

class Vehiculo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    placa = db.Column(db.String(20), unique=True, nullable=False)
    tipo = db.Column(db.String(50))
    marca = db.Column(db.String(50))
    modelo = db.Column(db.String(50))
    color = db.Column(db.String(30))
    ano = db.Column(db.Integer)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)

@app.route('/')
def index():
    # Ruta inicial necesaria para los redirects
    return render_template('index.html')

@app.route('/registro', methods=['POST'])
def registro():
    # Obtenemos los datos y limpiamos espacios
    placa = request.form.get('placa', '').strip().upper()
    correo = request.form.get('correo', '').strip()
    
    if not placa or not correo:
        flash('La placa y el correo son obligatorios.')
        return redirect(url_for('index'))

    # Validaciones
    if Vehiculo.query.filter_by(placa=placa).first():
        flash(f'Ya el vehículo {placa} ha sido registrado.')
        return redirect(url_for('index'))

    if Usuario.query.filter_by(correo=correo).first():
        flash(f'El correo {correo} ya está registrado.')
        return redirect(url_for('index'))

    try:
        # Creamos el usuario
        nuevo_usuario = Usuario(
            nombre=request.form.get('nombre', '').strip(),
            apellido=request.form.get('apellido', '').strip(),
            apartamento=request.form.get('apartamento', '').strip(),
            correo=correo,
            telefono=request.form.get('telefono', '').strip(),
            telefono_sec=request.form.get('telefono_sec', '').strip()
        )
        db.session.add(nuevo_usuario)
        db.session.flush() # Obtenemos el ID para el vehículo

        # Creamos el vehículo
        nuevo_vehiculo = Vehiculo(
            placa=placa, 
            tipo=request.form.get('tipo'), 
            usuario_id=nuevo_usuario.id
        )
        db.session.add(nuevo_vehiculo)
        db.session.commit()

        # Guardamos AMBOS IDs en sesión para el siguiente paso
        session['registro_usuario_id'] = nuevo_usuario.id
        session['registro_vehiculo_id'] = nuevo_vehiculo.id
        
        flash('¡Registro exitoso!')
        return redirect(url_for('mostrar_formulario_registro'))
        
    except Exception as e:
        db.session.rollback()
        print(f"Error en el registro: {e}")
        flash('Ocurrió un error al procesar el registro.')
        return redirect(url_for('index'))

@app.route('/registro', methods=['GET'])
def mostrar_formulario_registro():
    """Muestra el formulario final (formulario2.html)"""
    if not session.get('registro_usuario_id'):
        return redirect(url_for('index'))
    return render_template('formulario2.html')

@app.route('/finalizar_registro', methods=['POST'])
def finalizar_registro():
    # 1. Recuperamos los IDs que guardamos en la sesión
    usuario_id = session.get('registro_usuario_id')
    vehiculo_id = session.get('registro_vehiculo_id')

    if not usuario_id or not vehiculo_id:
        flash("Sesión expirada. Intenta de nuevo.")
        return redirect(url_for('index'))

    # 2. Capturamos los datos del Paso 2
    password = request.form.get('password')
    confirm_password = request.form.get('confirm_password')
    username = request.form.get('username', '').strip()

    # Validación de campos obligatorios y contraseña
    if not username or not password:
        flash("El nombre de usuario y la contraseña son obligatorios.")
        return redirect(url_for('mostrar_formulario_registro'))

    if password != confirm_password:
        flash("Las contraseñas no coinciden.")
        return redirect(url_for('mostrar_formulario_registro'))

    try:
        # 3. Buscamos al usuario y al vehículo en la DB (Usando db.session.get para mayor compatibilidad)
        usuario = db.session.get(Usuario, usuario_id)
        vehiculo = db.session.get(Vehiculo, vehiculo_id)

        if not usuario or not vehiculo:
            flash("No se encontraron los datos previos. Inicia de nuevo.")
            return redirect(url_for('index'))

        # 4. Validar si el username ya existe antes de intentar guardar
        usuario_existente = Usuario.query.filter_by(username=username).first()
        if usuario_existente and usuario_existente.id != usuario.id:
            flash("El nombre de usuario ya está en uso. Elige otro.")
            return redirect(url_for('mostrar_formulario_registro'))

        # Llenamos los datos del usuario
        usuario.username = username
        usuario.password = generate_password_hash(password)

        # Llenamos los datos del vehículo
        vehiculo.marca = request.form.get('marca', '').strip()
        vehiculo.modelo = request.form.get('modelo', '').strip()
        vehiculo.color = request.form.get('color', '').strip()
        
        ano_raw = request.form.get('ano', '').strip()
        vehiculo.ano = int(ano_raw) if ano_raw.isdigit() else None

        db.session.commit()

        session.pop('registro_usuario_id', None)
        session.pop('registro_vehiculo_id', None)

        return "<h1>¡Registro Completado con Éxito!</h1><p><a href='/'>Volver al inicio</a></p>"
    except Exception as e:
        db.session.rollback()
        print(f"ERROR CRÍTICO: {e}")
        flash("Error interno al guardar. ¿Borraste el archivo datos.db viejo?")
        return redirect(url_for('mostrar_formulario_registro'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
