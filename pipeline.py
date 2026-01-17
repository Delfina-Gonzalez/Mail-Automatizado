import pandas as pd
import smtplib
from email.mime.text import MIMEText
import datetime
from pathlib import Path
import time

# Configuración de Rutas
PROJECT_ROOT = Path(__file__).parent.resolve()
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(exist_ok=True) 

# Lógica de la Query (Para Redash / SQL)
query = """ 
SELECT "name", "Usuario", "Chief email", "Chief name", "birthdayDate" 
FROM usuarios 
WHERE strftime('%m-%d', "birthdayDate") = strftime('%m-%d', 'now') 
AND instanceId = 9366;
""" # Adaptar a las columnas y tabla reales

conexion = None  # <--- Configura la conexión a la base de datos acá

def enviar_correo(destinatario, jefe, colaboradores):
    lista_empleados = "".join([f"• {r['name']} ({r['Usuario']})\n" for _, r in colaboradores.iterrows()])
    cantidad = len(colaboradores)
     
    sujeto = f"🎂 Cumpleaños en tu equipo: {cantidad} colaborador(es) cumplen años hoy"
    cuerpo = f"Hola {jefe},\n\nHoy cumplen años:\n{lista_empleados}\n¡Te pasamos sus mails para que los saludes!\n\nSaludos,\nEquipo de Notificaciones"

    msg = MIMEText(cuerpo)
    msg['Subject'] = sujeto
    msg['To'] = destinatario 
    msg['From'] = "notificaciones@tuempresa.com"

    try:
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login("tu_usuario@gmail.com", "clave")
            server.send_message(msg)
            print(f"✅ Mail enviado a {jefe} ({destinatario})")
    except Exception as e:
        print(f" Error enviando a {destinatario}: {e}")

def ejecutar_notificaciones():

    ahora_dt = datetime.datetime.now()
    fecha_hoy_str = ahora_dt.strftime("%Y-%m-%d")
    mes_dia_hoy = ahora_dt.strftime("%m-%d")
    
    df = pd.DataFrame()

    # 1. Intentar obtener datos de la base de datos
    if conexion is not None:
        try:
            df = pd.read_sql(query, conexion)
            print("Datos obtenidos desde la base de datos.")
        except Exception as e:
            print(f"Error en query: {e}. Intentando lectura local...")

    # 2. Leer archivo local si la DB falla o no está configurada
    if df.empty:
        try:
            # Buscamos archivos locales
            archivos = list(DATA_DIR.glob("*.xlsx"))
            if archivos:
                df = pd.read_excel(archivos[0])       
                # Solo los que cumplen HOY
                df['birthdayDate'] = pd.to_datetime(df['birthdayDate'], errors='coerce')
                df = df[df['birthdayDate'].dt.strftime('%m-%d') == mes_dia_hoy]                
                print(f"Datos obtenidos desde archivo local: {archivos[0].name}")
        except Exception as e:
            print(f" Error leyendo archivo local: {e}")

    if df.empty:
        print(f"[{ahora_dt}] No hay cumpleaños para procesar hoy.")
        return

    # 3. Guardar archivo de control diario (CSV)
    log_path = DATA_DIR / f"control_envios_{fecha_hoy_str}.csv"
    df.to_csv(log_path, index=False)

    # 4. Agrupar por jefe y enviar
    grupos_jefes = df.groupby(['Chief email', 'Chief name'])

    for (email_jefe, nombre_jefe), grupo in grupos_jefes:
        if pd.notna(email_jefe):
            enviar_correo(email_jefe, nombre_jefe, grupo)

# --- Automatización (Loop infinito) ---
print("Bot activo. Esperando a las 08:00 AM...")
while True:
    ahora = datetime.datetime.now()
    # Verifica que sea las 8:00 AM
    if ahora.hour == 8 and ahora.minute == 0:
        ejecutar_notificaciones()
        time.sleep(70)  # Pausa para no repetir dentro del mismo minuto
    
    time.sleep(30) # Revisa cada 30 segundos

