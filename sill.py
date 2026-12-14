# -*- coding: utf-8 -*-
import streamlit as st
import pandas as pd
from datetime import datetime
import json
from db import (leer_hoja, leer_hoja_fresco, escribir_hoja, get_supabase_client,
                validar_carga_masiva, leer_csv_subido, agregar_registros, contar_filas,
                leer_filtrado, leer_registro, insertar_filas, actualizar_fila,
                guardar_filas, eliminar_fila, max_consecutivo,
                consecutivo_y_ancho, formatear_consecutivo, siguiente_id,
                llamar_funcion, ErrorOperacion, mensaje_error, leer_por_partes,
                leer_config)
import streamlit.components.v1 as components

# Nombres de las tablas (compatibilidad con código existente)
SHEET_CLIENTES = "clientes"
SHEET_VEHICULOS = "vehiculos"
SHEET_LLANTAS = "llantas"
SHEET_SERVICIOS = "servicios"
SHEET_USUARIOS = "usuarios"
SHEET_MOVIMIENTOS = "movimientos"
SHEET_ALINEACIONES = "alineaciones"

# Nombre de la sección de desmontaje dentro de Servicios
SECCION_DESMONTAJE = "🔽 Desmontaje"

# Tipos de registro de la tabla servicios que corresponden a movimientos
TIPOS_MOVIMIENTO = ['montaje', 'desmontaje', 'rotacion', 'aprobacion_reencauche', 'rechazo_reencauche']

# Configuración de la página con colores personalizados
st.set_page_config(page_title="Sistema Integrado de Llantas", layout="wide", initial_sidebar_state="expanded")

# CSS personalizado con colores corporativos
st.markdown("""
    <style>
    /* Botones principales */
    .stButton>button {
        background-color: #2A2D62;
        color: white;
        border: none;
    }
    .stButton>button:hover {
        background-color: #F2B705;
        color: #2A2D62;
        border: none;
    }
    
    /* Tabs - solo texto amarillo, fondo transparente */
    .stTabs [data-baseweb="tab-list"] button {
        background-color: transparent;
        color: #5c5c5c;
    }
    
    .stTabs [data-baseweb="tab-list"] button[aria-selected="true"] {
        background-color: transparent;
        color: #F2B705 !important;
        font-weight: bold;
    }
    
    .stTabs [data-baseweb="tab-list"] button:hover {
        background-color: transparent;
        color: #F2B705;
    }
    
    .stTabs [data-baseweb="tab-highlight"] {
        background-color: #F2B705 !important;
    }
    
    /* Radio buttons - FORZAR AMARILLO */
    div[data-baseweb="radio"] > div,
    div[data-baseweb="radio"] > div > div,
    [role="radio"] > div,
    [role="radio"] > div > div {
        border-color: #cccccc !important;
    }
    
    div[data-baseweb="radio"]:hover > div,
    [role="radio"]:hover > div {
        border-color: #F2B705 !important;
    }
    
    div[data-baseweb="radio"] > div > div,
    [role="radio"] > div > div,
    div[aria-checked="true"] > div > div,
    [aria-checked="true"] > div > div {
        background-color: transparent !important;
    }
    
    div[data-baseweb="radio"][aria-checked="true"] > div,
    [role="radio"][aria-checked="true"] > div,
    div[aria-checked="true"] > div {
        border-color: #F2B705 !important;
    }
    
    div[data-baseweb="radio"][aria-checked="true"] > div > div,
    [role="radio"][aria-checked="true"] > div > div,
    div[aria-checked="true"] > div > div {
        background-color: #F2B705 !important;
    }
    
    [class*="st-"][class*="emotion"] [data-baseweb="radio"][aria-checked="true"] > div > div {
        background-color: #F2B705 !important;
    }
    
    [class*="st-"][class*="emotion"] [data-baseweb="radio"][aria-checked="true"] > div {
        border-color: #F2B705 !important;
    }
    
    /* Checkboxes */
    .stCheckbox > label > div[data-testid="stCheckbox"] > div {
        border-color: #cccccc;
    }
    
    .stCheckbox > label > div[data-testid="stCheckbox"]:hover > div {
        border-color: #F2B705;
    }
    
    .stCheckbox > label > div[data-testid="stCheckbox"] > div[data-checked="true"] {
        background-color: #F2B705 !important;
        border-color: #F2B705 !important;
    }
    
    /* Text input focus */
    .stTextInput > div > div > input:focus {
        border-color: #F2B705 !important;
        box-shadow: 0 0 0 1px #F2B705 !important;
    }
    
    /* Number input focus */
    .stNumberInput > div > div > input:focus {
        border-color: #F2B705 !important;
        box-shadow: 0 0 0 1px #F2B705 !important;
    }
    
    /* Date input focus */
    .stDateInput > div > div > input:focus {
        border-color: #F2B705 !important;
        box-shadow: 0 0 0 1px #F2B705 !important;
    }
    
    /* Selectbox focus */
    .stSelectbox > div > div:focus-within {
        border-color: #F2B705 !important;
        box-shadow: 0 0 0 1px #F2B705 !important;
    }
    
    /* Multiselect */
    .stMultiSelect > div > div:focus-within {
        border-color: #F2B705 !important;
        box-shadow: 0 0 0 1px #F2B705 !important;
    }
    
    /* Links */
    a {
        color: #2A2D62 !important;
    }
    
    a:hover {
        color: #F2B705 !important;
    }
    </style>
    """, unsafe_allow_html=True)

# ============= FUNCIONES AUXILIARES DE LIMPIEZA =============

def limpiar_clientes_asignados(valor):
    """Convierte clientes_asignados a string limpio, manejando floats y múltiples NITs"""
    if pd.isna(valor) or valor == '' or valor is None:
        return ''
    # Si es un número (float o int), convertir a int string
    if isinstance(valor, (int, float)):
        return str(int(valor))
    # Si es string, limpiar cada NIT separado por coma
    valor_str = str(valor)
    nits = []
    for nit in valor_str.split(','):
        nit = nit.strip()
        if nit:
            try:
                # Intentar convertir a int para eliminar decimales
                nits.append(str(int(float(nit))))
            except (ValueError, TypeError):
                nits.append(nit)
    return ','.join(nits)

def normalizar_columnas_id(df):
    """Normaliza todas las columnas de ID a tipo string para evitar inconsistencias"""
    columnas_id = ['id_vehiculo', 'id_llanta', 'id_servicio', 'id_movimiento',
                   'id_alineacion', 'id_usuario', 'placa_vehiculo', 'usuario']

    for col in columnas_id:
        if col in df.columns:
            df[col] = df[col].apply(lambda x: str(x).strip() if pd.notna(x) and str(x).strip() != 'nan' else '')

    return df

def generar_id_usuario(nombre, df_usuarios):
    """Genera ID de usuario automático: 3 primeras letras del nombre + consecutivo de 3 dígitos"""
    import unicodedata

    # Limpiar el nombre: quitar acentos y caracteres especiales
    nombre_limpio = unicodedata.normalize('NFD', nombre.upper())
    nombre_limpio = ''.join(c for c in nombre_limpio if unicodedata.category(c) != 'Mn')
    nombre_limpio = ''.join(c for c in nombre_limpio if c.isalpha() or c.isspace())

    # Tomar las primeras 3 letras del primer nombre
    partes = nombre_limpio.split()
    if partes:
        prefijo = partes[0][:3].upper()
    else:
        prefijo = "USR"

    # Asegurar que tenga exactamente 3 caracteres
    prefijo = prefijo.ljust(3, 'X')[:3]

    # Buscar el máximo consecutivo existente para este prefijo
    max_consecutivo = 0
    if not df_usuarios.empty and 'id_usuario' in df_usuarios.columns:
        for id_usr in df_usuarios['id_usuario'].values:
            if pd.notna(id_usr) and str(id_usr).startswith(prefijo):
                try:
                    num = int(str(id_usr)[3:])
                    if num > max_consecutivo:
                        max_consecutivo = num
                except (ValueError, IndexError):
                    pass

    # Generar nuevo ID
    nuevo_consecutivo = max_consecutivo + 1
    nuevo_id = f"{prefijo}{nuevo_consecutivo:03d}"

    return nuevo_id

def filtrar_por_clientes(df, columna_nit, clientes_acceso):
    """Filtra un DataFrame por clientes accesibles de forma segura"""
    if df.empty or columna_nit not in df.columns:
        return pd.DataFrame()
    # Convertir ambos a string para comparación consistente
    clientes_acceso_str = [str(c).strip() for c in clientes_acceso]
    return df[df[columna_nit].astype(str).str.strip().isin(clientes_acceso_str)]

def texto_limpio(valor):
    """Convierte un valor a texto, devolviendo '' para vacíos/NaN/None"""
    if valor is None:
        return ''
    try:
        if pd.isna(valor):
            return ''
    except (TypeError, ValueError):
        pass
    texto = str(valor).strip()
    return '' if texto.lower() in ('nan', 'none') else texto

def normalizar_posicion(posicion):
    """Normaliza una posición para compararla (ej: '1.0' → '1', 'di' → 'DI')"""
    pos = texto_limpio(posicion)
    try:
        return str(int(float(pos)))
    except (ValueError, TypeError):
        return pos.upper()

def parsear_fecha(valor):
    """Convierte una fecha guardada (dd/mm/aaaa o aaaa-mm-dd) a date; None si no se puede"""
    texto = texto_limpio(valor)
    if not texto:
        return None
    for formato in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto[:10], formato).date()
        except ValueError:
            continue
    fecha = pd.to_datetime(texto, errors='coerce', dayfirst=True)
    return None if pd.isna(fecha) else fecha.date()

def formatear_fecha_como(valor_original, fecha):
    """Formatea una fecha con el mismo formato que tenía el valor original"""
    if '-' in texto_limpio(valor_original)[:10]:
        return fecha.strftime("%Y-%m-%d")
    return fecha.strftime("%d/%m/%Y")

def existe_valor(df, columna, valor):
    """Verifica si un valor existe en una columna de forma segura"""
    if df.empty or columna not in df.columns:
        return False
    return str(valor) in df[columna].astype(str).values

def crear_movimiento(id_llanta, tipo, vida, placa_vehiculo='', posicion='', kilometraje=0,
                     nueva_disponibilidad='', marca_reencauche='', ref_reencauche='',
                     precio_reencauche=0, observaciones='', orden_trabajo='', planilla='', operario='',
                     nit_cliente=''):
    """Crea un nuevo registro de movimiento (se inserta en la tabla servicios)"""
    try:
        # Obtener nit_cliente de la llanta si no se proporcionó
        if not nit_cliente:
            llanta_match = leer_registro(SHEET_LLANTAS, id_llanta, 'id_llanta,nit_cliente')
            nit_cliente = llanta_match['nit_cliente'] if llanta_match is not None else ''

        # Generar ID de movimiento con formato id_cliente
        nuevo_id = generar_id_movimiento(nit_cliente) if nit_cliente else 'M001'

        # Obtener usuario actual
        usuario_actual = st.session_state.get('usuario', 'sistema')

        # Insertar directamente en servicios (movimientos = servicios con tipo de movimiento)
        sb = get_supabase_client()
        registro = {
            'id_servicio': nuevo_id,
            'orden_trabajo': orden_trabajo or '',
            'planilla': planilla or '',
            'fecha': datetime.now().strftime("%Y-%m-%d"),
            'id_llanta': id_llanta,
            'placa_vehiculo': placa_vehiculo or '',
            'posicion': str(posicion) if posicion else '',
            'vida': int(vida) if vida else 1,
            'tipo_servicio': tipo,
            'kilometraje': float(kilometraje) if kilometraje else 0,
            'nueva_disponibilidad': nueva_disponibilidad or '',
            'marca_reencauche': marca_reencauche or '',
            'ref_reencauche': ref_reencauche or '',
            'precio_reencauche': float(precio_reencauche) if precio_reencauche else 0,
            'observaciones': observaciones or '',
            'operario': operario or '',
            'usuario_registro': usuario_actual,
            'timestamp': datetime.now().isoformat()
        }
        sb.table('servicios').insert(registro).execute()
        return True
    except Exception as e:
        st.error(f"Error creando movimiento: {str(e)}")
        return False

# ============= REGLA DE KILOMETRAJE DEL VEHÍCULO (Fase 3) =============
# La base de datos no deja registrar en un vehículo un km menor que su último
# km registrado (sql/fase3_4_regla_km.sql). Estas funciones lo muestran en los
# formularios y avisan antes de guardar.
def km_actual_vehiculo(placa):
    """Último km registrado del vehículo y su fecha: (km, fecha) o (0, None)."""
    if not placa or str(placa).strip().lower() in ('', 'nan', 'none'):
        return 0.0, None
    try:
        df = leer_filtrado(SHEET_VEHICULOS, 'placa_vehiculo,kilometraje_actual,fecha_km_actual',
                           eq={'placa_vehiculo': str(placa)})
    except Exception:
        return 0.0, None
    if df.empty:
        return 0.0, None
    km = pd.to_numeric(df.iloc[0].get('kilometraje_actual'), errors='coerce')
    fecha = pd.to_datetime(df.iloc[0].get('fecha_km_actual'), errors='coerce')
    return (float(km) if pd.notna(km) else 0.0), (fecha.date() if pd.notna(fecha) else None)

def texto_km_actual(km, fecha):
    """Texto para los recuadros de información del vehículo."""
    if not km:
        return "📏 Km actual: **sin registros**"
    return f"📏 Km actual: **{km:,.0f}**" + (f" ({fecha:%d/%m/%Y})" if fecha else "")

def error_km_vehiculo(placa, km_nuevo, fecha_registro, km_actual, fecha_actual):
    """
    Mensaje si el km ingresado es menor que el último km del vehículo; None si
    está bien. Un registro con fecha anterior al último km lo valida la base de
    datos contra el km que el vehículo tenía en esa fecha.
    """
    if not km_nuevo or not km_actual:
        return None
    if fecha_actual and fecha_registro and fecha_registro < fecha_actual:
        return None
    if km_nuevo < km_actual:
        cuando = f" (registro del {fecha_actual:%d/%m/%Y})" if fecha_actual else ""
        return (f"El vehículo {placa} va en {km_actual:,.0f} km{cuando}. "
                f"El kilometraje no puede ser menor: ingresaste {km_nuevo:,.0f} km.")
    return None

# ============= FUNCIONES DE INICIALIZACIÓN =============
def inicializar_datos():
    """Inicializa los datos en Google Sheets si las hojas están vacías"""
    # Verificar si usuarios está vacío y crear usuarios por defecto
    df_usuarios = leer_hoja(SHEET_USUARIOS)
    if df_usuarios.empty:
        usuarios_default = pd.DataFrame([
            {'id_usuario': 'ADM001', 'usuario': 'admin', 'password_hash': 'admin123', 'nivel': 1, 'nombre': 'Administrador', 'clientes_asignados': ''},
            {'id_usuario': 'SUP001', 'usuario': 'supervisor', 'password_hash': 'super123', 'nivel': 2, 'nombre': 'Supervisor', 'clientes_asignados': ''},
            {'id_usuario': 'ADM002', 'usuario': 'admin_cliente', 'password_hash': 'cliente123', 'nivel': 4, 'nombre': 'Admin Cliente', 'clientes_asignados': ''},
            {'id_usuario': 'OPE001', 'usuario': 'operario', 'password_hash': 'oper123', 'nivel': 3, 'nombre': 'Operario', 'clientes_asignados': ''}
        ])
        escribir_hoja(SHEET_USUARIOS, usuarios_default)

# ============= FUNCIONES AUXILIARES =============
def calcular_costo_km_vida(id_llanta, vida, guardar=False):
    """
    Calcula el costo/km de una llanta en una vida específica
    Formula: precio_vida / km_recorridos_en_vida
    Si guardar=True, actualiza el CSV con el valor calculado
    Retorna None si no hay suficientes datos
    """
    try:
        # Solo la llanta y sus servicios de esa vida (filtrado en el servidor)
        llanta = leer_filtrado(SHEET_LLANTAS, eq={'id_llanta': id_llanta})
        if llanta.empty:
            return None
        df_servicios = leer_filtrado(SHEET_SERVICIOS, 'id_llanta,vida,km_llanta',
                                     eq={'id_llanta': id_llanta, 'vida': vida})

        # Obtener el precio de la vida correspondiente
        precio_col = f'precio_vida{vida}'
        if precio_col not in llanta.columns or pd.isna(llanta.iloc[0][precio_col]):
            return None
        
        precio = float(llanta.iloc[0][precio_col])
        
        # Obtener servicios de esa vida específica
        servicios_vida = df_servicios[
            (df_servicios['id_llanta'] == id_llanta) & 
            (df_servicios['vida'] == vida)
        ]
        
        if servicios_vida.empty or len(servicios_vida) < 2:
            return None
        
        # Kilómetros recorridos en esa vida (contador de la llanta, Fase 3)
        km_vida = pd.to_numeric(servicios_vida['km_llanta'], errors='coerce')
        km_inicial = km_vida.min()
        km_final = km_vida.max()
        km_recorridos = km_final - km_inicial
        
        if km_recorridos <= 0:
            return None
        
        # Calcular costo/km
        costo_km = precio / km_recorridos
        costo_km_redondeado = round(costo_km, 2)
        
        # Guardar en la base de datos si se solicita (solo esa llanta)
        if guardar:
            actualizar_fila(SHEET_LLANTAS, id_llanta, {f'costo_km_vida{vida}': costo_km_redondeado})
        
        return costo_km_redondeado
    
    except Exception as e:
        return None

def calcular_costo_km_acumulado(id_llanta):
    """
    Calcula el costo/km acumulado de todas las vidas de una llanta
    Formula: suma(precios_vidas) / km_totales
    """
    try:
        # Solo la llanta y sus servicios (filtrado en el servidor)
        llanta = leer_filtrado(SHEET_LLANTAS, eq={'id_llanta': id_llanta})
        if llanta.empty:
            return None
        df_servicios = leer_filtrado(SHEET_SERVICIOS, 'id_llanta,vida,km_llanta',
                                     eq={'id_llanta': id_llanta})

        # Sumar todos los precios de vidas que se han usado
        vida_val = llanta.iloc[0].get('vida_actual', llanta.iloc[0].get('vida', 1))
        vida_actual = int(vida_val) if pd.notna(vida_val) else 1
        precio_total = 0
        
        for v in range(1, vida_actual + 2):  # +2 porque vida 0 = nueva (vida1)
            precio_col = f'precio_vida{v}'
            if precio_col in llanta.columns and pd.notna(llanta.iloc[0][precio_col]):
                precio_total += float(llanta.iloc[0][precio_col])
        
        # Obtener todos los servicios de la llanta
        servicios_llanta = df_servicios[df_servicios['id_llanta'] == id_llanta]
        
        if servicios_llanta.empty or len(servicios_llanta) < 2:
            return None
        
        # Kilómetros totales recorridos (contador de la llanta, Fase 3)
        km_llanta = pd.to_numeric(servicios_llanta['km_llanta'], errors='coerce')
        km_inicial = km_llanta.min()
        km_final = km_llanta.max()
        km_totales = km_final - km_inicial
        
        if km_totales <= 0 or precio_total <= 0:
            return None
        
        # Calcular costo/km acumulado
        costo_km_acumulado = precio_total / km_totales
        return round(costo_km_acumulado, 2)
    
    except Exception as e:
        return None

def actualizar_costos_km_llanta(id_llanta):
    """
    Recalcula los costos/km de una llanta en la base de datos
    (precio de cada vida / km recorridos en esa vida según km_llanta).
    """
    try:
        llamar_funcion('sill_recalcular_costos_km', {'p_ids': [str(id_llanta)]})
        return True
    except ErrorOperacion as e:
        print(f"[COSTOS] Error recalculando costos/km de {id_llanta}: {e}")
        return False

def recalcular_costos_km_lote(df_llantas, df_servicios, ids_llantas):
    """
    Recalcula en memoria los costos/km de varias llantas (misma lógica que
    actualizar_costos_km_llanta) y retorna df_llantas actualizado, sin escribirlo.
    """
    df_llantas = df_llantas.copy()
    ids = set(str(i) for i in ids_llantas)
    servicios = df_servicios.copy() if not df_servicios.empty else pd.DataFrame(columns=['id_llanta', 'vida', 'km_llanta'])
    servicios['id_llanta'] = servicios['id_llanta'].astype(str)
    servicios['vida'] = pd.to_numeric(servicios['vida'], errors='coerce')
    servicios['km_llanta'] = pd.to_numeric(servicios['km_llanta'], errors='coerce')

    for idx, llanta in df_llantas[df_llantas['id_llanta'].astype(str).isin(ids)].iterrows():
        vida_val = pd.to_numeric(llanta.get('vida_actual', 1), errors='coerce')
        vida_actual = int(vida_val) if pd.notna(vida_val) else 1
        for v in range(1, min(vida_actual + 1, 4) + 1):
            costo_col = f'costo_km_vida{v}'
            precio = pd.to_numeric(llanta.get(f'precio_vida{v}'), errors='coerce')
            srv_vida = servicios[(servicios['id_llanta'] == str(llanta['id_llanta'])) & (servicios['vida'] == v)]
            costo = None
            if pd.notna(precio) and len(srv_vida) >= 2:
                km_recorridos = srv_vida['km_llanta'].max() - srv_vida['km_llanta'].min()
                if km_recorridos > 0:
                    costo = round(float(precio) / km_recorridos, 2)
            df_llantas.loc[idx, costo_col] = costo
    return df_llantas

def tiene_acceso_cliente(nit_cliente):
    """Verifica si el usuario tiene acceso al cliente especificado"""
    nivel = st.session_state.get('nivel', 999)

    # Solo nivel 1 (Admin) tiene acceso a todos los clientes
    if nivel == 1:
        return True

    # Niveles 2, 3 y 4 solo acceden a clientes asignados
    if nivel in [2, 3, 4]:
        clientes_asignados = st.session_state.get('clientes_asignados', '')
        if clientes_asignados:
            lista_clientes = [c.strip() for c in clientes_asignados.split(',')]
            return str(nit_cliente) in lista_clientes
        return False

    return False

def obtener_clientes_accesibles():
    """Retorna lista de NITs de clientes a los que el usuario tiene acceso"""
    nivel = st.session_state.get('nivel', 999)

    # Solo nivel 1 (Admin) ve todos los clientes
    if nivel == 1:
        df_clientes = leer_hoja(SHEET_CLIENTES)
        return df_clientes['nit'].tolist() if not df_clientes.empty else []

    # Niveles 2, 3 y 4 solo ven clientes asignados
    if nivel in [2, 3, 4]:
        clientes_asignados = st.session_state.get('clientes_asignados', '')
        # Asegurar que sea string válido (puede ser NaN, None, float)
        if clientes_asignados and pd.notna(clientes_asignados) and isinstance(clientes_asignados, str):
            return [c.strip() for c in clientes_asignados.split(',') if c.strip()]
        return []

    return []

# ============= SECCIONES (PESTAÑAS QUE SOLO EJECUTAN LA ELEGIDA) =============
def pestanas(nombres, key):
    """
    Reemplazo de st.tabs: st.tabs ejecuta el código de TODAS las pestañas en
    cada recarga (y cada una lee sus datos), aunque solo se vea una. Este
    selector solo ejecuta la sección elegida. Retorna una lista de booleanos
    en el mismo orden que `nombres`, para usar con `if tab1:`.
    """
    elegida = st.radio("Sección", nombres, horizontal=True, key=key, label_visibility="collapsed")
    st.divider()
    return [elegida == nombre for nombre in nombres]

# ============= AVISOS Y FILTRO DE CLIENTE =============
def avisar_y_recargar(clave, mensaje, limpiar=()):
    """
    Guarda un aviso de éxito para mostrarlo después de recargar la página
    (st.rerun borra los mensajes) y limpia los campos indicados del formulario.
    """
    st.session_state[f'_aviso_{clave}'] = mensaje
    for key in limpiar:
        st.session_state.pop(key, None)
    st.rerun()

def mostrar_aviso(clave):
    """Muestra el aviso guardado por avisar_y_recargar, si existe"""
    mensaje = st.session_state.pop(f'_aviso_{clave}', None)
    if mensaje:
        st.success(mensaje)
        st.toast(mensaje.split('\n')[0])

def selector_cliente(key, label="👥 Cliente"):
    """
    Selector de cliente con opción 'Todos'. Retorna el NIT elegido o None (todos).
    Si el usuario tiene un solo cliente no muestra nada y retorna ese cliente.
    """
    clientes_acceso = obtener_clientes_accesibles()
    if len(clientes_acceso) <= 1:
        return clientes_acceso[0] if clientes_acceso else None
    df_clientes = filtrar_por_clientes(leer_hoja(SHEET_CLIENTES), 'nit', clientes_acceso)
    nombres = dict(zip(df_clientes['nit'], df_clientes['nombre_cliente'])) if not df_clientes.empty else {}
    opciones = ['Todos'] + sorted(nombres.keys(), key=lambda n: str(nombres.get(n, n)))
    seleccion = st.selectbox(label, options=opciones, format_func=lambda x: 'Todos' if x == 'Todos' else nombres.get(x, x), key=key)
    return None if seleccion == 'Todos' else seleccion

def filtrar_cliente(df, columna_nit, nit_cliente):
    """Filtra un DataFrame por un cliente; si nit_cliente es None no filtra"""
    if nit_cliente is None or df.empty or columna_nit not in df.columns:
        return df
    return df[df[columna_nit].astype(str).str.strip() == str(nit_cliente).strip()]

# ============= BÚSQUEDA CON BOTÓN =============
# Las pantallas con muchos datos no consultan nada al abrirse ni al cambiar
# un filtro: solo cuando el usuario pulsa Buscar. Así la espera ocurre solo
# cuando el usuario sabe que pidió una consulta.

def boton_buscar(clave, filtros, etiqueta="🔍 Buscar"):
    """
    Muestra el botón Buscar. Retorna los filtros de la última búsqueda
    (None si todavía no se ha buscado). Si el usuario cambia un filtro, los
    resultados no se actualizan hasta que vuelva a pulsar Buscar.
    """
    filtros = dict(filtros)
    if st.button(etiqueta, type="primary", key=f"_btn_buscar_{clave}"):
        st.session_state[f'_busqueda_{clave}'] = filtros
        st.session_state.pop(clave_resultado(clave), None)
    buscados = st.session_state.get(f'_busqueda_{clave}')
    if buscados is None:
        st.info("Elige los filtros y pulsa **Buscar** para ver los datos.")
    elif buscados != filtros:
        st.caption("⚠️ Cambiaste los filtros: pulsa **Buscar** para actualizar los resultados.")
    return buscados

def clave_resultado(clave):
    """Clave de sesión del resultado guardado (borrarla obliga a consultar de nuevo)."""
    return f'_resultado_{clave}'

def resultado_busqueda(clave, consulta):
    """Hace la consulta una sola vez por búsqueda y guarda el resultado en la sesión."""
    k = clave_resultado(clave)
    if k not in st.session_state:
        with st.spinner("Buscando..."):
            st.session_state[k] = consulta()
    return st.session_state[k]

def nits_consulta(nit_elegido):
    """NITs a consultar: el cliente elegido (si es accesible) o todos los accesibles."""
    acceso = [str(c).strip() for c in obtener_clientes_accesibles()]
    if nit_elegido is not None:
        return [str(nit_elegido).strip()] if str(nit_elegido).strip() in acceso else []
    return acceso

def placas_de_clientes(nits, frente=None):
    """Placas de los vehículos de esos clientes (tabla pequeña, en caché)."""
    df_veh = filtrar_por_clientes(leer_hoja(SHEET_VEHICULOS), 'nit_cliente', nits)
    if frente and not df_veh.empty and 'frente' in df_veh.columns:
        df_veh = df_veh[df_veh['frente'].astype(str) == str(frente)]
    if df_veh.empty:
        return []
    return sorted(df_veh['placa_vehiculo'].dropna().astype(str).unique())

def llantas_de_clientes(nits, columnas='id_llanta,nit_cliente', eq=None, contiene=None, in_=None):
    """Llantas de esos clientes, filtradas en el servidor."""
    nits = [n for n in nits if n]
    if not nits:
        return pd.DataFrame()
    eq = dict(eq or {})
    if len(nits) == 1:
        eq['nit_cliente'] = nits[0]
        df = leer_filtrado(SHEET_LLANTAS, columnas, eq=eq, contiene=contiene, in_=in_)
    elif in_ is not None:
        df = leer_filtrado(SHEET_LLANTAS, columnas, eq=eq, contiene=contiene, in_=in_)
        df = filtrar_por_clientes(df, 'nit_cliente', nits) if not df.empty else df
    else:
        df = leer_filtrado(SHEET_LLANTAS, columnas, eq=eq, contiene=contiene, in_=('nit_cliente', nits))
    return df

def filtros_placa_llanta(clave, nits, con_fechas=True, dias_defecto=None):
    """
    Filtros de las pantallas de edición: placa (lista de vehículos del cliente),
    ID de llanta (texto, admite parte del ID) y rango de fechas opcional.
    """
    col1, col2 = st.columns(2)
    with col1:
        placa = st.selectbox("🚛 Placa", options=['Todas'] + placas_de_clientes(nits), key=f"{clave}_placa")
    with col2:
        texto_llanta = st.text_input("⚙️ ID Llanta (o parte del ID)", key=f"{clave}_llanta").strip()
    desde = hasta = None
    if con_fechas:
        col3, col4 = st.columns(2)
        valor_desde = (datetime.now() - pd.Timedelta(days=dias_defecto)).date() if dias_defecto else None
        with col3:
            desde = st.date_input("Desde", value=valor_desde, key=f"{clave}_desde")
        with col4:
            hasta = st.date_input("Hasta", value=None, key=f"{clave}_hasta")
    return {'nits': tuple(nits), 'placa': None if placa == 'Todas' else placa,
            'llanta': texto_llanta or None, 'desde': desde, 'hasta': hasta}

def rango_fechas(filtros):
    """Rango de fecha_dt para leer_filtrado a partir de los filtros (None = sin rango)."""
    if not filtros.get('desde') and not filtros.get('hasta'):
        return None
    return {'fecha_dt': (filtros['desde'].isoformat() if filtros.get('desde') else None,
                         filtros['hasta'].isoformat() if filtros.get('hasta') else None)}

def servicios_buscados(filtros, columnas='*', tipos=None, excluir_tipos=None):
    """
    Servicios que cumplen los filtros de filtros_placa_llanta (placa y/o llanta
    obligatorias), solo de llantas de los clientes accesibles.
    """
    nits = list(filtros['nits'])
    eq = {}
    if filtros.get('placa'):
        eq['placa_vehiculo'] = filtros['placa']
    if tipos and len(tipos) == 1:
        eq['tipo_servicio'] = tipos[0]
    ids = None
    if filtros.get('llanta'):
        df_ll = llantas_de_clientes(nits, contiene={'id_llanta': filtros['llanta']})
        ids = df_ll['id_llanta'].astype(str).tolist() if not df_ll.empty else []
        if not ids:
            return pd.DataFrame()
    df = leer_filtrado(SHEET_SERVICIOS, columnas, eq=eq, rango=rango_fechas(filtros),
                       in_=('id_llanta', ids) if ids is not None else None)
    if df.empty:
        return df
    if ids is None:
        # Solo placa: se dejan solo las llantas de los clientes accesibles
        ids_srv = df['id_llanta'].astype(str).unique().tolist()
        permitidas = llantas_de_clientes(nits, in_=('id_llanta', ids_srv))
        df = df[df['id_llanta'].astype(str).isin(set(permitidas['id_llanta'].astype(str)) if not permitidas.empty else set())]
    if tipos:
        df = df[df['tipo_servicio'].isin(tipos)]
    if excluir_tipos:
        df = df[~df['tipo_servicio'].isin(excluir_tipos)]
    return df

def cliente_servicios():
    """Cliente elegido en el selector de la pantalla Servicios (None = todos)"""
    return st.session_state.get('_srv_cliente_nit')

# Columnas de llantas que usan las pantallas de Servicios (evita traer precios, costos, etc.)
COLS_LLANTA_SERVICIOS = ('id_llanta,nit_cliente,marca_llanta,referencia,dimension,vida_actual,'
                         'disponibilidad,estado_reencauche,placa_actual,posicion_actual,'
                         'km_ultimo_montaje,kilometros_totales,total_regrabaciones')

def nits_servicios():
    """NITs que se consultan en Servicios: el cliente elegido o todos los accesibles."""
    acceso = [str(c).strip() for c in obtener_clientes_accesibles()]
    elegido = cliente_servicios()
    if elegido is not None:
        return [str(elegido).strip()] if str(elegido).strip() in acceso else []
    return acceso

def llantas_por_estado(nits, disponibilidades, placa=None, columnas=COLS_LLANTA_SERVICIOS):
    """
    Llantas de los clientes `nits` con alguna de las `disponibilidades`,
    filtradas en el servidor (opcionalmente solo las de una placa).
    """
    nits = [str(n).strip() for n in nits if str(n).strip()]
    if not nits:
        return pd.DataFrame()
    eq = {}
    if placa is not None:
        eq['placa_actual'] = str(placa)
    if len(disponibilidades) == 1:
        eq['disponibilidad'] = disponibilidades[0]
    if len(nits) == 1:
        eq['nit_cliente'] = nits[0]
        in_ = ('disponibilidad', disponibilidades) if len(disponibilidades) > 1 else None
    else:
        in_ = ('nit_cliente', nits)
    df = leer_filtrado(SHEET_LLANTAS, columnas, eq=eq, in_=in_)
    if not df.empty and len(disponibilidades) > 1:
        df = df[df['disponibilidad'].isin(disponibilidades)]
    return df

def posiciones_ocupadas_vehiculo(placa):
    """{posición normalizada: id_llanta} de las llantas montadas en la placa (consulta al servidor)."""
    montadas = leer_filtrado(SHEET_LLANTAS, 'id_llanta,posicion_actual',
                             eq={'disponibilidad': 'al_piso', 'placa_actual': str(placa)})
    ocupadas = {}
    for _, row in montadas.iterrows():
        pos_raw = row.get('posicion_actual', '')
        # Normalizar: si es numérico (1.0, 2.0), convertir a entero string ("1", "2")
        try:
            pos = str(int(float(pos_raw)))
        except (ValueError, TypeError):
            pos = str(pos_raw).strip().upper() if not pd.isna(pos_raw) else ''
        if pos and pos != 'nan':
            ocupadas[pos] = str(row['id_llanta'])
    return ocupadas

def etiquetas(df, columna_id, formato):
    """dict {id: texto} para format_func de selectbox (evita filtrar el DataFrame por cada opción)."""
    return {fila[columna_id]: formato(fila) for _, fila in df.iterrows()}

def obtener_operarios_cliente(nit_cliente):
    """Retorna lista de operarios (usuarios nivel 3) asignados a un cliente específico"""
    df_usuarios = leer_hoja(SHEET_USUARIOS)

    if df_usuarios.empty:
        return []

    operarios = []
    for idx, row in df_usuarios.iterrows():
        nivel = row.get('nivel', 0)
        # Solo operarios (nivel 3)
        if int(nivel) == 3:
            clientes_asignados = row.get('clientes_asignados', '')
            if clientes_asignados and pd.notna(clientes_asignados):
                lista_clientes = [c.strip() for c in str(clientes_asignados).split(',') if c.strip()]
                if str(nit_cliente) in lista_clientes:
                    nombre = row.get('nombre', row.get('usuario', 'Sin nombre'))
                    operarios.append(nombre)

    return operarios

def obtener_id_cliente(nit_cliente):
    """Obtiene el id_cliente a partir del NIT. Retorna el id_cliente o 'XX00' si no existe."""
    df_clientes = leer_hoja(SHEET_CLIENTES)
    if df_clientes.empty or 'id_cliente' not in df_clientes.columns:
        return 'XX00'
    cliente_data = df_clientes[df_clientes['nit'] == nit_cliente]
    if cliente_data.empty:
        return 'XX00'
    id_cliente = str(cliente_data['id_cliente'].values[0]).strip()
    return id_cliente if id_cliente and id_cliente != 'nan' else 'XX00'

def generar_id_cliente(nombre_cliente, df_clientes):
    """
    Genera ID de cliente: 2 primeras letras del nombre + consecutivo 2 dígitos.
    Ejemplo: TR01, TR02, ME01
    """
    import unicodedata

    nombre_limpio = unicodedata.normalize('NFD', nombre_cliente.upper())
    nombre_limpio = ''.join(c for c in nombre_limpio if unicodedata.category(c) != 'Mn')
    nombre_limpio = ''.join(c for c in nombre_limpio if c.isalpha())

    prefijo = nombre_limpio[:2] if len(nombre_limpio) >= 2 else nombre_limpio.ljust(2, 'X')

    # Buscar máximo consecutivo GLOBAL entre todos los clientes
    max_consecutivo = 0
    if not df_clientes.empty and 'id_cliente' in df_clientes.columns:
        for id_val in df_clientes['id_cliente'].values:
            if pd.notna(id_val):
                id_str = str(id_val).strip()
                # Extraer el número final (últimos dígitos) de cualquier id_cliente
                num_str = ''
                for c in reversed(id_str):
                    if c.isdigit():
                        num_str = c + num_str
                    else:
                        break
                if num_str:
                    try:
                        num = int(num_str)
                        if num > max_consecutivo:
                            max_consecutivo = num
                    except ValueError:
                        pass

    nuevo_id = f"{prefijo}{max_consecutivo + 1:02d}"
    return nuevo_id

def generar_id_unico(nit_cliente, frente=None, id_usuario=None, tipo='vehiculo'):
    """
    Genera ID único para vehículos y llantas basado en id_cliente.
    Formato vehículo: {id_cliente}_V{2 dígitos}           → TR01_V01
    Formato llanta:   {id_cliente}_{frente}_LL{2 dígitos}  → TR01_BO_LL01
    """
    import unicodedata
    id_cliente = obtener_id_cliente(nit_cliente)

    if tipo == 'vehiculo':
        prefijo_completo = id_cliente + '_V'
        hoja, col_id = SHEET_VEHICULOS, 'id_vehiculo'
    else:
        if frente:
            f_limpio = unicodedata.normalize('NFD', str(frente).upper())
            f_limpio = ''.join(c for c in f_limpio if unicodedata.category(c) != 'Mn')
            f_limpio = ''.join(c for c in f_limpio if c.isalpha())
            frente_abbrev = f_limpio[:2] if len(f_limpio) >= 2 else f_limpio.ljust(2, 'X')
        else:
            frente_abbrev = 'GE'
        prefijo_completo = f"{id_cliente}_{frente_abbrev}_LL"
        hoja, col_id = SHEET_LLANTAS, 'id_llanta'

    # El máximo se consulta en el servidor (sin descargar la tabla)
    return siguiente_id(hoja, col_id, prefijo_completo, 2)

def generar_id_servicio(nit_cliente, frente=None):
    """
    Genera ID de servicio basado en id_cliente.
    Formato: {id_cliente}_S{4 dígitos o los que ya use el cliente}  → TR01_S0001
    """
    id_cliente = obtener_id_cliente(nit_cliente)

    prefijo_completo = id_cliente + '_S'
    return siguiente_id(SHEET_SERVICIOS, 'id_servicio', prefijo_completo, 4)

def generar_id_alineacion(nit_cliente):
    """
    Genera ID de alineación basado en id_cliente.
    Formato: {id_cliente}_A{3 dígitos}  → TR01_A001
    """
    id_cliente = obtener_id_cliente(nit_cliente)

    prefijo_completo = id_cliente + '_A'
    return siguiente_id(SHEET_ALINEACIONES, 'id_alineacion', prefijo_completo, 3)

def generar_id_movimiento(nit_cliente):
    """
    Genera ID de movimiento basado en id_cliente.
    Formato: {id_cliente}_M{3 dígitos}  → TR01_M001
    """
    id_cliente = obtener_id_cliente(nit_cliente)

    # Se consulta la tabla servicios (no la vista): así también cuentan los _M
    # de tipos que la vista no muestra, como aprobacion_reencauche.
    prefijo_completo = id_cliente + '_M'
    return siguiente_id(SHEET_SERVICIOS, 'id_servicio', prefijo_completo, 3)

# ============= SISTEMA DE AUTENTICACIÓN =============
def login():
    """Sistema de login con niveles de usuario"""
    st.title("🔐 Sistema Integrado de Llantas")
    st.subheader("Inicio de Sesión")
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        usuario = st.text_input("Usuario o ID usuario")
        password = st.text_input("Contraseña", type="password")
        
        if st.button("Iniciar Sesión", use_container_width=True):
            df_usuarios = leer_hoja(SHEET_USUARIOS)
            ingreso = usuario.strip()

            # Se acepta el nombre de usuario o el ID de usuario (este último sin distinguir mayúsculas)
            coincide = df_usuarios['usuario'] == ingreso
            if 'id_usuario' in df_usuarios.columns and ingreso:
                coincide = coincide | (df_usuarios['id_usuario'].astype(str).str.strip().str.upper() == ingreso.upper())
            user_data = df_usuarios[coincide & (df_usuarios['password_hash'] == password)]

            # Usuario desactivado (activo = false): no puede entrar, pero no se borra
            if not user_data.empty and 'activo' in user_data.columns \
                    and str(user_data.iloc[0]['activo']).strip() == 'No':
                st.error("🔒 Este usuario está desactivado. Contacta al administrador.")
                return

            if not user_data.empty:
                st.session_state['logged_in'] = True
                # Guardar siempre el nombre de usuario real, aunque se haya ingresado con el ID
                st.session_state['usuario'] = user_data.iloc[0]['usuario']
                st.session_state['nivel'] = int(user_data.iloc[0]['nivel'])
                st.session_state['nombre'] = user_data.iloc[0]['nombre']

                # Guardar clientes_asignados (ya viene limpio desde leer_hoja)
                if 'clientes_asignados' in user_data.columns:
                    clientes_valor = user_data.iloc[0]['clientes_asignados']
                    # Usar limpiar_clientes_asignados por seguridad
                    st.session_state['clientes_asignados'] = limpiar_clientes_asignados(clientes_valor)
                else:
                    st.session_state['clientes_asignados'] = ''

                st.rerun()
            else:
                st.error("Usuario, ID usuario o contraseña incorrectos")

def verificar_permiso(nivel_requerido):
    """Verifica si el usuario tiene el nivel necesario"""
    if st.session_state.get('nivel', 999) > nivel_requerido:
        st.error(f"⛔ No tienes permisos suficientes. Se requiere nivel {nivel_requerido} o superior.")
        return False
    return True

# ============= FUNCIÓN: SUBIR DATOS CSV =============
def filas_de_clientes_accesibles(tabla, df):
    """
    Máscara de las filas de un CSV que pertenecen a los clientes del usuario.
    Vehículos y llantas: por nit_cliente. Servicios y movimientos: por la
    llanta, que debe existir y ser de un cliente del usuario.
    """
    acceso = {str(c).strip() for c in obtener_clientes_accesibles()}
    if tabla in ('vehiculos', 'llantas'):
        if 'nit_cliente' not in df.columns:
            return pd.Series(False, index=df.index)
        return df['nit_cliente'].astype(str).str.strip().isin(acceso)
    if tabla == 'servicios':
        if 'id_llanta' not in df.columns:
            return pd.Series(False, index=df.index)
        ids = df['id_llanta'].dropna().astype(str).str.strip().unique().tolist()
        df_ll = llantas_de_clientes(sorted(acceso), in_=('id_llanta', ids)) if ids else pd.DataFrame()
        validas = set(df_ll['id_llanta'].astype(str)) if not df_ll.empty else set()
        return df['id_llanta'].astype(str).str.strip().isin(validas)
    return pd.Series(False, index=df.index)
def subir_datos_csv(embedded=False):
    """Carga masiva desde CSV: solo agrega filas nuevas (INSERT), nunca sobrescribe ni borra."""

    if not embedded:
        st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/megallanta-logo.png", width=200)
        st.header("📤 Subir Datos desde CSV")
    else:
        st.subheader("📤 Subir Datos desde CSV")

    if not verificar_permiso(2):  # Administrador y supervisor (este, solo de sus clientes)
        return
    es_admin = st.session_state.get('nivel') == 1

    mostrar_aviso('csv')
    
    st.subheader("Selecciona qué datos deseas cargar")
    
    tipo_dato = st.selectbox(
        "Tipo de Datos",
        options=(["Clientes"] if es_admin else []) + ["Vehículos", "Llantas", "Servicios", "Movimientos"]
    )
    if not es_admin:
        st.caption("Solo se agregan registros de tus clientes asignados; las demás filas se omiten.")
    
    hojas = {
        "Clientes": SHEET_CLIENTES,
        "Vehículos": SHEET_VEHICULOS,
        "Llantas": SHEET_LLANTAS,
        "Servicios": SHEET_SERVICIOS,
        "Movimientos": SHEET_MOVIMIENTOS,
    }

    st.info("ℹ️ La carga **solo agrega** registros nuevos. Nunca modifica ni borra "
            "los datos que ya existen: se omiten las filas cuyo ID ya está en el sistema "
            "y, en clientes y vehículos, las de un NIT o placa ya registrados.")

    archivo = st.file_uploader(f"Subir archivo CSV de {tipo_dato}", type=['csv'])

    if archivo is not None:
        try:
            df_nuevo, codificacion = leer_csv_subido(archivo)
        except Exception as e:
            st.error(f"Error al leer el archivo: {str(e)}")
            st.info("Asegúrate de que el archivo sea un CSV con las columnas correctas")
            return
        if codificacion != 'utf-8-sig':
            st.info("ℹ️ El archivo no venía en UTF-8 (es normal al guardarlo desde Excel). "
                    "Se leyó como Windows-1252 para conservar las tildes y la ñ.")

        st.write(f"**Vista previa de los datos** ({len(df_nuevo)} filas en el archivo):")
        st.dataframe(df_nuevo.head(), use_container_width=True, hide_index=True)

        try:
            with st.spinner("Revisando el archivo (IDs, valores y kilometrajes)..."):
                rev = validar_carga_masiva(hojas[tipo_dato], df_nuevo)
        except Exception as e:
            st.error(f"❌ No se puede cargar el archivo: {str(e)}")
            return

        pk = rev['pk']
        # Supervisor: solo filas de sus clientes
        fuera_de_clientes = 0
        if not es_admin and not rev['df_nuevos'].empty:
            permitidas = filas_de_clientes_accesibles(rev['tabla'], rev['df_nuevos'])
            fuera_de_clientes = int((~permitidas).sum())
            rev['df_nuevos'] = rev['df_nuevos'][permitidas]
        n_nuevos = len(rev['df_nuevos'])

        st.subheader("Revisión antes de agregar")
        c1, c2, c3 = st.columns(3)
        c1.metric("Registros actuales", f"{rev['total_actual']:,}")
        c2.metric("Se agregarán", f"{n_nuevos:,}")
        c3.metric("Total después", f"{rev['total_actual'] + n_nuevos:,}")

        if rev['ids_existentes']:
            st.warning(f"⚠️ {len(rev['ids_existentes'])} fila(s) tienen un `{pk}` que ya existe. "
                       "Se **omitirán** y los datos actuales no se tocarán.")
            with st.expander("Ver IDs que ya existen"):
                st.write(", ".join(rev['ids_existentes']))
        if rev['ids_duplicados_archivo']:
            st.warning(f"⚠️ {len(rev['ids_duplicados_archivo'])} `{pk}` aparecen repetidos dentro del archivo. "
                       "Esas filas se **omitirán**; corrija el archivo si deben cargarse.")
            with st.expander("Ver IDs repetidos en el archivo"):
                st.write(", ".join(rev['ids_duplicados_archivo']))
        nombre_nat = {'placa_vehiculo': 'placa', 'nit': 'NIT'}.get(rev['llave_natural'], rev['llave_natural'])
        if rev['naturales_existentes']:
            st.warning(f"⚠️ {len(rev['naturales_existentes'])} {nombre_nat}(s) ya están registradas en el sistema "
                       "(aunque tengan otro ID). Esas filas se **omitirán** para no duplicar.")
            with st.expander(f"Ver {nombre_nat}s que ya existen"):
                st.write(", ".join(rev['naturales_existentes']))
        if rev['naturales_duplicados_archivo']:
            st.warning(f"⚠️ {len(rev['naturales_duplicados_archivo'])} {nombre_nat}(s) aparecen repetidas dentro "
                       "del archivo. Esas filas se **omitirán**; corrija el archivo si deben cargarse.")
            with st.expander(f"Ver {nombre_nat}s repetidas en el archivo"):
                st.write(", ".join(rev['naturales_duplicados_archivo']))
        if rev['naturales_vacios']:
            st.warning(f"⚠️ {rev['naturales_vacios']} fila(s) no tienen {nombre_nat} y se omitirán.")
        for col, info in rev['valores_invalidos'].items():
            detalle = ", ".join(f'"{v}" ({n} fila(s))' for v, n in info['valores'].items())
            st.warning(f"⚠️ Valores no válidos en la columna `{col}`: {detalle}. Esas filas se **omitirán**. "
                       f"Valores permitidos: {', '.join(info['permitidos'])}.")
        for col, valores in rev.get('textos_danados', {}).items():
            detalle = ", ".join(f'"{v}" ({n} fila(s))' for v, n in valores.items())
            st.warning(f"⚠️ La columna `{col}` tiene letras dañadas (�) que no se pudieron corregir: "
                       f"{detalle}. Esas filas se **omitirán**. Corrija las tildes en el archivo, "
                       "guárdelo como **CSV UTF-8** y vuelva a subirlo.")
        km_conf = rev.get('km_conflictos')
        if km_conf is not None and not km_conf.empty:
            st.warning(f"⚠️ {len(km_conf)} fila(s) de {km_conf['placa_vehiculo'].nunique()} vehículo(s) tienen un "
                       "**kilometraje menor** que un registro anterior del mismo vehículo (en el archivo o en el "
                       "sistema). La regla de km no permite guardarlas, así que se **omitirán**; el resto se "
                       "guarda en orden de fecha y km. Si un km está mal digitado, corríjalo en el archivo y "
                       "vuelva a subirlo.")
            with st.expander("Ver filas omitidas por kilometraje"):
                st.dataframe(km_conf, use_container_width=True, hide_index=True)
                st.download_button("⬇️ Descargar filas omitidas (CSV)",
                                   km_conf.to_csv(index=False, sep=';').encode('utf-8-sig'),
                                   file_name="filas_omitidas_kilometraje.csv", mime="text/csv",
                                   key="csv_km_omitidas")
        if rev['ids_vacios']:
            st.warning(f"⚠️ {rev['ids_vacios']} fila(s) no tienen `{pk}` y se omitirán.")
        if fuera_de_clientes:
            st.warning(f"⚠️ {fuera_de_clientes} fila(s) son de clientes que no tienes asignados "
                       "(o de llantas que no existen) y se **omitirán**.")
        if rev['columnas_ignoradas']:
            st.info("Columnas del archivo que no existen en la tabla y se ignorarán: "
                    + ", ".join(rev['columnas_ignoradas']))

        col1, col2 = st.columns(2)

        with col1:
            if st.button(f"✅ Agregar {n_nuevos} registros nuevos", type="primary",
                         disabled=n_nuevos == 0):
                antes = rev['total_actual']
                try:
                    with st.spinner("Agregando registros..."):
                        insertadas = agregar_registros(rev['tabla'], rev['df_nuevos'])
                except Exception as e:
                    st.error(f"❌ Error al agregar: {str(e)}")
                    st.info("Los registros que ya existían no fueron modificados.")
                    return
                despues = contar_filas(rev['tabla'])
                omitidas = len(df_nuevo) - insertadas
                avisar_y_recargar('csv', f"✅ {insertadas} registros de {tipo_dato} agregados. "
                                         f"Antes: {antes:,} → Ahora: {despues:,}"
                                         + (f" ({omitidas} fila(s) omitidas)" if omitidas else ""))

        with col2:
            if st.button("❌ Cancelar"):
                st.rerun()

# ============= FUNCIÓN: ELIMINAR Y CORREGIR DATOS =============
# ============= EDICIÓN DE ROTACIONES Y ALINEACIONES =============
def obtener_rotaciones(df_servicios):
    """
    Agrupa los registros de cada rotación de llanta.
    Cada rotación guarda dos filas en servicios: el servicio (con posicion_nueva)
    y el movimiento (con la posición nueva en 'posicion'). Se emparejan por llanta,
    placa, kilometraje y posición nueva.
    """
    if df_servicios.empty or 'tipo_servicio' not in df_servicios.columns:
        return []

    df_rot = df_servicios[df_servicios['tipo_servicio'] == 'rotacion'].copy()
    if df_rot.empty:
        return []

    df_rot['_ts'] = pd.to_datetime(df_rot['timestamp'], errors='coerce', utc=True, format='mixed') if 'timestamp' in df_rot.columns else pd.NaT
    pos_nueva_col = df_rot['posicion_nueva'].apply(texto_limpio) if 'posicion_nueva' in df_rot.columns else pd.Series('', index=df_rot.index)
    df_srv = df_rot[pos_nueva_col != '']
    df_mov = df_rot[pos_nueva_col == '']

    rotaciones = []
    movs_usados = set()

    for _, srv in df_srv.iterrows():
        candidatos = df_mov[
            (~df_mov['id_servicio'].isin(movs_usados)) &
            (df_mov['id_llanta'].astype(str) == str(srv['id_llanta'])) &
            (df_mov['placa_vehiculo'].astype(str) == str(srv.get('placa_vehiculo', ''))) &
            (pd.to_numeric(df_mov['kilometraje'], errors='coerce') == pd.to_numeric(srv.get('kilometraje'), errors='coerce')) &
            (df_mov['posicion'].apply(normalizar_posicion) == normalizar_posicion(srv.get('posicion_nueva')))
        ]
        mov = None
        if not candidatos.empty:
            if pd.notna(srv['_ts']) and candidatos['_ts'].notna().any():
                mov = candidatos.loc[(candidatos['_ts'] - srv['_ts']).abs().idxmin()]
            else:
                mov = candidatos.iloc[0]
            movs_usados.add(mov['id_servicio'])

        rotaciones.append({
            'id_servicio': srv['id_servicio'],
            'id_movimiento': mov['id_servicio'] if mov is not None else '',
            'id_llanta': str(srv['id_llanta']),
            'placa_vehiculo': texto_limpio(srv.get('placa_vehiculo')),
            'kilometraje': pd.to_numeric(srv.get('kilometraje'), errors='coerce'),
            'fecha': texto_limpio(srv.get('fecha')),
            'fecha_mov': texto_limpio(mov.get('fecha')) if mov is not None else '',
            'pos_anterior': texto_limpio(srv.get('posicion')),
            'pos_nueva': texto_limpio(srv.get('posicion_nueva')),
            'orden_trabajo': texto_limpio(srv.get('orden_trabajo')),
            'planilla': texto_limpio(srv.get('planilla')),
            'operario': texto_limpio(srv.get('operario')),
            'ts': srv['_ts'],
        })

    # Movimientos de rotación sin servicio asociado
    for _, mov in df_mov[~df_mov['id_servicio'].isin(movs_usados)].iterrows():
        obs = texto_limpio(mov.get('observaciones'))
        pos_anterior = ''
        if '→' in obs:
            pos_anterior = obs.split('→')[0].replace('Rotación:', '').strip()
        rotaciones.append({
            'id_servicio': '',
            'id_movimiento': mov['id_servicio'],
            'id_llanta': str(mov['id_llanta']),
            'placa_vehiculo': texto_limpio(mov.get('placa_vehiculo')),
            'kilometraje': pd.to_numeric(mov.get('kilometraje'), errors='coerce'),
            'fecha': '',
            'fecha_mov': texto_limpio(mov.get('fecha')),
            'pos_anterior': pos_anterior,
            'pos_nueva': texto_limpio(mov.get('posicion')),
            'orden_trabajo': texto_limpio(mov.get('orden_trabajo')),
            'planilla': texto_limpio(mov.get('planilla')),
            'operario': texto_limpio(mov.get('operario')),
            'ts': mov['_ts'],
        })

    rotaciones.sort(key=lambda r: r['ts'] if pd.notna(r['ts']) else pd.Timestamp.min.tz_localize('UTC'), reverse=True)
    return rotaciones

def editar_rotaciones():
    """Pestaña para editar o eliminar la rotación de una llanta (servicio + movimiento)"""
    st.subheader("Gestión de Rotaciones")
    mostrar_aviso('ed_rotacion')
    cliente_filtro = selector_cliente("ed_filtro_cliente_rot")
    st.caption("Cada cambio se aplica al servicio y al movimiento de la rotación de la llanta seleccionada.")

    filtros = filtros_placa_llanta("rot_edit", nits_consulta(cliente_filtro))
    buscados = boton_buscar("rot_edit", filtros)
    if buscados is None:
        return
    if not buscados['placa'] and not buscados['llanta']:
        st.warning("Elige una placa o escribe un ID de llanta y pulsa **Buscar**.")
        return

    # Solo las rotaciones de la placa / llanta buscadas (filtrado en el servidor)
    rotaciones = resultado_busqueda("rot_edit", lambda: obtener_rotaciones(
        servicios_buscados(buscados, tipos=['rotacion'])))
    if not rotaciones:
        st.info("No hay rotaciones con estos filtros")
        return
    st.caption(f"{len(rotaciones)} rotaciones encontradas")

    rot_por_clave = {(r['id_servicio'] or r['id_movimiento']): r for r in rotaciones}

    def formato_rotacion(clave):
        r = rot_por_clave[clave]
        km = f"{r['kilometraje']:,.0f}" if pd.notna(r['kilometraje']) else 'N/A'
        return f"{r['fecha'] or r['fecha_mov']} | {r['placa_vehiculo']} | Llanta {r['id_llanta']} | {r['pos_anterior'] or '?'} → {r['pos_nueva']} | Km {km}"

    clave = st.selectbox("Seleccionar Rotación", options=list(rot_por_clave.keys()),
                         format_func=formato_rotacion, key="rot_edit_select")
    rot = rot_por_clave[clave]

    # ¿Es la rotación más reciente de la llanta y sigue en esa posición?
    # (se consultan todas las rotaciones de esa llanta, no solo las del filtro)
    llanta = leer_registro(SHEET_LLANTAS, rot['id_llanta'])
    if llanta is None:
        st.error(f"No se encontró la llanta {rot['id_llanta']}")
        return
    rotaciones_llanta = obtener_rotaciones(leer_filtrado(
        SHEET_SERVICIOS, eq={'id_llanta': rot['id_llanta'], 'tipo_servicio': 'rotacion'}))
    posteriores = [r for r in rotaciones_llanta
                   if r['id_llanta'] == rot['id_llanta'] and pd.notna(r['ts']) and pd.notna(rot['ts']) and r['ts'] > rot['ts']]
    es_ultima = (not posteriores
                 and texto_limpio(llanta.get('disponibilidad')) == 'al_piso'
                 and texto_limpio(llanta.get('placa_actual')) == rot['placa_vehiculo']
                 and normalizar_posicion(llanta.get('posicion_actual')) == normalizar_posicion(rot['pos_nueva']))

    st.info(f"**Llanta:** {rot['id_llanta']} | **Vehículo:** {rot['placa_vehiculo']} | "
            f"**Rotación:** {rot['pos_anterior'] or '?'} → {rot['pos_nueva']} | "
            f"**Servicio:** {rot['id_servicio'] or 'no encontrado'} | **Movimiento:** {rot['id_movimiento'] or 'no encontrado'}")
    if es_ultima:
        st.caption("📍 Es la rotación más reciente de esta llanta: al guardar también se actualiza su posición actual.")
    else:
        st.caption("ℹ️ La llanta ya cambió de posición después de esta rotación: los cambios no modifican su posición actual.")

    col1, col2, col3 = st.columns(3)
    with col1:
        fecha_original = rot['fecha'] or rot['fecha_mov']
        nueva_fecha = st.date_input("Fecha", value=parsear_fecha(fecha_original) or datetime.now().date(), key=f"rot_edit_fecha_{clave}")
        km_actual = int(rot['kilometraje']) if pd.notna(rot['kilometraje']) else 0
        nuevo_km = st.number_input("Kilometraje", min_value=0, value=km_actual, key=f"rot_edit_km_{clave}")
    with col2:
        nueva_pos_anterior = st.text_input("Posición anterior", value=rot['pos_anterior'], key=f"rot_edit_pos_ant_{clave}").strip()
        nueva_pos_nueva = st.text_input("Posición nueva", value=rot['pos_nueva'], key=f"rot_edit_pos_nueva_{clave}").strip()
    with col3:
        nueva_ot = st.text_input("Orden de Trabajo", value=rot['orden_trabajo'], key=f"rot_edit_ot_{clave}")
        nueva_planilla = st.text_input("Planilla", value=rot['planilla'], key=f"rot_edit_planilla_{clave}")
        nuevo_operario = st.text_input("Operario", value=rot['operario'], key=f"rot_edit_operario_{clave}")

    # Otras llantas montadas en el vehículo, para validar posiciones repetidas
    otras_montadas = leer_filtrado(SHEET_LLANTAS, 'id_llanta,posicion_actual',
                                   eq={'disponibilidad': 'al_piso', 'placa_actual': rot['placa_vehiculo']})
    if not otras_montadas.empty:
        otras_montadas = otras_montadas[otras_montadas['id_llanta'].astype(str) != rot['id_llanta']]

    def llanta_en_posicion(posicion):
        ocupada = otras_montadas[otras_montadas['posicion_actual'].apply(normalizar_posicion) == normalizar_posicion(posicion)]
        return None if ocupada.empty else str(ocupada.iloc[0]['id_llanta'])

    sb = get_supabase_client()
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    col_btn1, col_btn2 = st.columns(2)

    with col_btn1:
        if st.button("💾 Guardar Cambios", key="guardar_rotacion", type="primary"):
            cambia_posicion = normalizar_posicion(nueva_pos_nueva) != normalizar_posicion(rot['pos_nueva'])
            ocupante = llanta_en_posicion(nueva_pos_nueva) if es_ultima and cambia_posicion else None
            if not nueva_pos_nueva:
                st.error("⚠️ La posición nueva es obligatoria")
            elif normalizar_posicion(nueva_pos_anterior) == normalizar_posicion(nueva_pos_nueva):
                st.error("⚠️ La posición anterior y la nueva no pueden ser iguales")
            elif ocupante:
                st.error(f"⚠️ La posición **{nueva_pos_nueva}** está ocupada por la llanta **{ocupante}** en el vehículo {rot['placa_vehiculo']}. Corrige primero esa llanta.")
            else:
                comunes = {
                    'kilometraje': float(nuevo_km),
                    'orden_trabajo': nueva_ot,
                    'planilla': nueva_planilla,
                    'operario': nuevo_operario,
                }
                try:
                    if rot['id_servicio']:
                        sb.table('servicios').update({
                            **comunes,
                            'fecha': formatear_fecha_como(rot['fecha'], nueva_fecha),
                            'posicion': nueva_pos_anterior,
                            'posicion_nueva': nueva_pos_nueva,
                        }).eq('id_servicio', rot['id_servicio']).execute()
                    if rot['id_movimiento']:
                        sb.table('servicios').update({
                            **comunes,
                            'fecha': formatear_fecha_como(rot['fecha_mov'], nueva_fecha),
                            'posicion': nueva_pos_nueva,
                            'observaciones': f"Rotación: {nueva_pos_anterior} → {nueva_pos_nueva}",
                        }).eq('id_servicio', rot['id_movimiento']).execute()
                    if es_ultima and cambia_posicion:
                        sb.table('llantas').update({
                            'posicion_actual': nueva_pos_nueva,
                            'fecha_modificacion': ahora,
                        }).eq('id_llanta', rot['id_llanta']).execute()
                    guardado = True
                except Exception as e:
                    guardado = False
                    st.error(f"Error actualizando la rotación: {str(e)}")
                if guardado:
                    if nuevo_km != km_actual:
                        actualizar_costos_km_llanta(rot['id_llanta'])
                    avisar_y_recargar('ed_rotacion', "✅ Rotación actualizada (servicio y movimiento)",
                                      limpiar=[clave_resultado('rot_edit')])

    with col_btn2:
        revertir = False
        if es_ultima and rot['pos_anterior']:
            ocupante_anterior = llanta_en_posicion(rot['pos_anterior'])
            if ocupante_anterior:
                st.caption(f"⚠️ La posición {rot['pos_anterior']} está ocupada por la llanta {ocupante_anterior}: la llanta conservará la posición {rot['pos_nueva']}.")
            else:
                revertir = st.checkbox(f"Devolver la llanta a la posición {rot['pos_anterior']}", value=True, key=f"rot_revertir_{clave}")
        if st.button("🗑️ Eliminar Rotación", key="eliminar_rotacion"):
            try:
                for id_registro in (rot['id_servicio'], rot['id_movimiento']):
                    if id_registro:
                        sb.table('servicios').delete().eq('id_servicio', id_registro).execute()
                if revertir:
                    sb.table('llantas').update({
                        'posicion_actual': rot['pos_anterior'],
                        'fecha_modificacion': ahora,
                    }).eq('id_llanta', rot['id_llanta']).execute()
                eliminado = True
            except Exception as e:
                eliminado = False
                st.error(f"Error eliminando la rotación: {str(e)}")
            if eliminado:
                actualizar_costos_km_llanta(rot['id_llanta'])
                avisar_y_recargar('ed_rotacion', "✅ Rotación eliminada (servicio y movimiento)",
                                      limpiar=[clave_resultado('rot_edit')])

def editar_alineaciones():
    """Pestaña para editar o eliminar alineaciones"""
    st.subheader("Gestión de Alineaciones")
    mostrar_aviso('ed_alineacion')
    cliente_filtro = selector_cliente("ed_filtro_cliente_alin")

    nits = nits_consulta(cliente_filtro)
    col1, col2, col3 = st.columns(3)
    with col1:
        placa = st.selectbox("🚛 Placa", options=['Todas'] + placas_de_clientes(nits), key="alin_edit_placa")
    with col2:
        desde = st.date_input("Desde", value=(datetime.now() - pd.Timedelta(days=90)).date(), key="alin_edit_desde")
    with col3:
        hasta = st.date_input("Hasta", value=None, key="alin_edit_hasta")
    buscados = boton_buscar("alin_edit", {'nits': tuple(nits), 'placa': None if placa == 'Todas' else placa,
                                          'desde': desde, 'hasta': hasta})
    if buscados is None:
        return

    def consulta_alineaciones():
        eq = {'placa_vehiculo': buscados['placa']} if buscados['placa'] else {}
        nits_b = list(buscados['nits'])
        if not nits_b:
            return pd.DataFrame()
        if len(nits_b) == 1:
            eq['nit_cliente'] = nits_b[0]
            in_ = None
        else:
            in_ = ('nit_cliente', nits_b)
        return leer_filtrado(SHEET_ALINEACIONES, eq=eq, in_=in_, rango=rango_fechas(buscados))

    df_alineaciones = resultado_busqueda("alin_edit", consulta_alineaciones)
    if df_alineaciones.empty:
        st.info("No hay alineaciones con estos filtros")
        return

    df_alineaciones = df_alineaciones.sort_values('id_alineacion', ascending=False)
    id_editar = st.selectbox(
        "Seleccionar Alineación",
        options=df_alineaciones['id_alineacion'].values,
        format_func=lambda x: f"{x} - {df_alineaciones[df_alineaciones['id_alineacion']==x]['placa_vehiculo'].values[0]} ({df_alineaciones[df_alineaciones['id_alineacion']==x]['fecha'].values[0]})",
        key="select_alineacion_editar"
    )
    alineacion = df_alineaciones[df_alineaciones['id_alineacion'] == id_editar].iloc[0]

    st.info(f"**Alineación seleccionada:** {id_editar} | Placa: {alineacion.get('placa_vehiculo', 'N/A')} | Fecha: {alineacion.get('fecha', 'N/A')} | Km: {alineacion.get('kilometraje', 'N/A')}")

    cambios = {}
    col1, col2 = st.columns(2)
    with col1:
        fecha_original = alineacion.get('fecha', '')
        nueva_fecha = st.date_input("Fecha", value=parsear_fecha(fecha_original) or datetime.now().date(), key=f"edit_fecha_alin_{id_editar}")
        cambios['fecha'] = formatear_fecha_como(fecha_original, nueva_fecha)
        km_actual = pd.to_numeric(alineacion.get('kilometraje'), errors='coerce')
        cambios['kilometraje'] = float(st.number_input("Kilometraje", min_value=0, value=int(km_actual) if pd.notna(km_actual) else 0, key=f"edit_km_alin_{id_editar}"))
        # Campos de texto opcionales (solo si existen en la tabla)
        etiquetas_texto = {'orden_trabajo': "Orden de Trabajo", 'planilla': "Planilla",
                           'operario': "Operario", 'alineador': "Alineador"}
        for col, etiqueta in etiquetas_texto.items():
            if col in df_alineaciones.columns:
                cambios[col] = st.text_input(etiqueta, value=texto_limpio(alineacion.get(col)), key=f"edit_{col}_alin_{id_editar}")
    with col2:
        etiquetas_angulos = {'angulo_inicial_izq': "Ángulo inicial izq.", 'angulo_final_izq': "Ángulo final izq.",
                             'angulo_inicial_der': "Ángulo inicial der.", 'angulo_final_der': "Ángulo final der."}
        for col, etiqueta in etiquetas_angulos.items():
            if col in df_alineaciones.columns:
                valor = pd.to_numeric(alineacion.get(col), errors='coerce')
                cambios[col] = st.number_input(etiqueta, value=float(valor) if pd.notna(valor) else 0.0, step=0.1, key=f"edit_{col}_alin_{id_editar}")
        cambios['observaciones'] = st.text_area("Observaciones", value=texto_limpio(alineacion.get('observaciones')), key=f"edit_obs_alin_{id_editar}")

    sb = get_supabase_client()
    col_btn1, col_btn2 = st.columns(2)
    with col_btn1:
        if st.button("💾 Guardar Cambios", key="guardar_alineacion", type="primary"):
            try:
                sb.table('alineaciones').update(cambios).eq('id_alineacion', id_editar).execute()
                guardado = True
            except Exception as e:
                guardado = False
                st.error(f"Error actualizando la alineación: {str(e)}")
            if guardado:
                avisar_y_recargar('ed_alineacion', "✅ Alineación actualizada con éxito",
                                  limpiar=[clave_resultado('alin_edit')])
    with col_btn2:
        if st.button("🗑️ Eliminar Alineación", key="eliminar_alineacion"):
            try:
                sb.table('alineaciones').delete().eq('id_alineacion', id_editar).execute()
                eliminado = True
            except Exception as e:
                eliminado = False
                st.error(f"Error eliminando la alineación: {str(e)}")
            if eliminado:
                avisar_y_recargar('ed_alineacion', "✅ Alineación eliminada con éxito",
                                  limpiar=[clave_resultado('alin_edit')])

def eliminar_corregir_datos():
    """Función para eliminar o corregir datos"""
    
    st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/megallanta-logo.png", width=200)
    st.header("✏️ Eliminar o Corregir Datos")
    
    if not verificar_permiso(2):
        return
    
    tab1, tab2, tab3, tab_rot, tab_alin, tab4, tab5 = pestanas(["🚛 Vehículos", "⚙️ Llantas", "🛠️ Servicios", "🔄 Rotaciones", "🔧 Alineaciones", "👤 Clientes", "📦 Movimientos"], key="sec_editar_datos")
    
    if tab1:
        st.subheader("Gestión de Vehículos")
        mostrar_aviso('ed_vehiculo')
        cliente_filtro = selector_cliente("ed_filtro_cliente_veh")
        df_vehiculos = leer_hoja(SHEET_VEHICULOS)
        
        if not df_vehiculos.empty:
            clientes_acceso = obtener_clientes_accesibles()
            df_vehiculos = filtrar_por_clientes(df_vehiculos, 'nit_cliente', clientes_acceso)
            df_vehiculos = filtrar_cliente(df_vehiculos, 'nit_cliente', cliente_filtro)
            
            if not df_vehiculos.empty:
                id_editar = st.selectbox("Seleccionar Vehículo",
                    df_vehiculos['id_vehiculo'].values,
                    format_func=lambda x: f"ID {x} - {df_vehiculos[df_vehiculos['id_vehiculo']==x]['placa_vehiculo'].values[0]}",
                    key="select_vehiculo_editar")
                
                vehiculo = df_vehiculos[df_vehiculos['id_vehiculo'] == id_editar].iloc[0]

                st.info(f"**Vehículo seleccionado:** {id_editar} | Placa: {vehiculo.get('placa_vehiculo', 'N/A')} | Marca: {vehiculo.get('marca', 'N/A')} | Línea: {vehiculo.get('linea', 'N/A')} | Estado: {vehiculo.get('estado', 'N/A')}")

                col1, col2, col3 = st.columns(3)
                with col1:
                    nueva_marca = st.text_input("Marca", value=vehiculo.get('marca', ''), key=f"edit_marca_vehiculo_{id_editar}")
                    nuevo_estado = st.selectbox("Estado",
                        options=['no_asignado', 'activo', 'fuera_de_servicio'],
                        index=['no_asignado', 'activo', 'fuera_de_servicio'].index(vehiculo.get('estado', 'no_asignado')),
                        key=f"edit_estado_vehiculo_{id_editar}")

                with col2:
                    nueva_linea = st.text_input("Línea", value=vehiculo.get('linea', ''), key=f"edit_linea_vehiculo_{id_editar}")
                    nuevo_km_inicial = st.number_input("Kilometraje Inicial", value=float(vehiculo.get('kilometraje_inicial', 0)), key=f"edit_km_vehiculo_{id_editar}")

                with col3:
                    nueva_tipologia = st.text_input("Tipología", value=vehiculo.get('tipologia', ''), key=f"edit_tipologia_vehiculo_{id_editar}")
                    nuevo_calculo = st.selectbox("Cálculo KMs",
                        options=['odometro', 'promedio', 'tabla'],
                        index=['odometro', 'promedio', 'tabla'].index(vehiculo.get('calculo_kms', 'odometro')),
                        key=f"edit_calculo_vehiculo_{id_editar}")
                
                col_btn1, col_btn2 = st.columns(2)
                with col_btn1:
                    if st.button("💾 Guardar Cambios", key="guardar_vehiculo"):
                        try:
                            actualizar_fila(SHEET_VEHICULOS, id_editar, {
                            'marca': nueva_marca,
                            'linea': nueva_linea,
                            'tipologia': nueva_tipologia,
                            'estado': nuevo_estado,
                            'kilometraje_inicial': nuevo_km_inicial,
                            'calculo_kms': nuevo_calculo,
                        })
                        except Exception as e:
                            st.error(f"❌ No se pudo actualizar el vehículo: {e}")
                            st.stop()
                        avisar_y_recargar('ed_vehiculo', "✅ Vehículo actualizado con éxito")
                
                with col_btn2:
                    if st.button("🗑️ Eliminar Vehículo", key="eliminar_vehiculo"):
                        try:
                            eliminar_fila(SHEET_VEHICULOS, id_editar)
                        except Exception as e:
                            st.error(f"❌ No se pudo eliminar el vehículo: {e}")
                            st.stop()
                        avisar_y_recargar('ed_vehiculo', "✅ Vehículo eliminado con éxito")
            else:
                st.info("No tienes vehículos accesibles")
        else:
            st.info("No hay vehículos registrados")
    
    if tab2:
        st.subheader("Gestión de Llantas")
        mostrar_aviso('ed_llanta')
        cliente_filtro = selector_cliente("ed_filtro_cliente_llanta")
        filtros = filtros_placa_llanta("ed_llanta", nits_consulta(cliente_filtro), con_fechas=False)
        buscados = boton_buscar("ed_llanta", filtros)
        if buscados is None:
            df_llantas = None
        elif not buscados['placa'] and not buscados['llanta']:
            st.warning("Elige una placa o escribe un ID de llanta y pulsa **Buscar**.")
            df_llantas = None
        else:
            eq_ll = {'placa_actual': buscados['placa']} if buscados['placa'] else None
            contiene_ll = {'id_llanta': buscados['llanta']} if buscados['llanta'] else None
            df_llantas = resultado_busqueda("ed_llanta", lambda: llantas_de_clientes(
                list(buscados['nits']), '*', eq=eq_ll, contiene=contiene_ll))

        if df_llantas is not None:
            if not df_llantas.empty:
                id_editar = st.selectbox("Seleccionar Llanta", df_llantas['id_llanta'].values, key="select_llanta_editar")
                
                llanta = df_llantas[df_llantas['id_llanta'] == id_editar].iloc[0]

                st.info(f"**Llanta seleccionada:** {id_editar} | Marca: {llanta.get('marca_llanta', 'N/A')} | Ref: {llanta.get('referencia', 'N/A')} | Dimensión: {llanta.get('dimension', 'N/A')} | Disponibilidad: {llanta.get('disponibilidad', 'N/A')}")

                col1, col2, col3 = st.columns(3)
                with col1:
                    nueva_marca = st.text_input("Marca", value=llanta.get('marca_llanta', ''), key=f"edit_marca_llanta_{id_editar}")
                    nueva_referencia = st.text_input("Referencia", value=llanta.get('referencia', ''), key=f"edit_referencia_llanta_{id_editar}")

                with col2:
                    nueva_dimension = st.text_input("Dimensión", value=llanta.get('dimension', ''), key=f"edit_dimension_llanta_{id_editar}")
                    precio_v1 = st.number_input("Precio Vida 1", value=float(llanta.get('precio_vida1', 0)), key=f"edit_precio_v1_llanta_{id_editar}")

                with col3:
                    precio_v2 = st.number_input("Precio Vida 2", value=float(llanta.get('precio_vida2', 0)), key=f"edit_precio_v2_llanta_{id_editar}")
                    precio_v3 = st.number_input("Precio Vida 3", value=float(llanta.get('precio_vida3', 0)), key=f"edit_precio_v3_llanta_{id_editar}")

                precio_v4 = st.number_input("Precio Vida 4", value=float(llanta.get('precio_vida4', 0)), key=f"edit_precio_v4_llanta_{id_editar}")

                # Reencauches de cada vida (desde catalogo_reencauche)
                cambios_reenc = {}
                vida_ll = int(llanta.get('vida_actual', 1)) if pd.notna(llanta.get('vida_actual')) else 1
                if vida_ll >= 2:
                    st.write("**Reencauches**")
                    try:
                        df_cat_reenc = cargar_catalogo_reencauche()
                    except Exception as error:
                        st.error(f"No se pudo leer el catálogo de reencauches en Supabase: {error}")
                        df_cat_reenc = pd.DataFrame()
                    for n in range(1, min(vida_ll, 4)):
                        texto_actual = llanta.get(f'reencauche{n}', '')
                        texto_actual = texto_actual if pd.notna(texto_actual) and texto_actual else 'sin dato'
                        if st.checkbox(f"Cambiar reencauche de la vida {n + 1} (actual: {texto_actual})",
                                       key=f"edit_cambiar_reenc{n}_{id_editar}"):
                            sel = selector_reencauche(df_cat_reenc, f"edit_reenc{n}_{id_editar}",
                                                      id_actual=llanta.get(f'id_reencauche{n}'),
                                                      columnas=st.columns(4))
                            if sel is not None:
                                cambios_reenc[f'reencauche{n}'] = texto_reencauche(sel)
                                cambios_reenc[f'id_reencauche{n}'] = valor_nativo(sel['id'])

                st.info("💡 Los costos/km se recalculan automáticamente al guardar cambios")
                
                if st.button("💾 Guardar Cambios", key="guardar_llanta"):
                    try:
                        actualizar_fila(SHEET_LLANTAS, id_editar, {
                        'marca_llanta': nueva_marca,
                        'referencia': nueva_referencia,
                        'dimension': nueva_dimension,
                        'precio_vida1': precio_v1,
                        'precio_vida2': precio_v2,
                        'precio_vida3': precio_v3,
                        'precio_vida4': precio_v4,
                        **cambios_reenc,
                    })
                    except Exception as e:
                        st.error(f"❌ No se pudo actualizar la llanta: {e}")
                        st.stop()
                    
                    # Recalcular costos/km después de guardar
                    actualizar_costos_km_llanta(id_editar)
                    
                    avisar_y_recargar('ed_llanta', "✅ Llanta actualizada con éxito",
                                      limpiar=[clave_resultado('ed_llanta')])
                
                if st.button("🗑️ Eliminar Llanta", key="eliminar_llanta"):
                    try:
                        eliminar_fila(SHEET_LLANTAS, id_editar)
                    except Exception as e:
                        st.error(f"❌ No se pudo eliminar la llanta: {e}")
                        st.stop()
                    avisar_y_recargar('ed_llanta', "✅ Llanta eliminada con éxito",
                                      limpiar=[clave_resultado('ed_llanta')])
            else:
                st.info("No hay llantas con estos filtros")
    
    if tab3:
        st.subheader("Gestión de Servicios")
        mostrar_aviso('ed_servicio')
        cliente_filtro = selector_cliente("ed_filtro_cliente_srv")
        st.caption("Las rotaciones se editan en la pestaña 🔄 Rotaciones y los montajes/desmontajes en 📦 Movimientos.")
        filtros = filtros_placa_llanta("ed_srv", nits_consulta(cliente_filtro), dias_defecto=365)
        buscados = boton_buscar("ed_srv", filtros)
        if buscados is not None and not buscados['placa'] and not buscados['llanta']:
            st.warning("Elige una placa o escribe un ID de llanta y pulsa **Buscar**.")
            buscados = None
        # Solo servicios de llantas de clientes accesibles, sin movimientos ni rotaciones
        df_servicios = pd.DataFrame() if buscados is None else resultado_busqueda(
            "ed_srv", lambda: servicios_buscados(buscados, excluir_tipos=TIPOS_MOVIMIENTO))
        if not df_servicios.empty:
            df_servicios = df_servicios.sort_values('id_servicio', ascending=False)
        df_servicios_visibles = df_servicios

        if not df_servicios_visibles.empty:
            id_servicio_editar = st.selectbox("Seleccionar Servicio", df_servicios_visibles['id_servicio'].values, key="select_servicio_editar")

            servicio = df_servicios[df_servicios['id_servicio'] == id_servicio_editar].iloc[0]

            st.info(f"**Servicio seleccionado:** {id_servicio_editar} | Llanta: {servicio.get('id_llanta', 'N/A')} | Placa: {servicio.get('placa_vehiculo', 'N/A')} | Fecha: {servicio.get('fecha', 'N/A')} | Tipo: {servicio.get('tipo_servicio', 'N/A')}")

            col1, col2, col3 = st.columns(3)

            with col1:
                # Fecha del servicio
                fecha_actual = servicio.get('fecha', '')
                fecha_parsed = parsear_fecha(fecha_actual) or datetime.now().date()
                nueva_fecha = st.date_input("Fecha", value=fecha_parsed, key=f"edit_fecha_servicio_{id_servicio_editar}")

                # Kilometraje
                km_actual = int(servicio.get('kilometraje', 0)) if pd.notna(servicio.get('kilometraje')) else 0
                nuevo_km = st.number_input("Kilometraje", min_value=0, value=km_actual, key=f"edit_km_servicio_{id_servicio_editar}")

            with col2:
                st.write("**Profundidades (mm)**")
                prof1_actual = float(servicio.get('profundidad_1', 10.0)) if pd.notna(servicio.get('profundidad_1')) else 10.0
                prof2_actual = float(servicio.get('profundidad_2', 10.0)) if pd.notna(servicio.get('profundidad_2')) else 10.0
                prof3_actual = float(servicio.get('profundidad_3', 10.0)) if pd.notna(servicio.get('profundidad_3')) else 10.0

                nueva_prof1 = st.number_input("Profundidad 1", min_value=0.0, max_value=30.0, value=prof1_actual, step=0.5, key=f"edit_prof1_{id_servicio_editar}")
                nueva_prof2 = st.number_input("Profundidad 2", min_value=0.0, max_value=30.0, value=prof2_actual, step=0.5, key=f"edit_prof2_{id_servicio_editar}")
                nueva_prof3 = st.number_input("Profundidad 3", min_value=0.0, max_value=30.0, value=prof3_actual, step=0.5, key=f"edit_prof3_{id_servicio_editar}")

            with col3:
                st.write("**Servicios Realizados**")
                edit_balanceo = st.checkbox("Balanceo", value=(servicio.get('balanceo', 'No') == 'Sí'), key=f"edit_balanceo_{id_servicio_editar}")
                edit_reparacion = st.checkbox("Reparación", value=(servicio.get('reparacion', 'No') == 'Sí'), key=f"edit_reparacion_{id_servicio_editar}")
                edit_despinche = st.checkbox("Despinche", value=(servicio.get('despinche', 'No') == 'Sí'), key=f"edit_despinche_{id_servicio_editar}")
                edit_regrabacion = st.checkbox("Regrabación", value=(servicio.get('regrabacion', 'No') == 'Sí'), key=f"edit_regrabacion_{id_servicio_editar}")
                edit_torqueo = st.checkbox("Torqueo", value=(servicio.get('torqueo', 'No') == 'Sí'), key=f"edit_torqueo_{id_servicio_editar}")

            # Código FVU (desde clasificacion_fvu)
            comentario_actual = servicio.get('comentario_fvu', '') if pd.notna(servicio.get('comentario_fvu')) else ''
            try:
                df_fvu = cargar_clasificacion_fvu()
            except Exception as error:
                st.error(f"No se pudo leer la clasificación FVU en Supabase: {error}")
                df_fvu = pd.DataFrame()
            nuevo_comentario = selector_fvu(df_fvu, f"edit_comentario_fvu_{id_servicio_editar}",
                                            codigo_actual=comentario_actual, permitir_vacio=True)

            col_btn1, col_btn2 = st.columns(2)

            with col_btn1:
                if st.button("💾 Guardar Cambios", key="guardar_servicio", type="primary"):
                    # Actualizar los campos editables
                    # UPDATE solo de este servicio (antes se reescribían todos los servicios)
                    try:
                        actualizar_fila(SHEET_SERVICIOS, id_servicio_editar, {
                        'fecha': formatear_fecha_como(fecha_actual, nueva_fecha),
                        'kilometraje': nuevo_km,
                        'profundidad_1': nueva_prof1,
                        'profundidad_2': nueva_prof2,
                        'profundidad_3': nueva_prof3,
                        'balanceo': 'Sí' if edit_balanceo else 'No',
                        'reparacion': 'Sí' if edit_reparacion else 'No',
                        'despinche': 'Sí' if edit_despinche else 'No',
                        'regrabacion': 'Sí' if edit_regrabacion else 'No',
                        'torqueo': 'Sí' if edit_torqueo else 'No',
                        'comentario_fvu': nuevo_comentario,
                    })
                    except Exception as e:
                        st.error(f"❌ No se pudo actualizar el servicio: {e}")
                        st.stop()

                    # Recalcular costos si cambió el kilometraje
                    id_llanta_servicio = servicio.get('id_llanta')
                    if id_llanta_servicio:
                        actualizar_costos_km_llanta(id_llanta_servicio)

                    avisar_y_recargar('ed_servicio', "✅ Servicio actualizado con éxito",
                                      limpiar=[clave_resultado('ed_srv')])

            with col_btn2:
                if st.button("🗑️ Eliminar Servicio", key="eliminar_servicio"):
                    try:
                        eliminar_fila(SHEET_SERVICIOS, id_servicio_editar)
                    except Exception as e:
                        st.error(f"❌ No se pudo eliminar el servicio: {e}")
                        st.stop()
                    avisar_y_recargar('ed_servicio', "✅ Servicio eliminado con éxito",
                                      limpiar=[clave_resultado('ed_srv')])

            # Mostrar información de referencia
            st.divider()
            st.caption(f"ID Llanta: {servicio.get('id_llanta', 'N/A')} | Placa: {servicio.get('placa_vehiculo', 'N/A')} | Posición original: {servicio.get('posicion', 'N/A')} | Vida: {servicio.get('vida', 'N/A')}")
        elif buscados is not None:
            st.info("No hay servicios con estos filtros")

    if tab_rot:
        editar_rotaciones()

    if tab_alin:
        editar_alineaciones()
    
    if tab4:
        st.subheader("Gestión de Clientes")
        mostrar_aviso('ed_cliente')
        
        df_clientes = leer_hoja(SHEET_CLIENTES)

        if st.session_state.get('nivel') != 1:
            st.warning("⚠️ Solo el Administrador puede editar clientes")
        elif not df_clientes.empty:
            nit_editar = st.selectbox("Seleccionar Cliente", df_clientes['nit'].values, key="select_cliente_editar")
            
            cliente = df_clientes[df_clientes['nit'] == nit_editar].iloc[0]

            st.info(f"**Cliente seleccionado:** NIT: {nit_editar} | Nombre: {cliente.get('nombre_cliente', 'N/A')}")

            nuevo_nombre = st.text_input("Nombre Cliente", value=cliente['nombre_cliente'], key=f"edit_nombre_cliente_{nit_editar}")
            
            if st.button("💾 Guardar Cambios", key="guardar_cliente"):
                df_clientes.loc[df_clientes['nit'] == nit_editar, 'nombre_cliente'] = nuevo_nombre
                escribir_hoja(SHEET_CLIENTES, df_clientes)
                avisar_y_recargar('ed_cliente', "✅ Cliente actualizado con éxito")
            
            if st.button("🗑️ Eliminar Cliente", key="eliminar_cliente"):
                df_clientes = df_clientes[df_clientes['nit'] != nit_editar]
                escribir_hoja(SHEET_CLIENTES, df_clientes)
                avisar_y_recargar('ed_cliente', "✅ Cliente eliminado con éxito")
        else:
            st.info("No hay clientes registrados")

    if tab5:
        st.subheader("Gestión de Movimientos")
        mostrar_aviso('ed_movimiento')
        cliente_filtro = selector_cliente("ed_filtro_cliente_mov")
        st.caption("Las rotaciones se editan en la pestaña 🔄 Rotaciones, que actualiza el servicio y el movimiento juntos.")

        filtros = filtros_placa_llanta("ed_mov", nits_consulta(cliente_filtro), dias_defecto=365)
        buscados = boton_buscar("ed_mov", filtros)
        if buscados is not None and not buscados['placa'] and not buscados['llanta']:
            st.warning("Elige una placa o escribe un ID de llanta y pulsa **Buscar**.")
            buscados = None

        def consulta_movimientos():
            nits_b = list(buscados['nits'])
            if buscados['llanta']:
                df_ll = llantas_de_clientes(nits_b, contiene={'id_llanta': buscados['llanta']})
                ids = df_ll['id_llanta'].astype(str).tolist() if not df_ll.empty else []
                if not ids:
                    return pd.DataFrame()
                eq = {'placa_vehiculo': buscados['placa']} if buscados['placa'] else None
                df = leer_filtrado(SHEET_MOVIMIENTOS, eq=eq, in_=('id_llanta', ids))
            else:
                df = leer_filtrado(SHEET_MOVIMIENTOS, eq={'placa_vehiculo': buscados['placa']})
                if not df.empty:
                    permitidas = llantas_de_clientes(nits_b, in_=('id_llanta', df['id_llanta'].astype(str).unique().tolist()))
                    df = df[df['id_llanta'].astype(str).isin(set(permitidas['id_llanta'].astype(str)) if not permitidas.empty else set())]
            if df.empty:
                return df
            df = df[df['tipo'] != 'rotacion']
            # La vista no tiene fecha_dt: el rango de fechas se aplica aquí
            if buscados['desde'] or buscados['hasta']:
                fechas = df['fecha'].apply(parsear_fecha)
                dentro = pd.Series(True, index=df.index)
                if buscados['desde']:
                    dentro &= fechas.apply(lambda f: f is not None and f >= buscados['desde'])
                if buscados['hasta']:
                    dentro &= fechas.apply(lambda f: f is not None and f <= buscados['hasta'])
                df = df[dentro]
            return df.sort_values('id_movimiento', ascending=False)

        df_movimientos = None if buscados is None else resultado_busqueda("ed_mov", consulta_movimientos)

        if df_movimientos is not None:
            if not df_movimientos.empty:
                id_mov_editar = st.selectbox(
                    "Seleccionar Movimiento",
                    options=df_movimientos['id_movimiento'].values,
                    format_func=lambda x: f"ID {x} - Llanta {df_movimientos[df_movimientos['id_movimiento']==x]['id_llanta'].values[0]} - {df_movimientos[df_movimientos['id_movimiento']==x]['tipo'].values[0]} ({df_movimientos[df_movimientos['id_movimiento']==x]['fecha'].values[0]})",
                    key="select_movimiento_editar"
                )

                movimiento = df_movimientos[df_movimientos['id_movimiento'] == id_mov_editar].iloc[0]

                st.info(f"**Movimiento seleccionado:** {id_mov_editar} | Llanta: {movimiento.get('id_llanta', 'N/A')} | Tipo: {movimiento.get('tipo', 'N/A')} | Placa: {movimiento.get('placa_vehiculo', 'N/A')} | Fecha: {movimiento.get('fecha', 'N/A')}")

                col1, col2, col3 = st.columns(3)

                with col1:
                    # Tipo de movimiento
                    tipos_mov = ['montaje', 'desmontaje', 'aprobacion_reencauche', 'rechazo_reencauche', 'otro']
                    tipo_actual = movimiento.get('tipo', 'otro')
                    tipo_idx = tipos_mov.index(tipo_actual) if tipo_actual in tipos_mov else tipos_mov.index('otro')
                    nuevo_tipo = st.selectbox("Tipo", options=tipos_mov, index=tipo_idx, key=f"edit_tipo_mov_{id_mov_editar}")

                    # Vida
                    vida_mov = int(movimiento.get('vida', 1)) if pd.notna(movimiento.get('vida')) else 1
                    vida_mov = max(1, vida_mov)  # Asegurar que sea al menos 1
                    # Limpiar session_state si tiene valor inválido
                    vida_key = f"edit_vida_mov_{id_mov_editar}"
                    if vida_key in st.session_state and st.session_state[vida_key] < 1:
                        del st.session_state[vida_key]
                    nueva_vida = st.number_input("Vida", min_value=1, max_value=4, value=vida_mov, key=vida_key)

                with col2:
                    # Placa vehículo
                    placa_mov = movimiento.get('placa_vehiculo', '') if pd.notna(movimiento.get('placa_vehiculo')) else ''
                    nueva_placa = st.text_input("Placa Vehículo", value=placa_mov, key=f"edit_placa_mov_{id_mov_editar}")

                    # Posición
                    pos_mov = movimiento.get('posicion', '') if pd.notna(movimiento.get('posicion')) else ''
                    nueva_posicion = st.text_input("Posición", value=pos_mov, key=f"edit_pos_mov_{id_mov_editar}")

                with col3:
                    # Kilometraje
                    km_mov = int(movimiento.get('kilometraje', 0)) if pd.notna(movimiento.get('kilometraje')) else 0
                    nuevo_km = st.number_input("Kilometraje", min_value=0, value=km_mov, key=f"edit_km_mov_{id_mov_editar}")

                    # Nueva disponibilidad
                    disp_mov = movimiento.get('nueva_disponibilidad', '') if pd.notna(movimiento.get('nueva_disponibilidad')) else ''
                    nueva_disp = st.text_input("Nueva Disponibilidad", value=disp_mov, key=f"edit_disp_mov_{id_mov_editar}")

                # Datos de reencauche (solo aprobaciones), desde catalogo_reencauche
                marca_reenc = movimiento.get('marca_reencauche', '') if pd.notna(movimiento.get('marca_reencauche')) else ''
                ref_reenc = movimiento.get('ref_reencauche', '') if pd.notna(movimiento.get('ref_reencauche')) else ''
                precio_reenc = float(movimiento.get('precio_reencauche', 0)) if pd.notna(movimiento.get('precio_reencauche')) else 0.0
                nueva_marca_reenc, nueva_ref_reenc, nuevo_precio_reenc = marca_reenc, ref_reenc, precio_reenc
                if nuevo_tipo == 'aprobacion_reencauche':
                    st.write("**Datos de Reencauche:**")
                    try:
                        df_cat_reenc = cargar_catalogo_reencauche()
                    except Exception as error:
                        st.error(f"No se pudo leer el catálogo de reencauches en Supabase: {error}")
                        df_cat_reenc = pd.DataFrame()
                    # Preseleccionar la opción del catálogo con la misma marca y referencia
                    id_actual = None
                    if not df_cat_reenc.empty and marca_reenc:
                        igual = df_cat_reenc[(df_cat_reenc['marca'].str.casefold() == str(marca_reenc).strip().casefold()) &
                                             (df_cat_reenc['referencia'].str.casefold() == str(ref_reenc).strip().casefold())]
                        id_actual = igual.iloc[0]['id'] if not igual.empty else None
                    st.caption(f"Actual: {marca_reenc or 'sin marca'} - {ref_reenc or 'sin referencia'}")
                    sel = selector_reencauche(df_cat_reenc, f"edit_reenc_mov_{id_mov_editar}", id_actual=id_actual,
                                              columnas=st.columns(4))
                    if sel is not None:
                        nueva_marca_reenc, nueva_ref_reenc = sel['marca'], sel['referencia']
                    nuevo_precio_reenc = st.number_input("Precio Reencauche", min_value=0.0, value=precio_reenc,
                                                         key=f"edit_precio_reenc_{id_mov_editar}")

                # Código FVU (solo desmontajes a FVU), desde clasificacion_fvu
                fvu_actual = movimiento.get('comentario_fvu', '') if pd.notna(movimiento.get('comentario_fvu', '')) else ''
                nuevo_fvu = fvu_actual
                if nuevo_tipo == 'desmontaje' and str(nueva_disp).strip().upper() == 'FVU':
                    try:
                        df_fvu = cargar_clasificacion_fvu()
                    except Exception as error:
                        st.error(f"No se pudo leer la clasificación FVU en Supabase: {error}")
                        df_fvu = pd.DataFrame()
                    nuevo_fvu = selector_fvu(df_fvu, f"edit_fvu_mov_{id_mov_editar}", codigo_actual=fvu_actual,
                                             permitir_vacio=True)

                # Observaciones
                obs_mov = movimiento.get('observaciones', '') if pd.notna(movimiento.get('observaciones')) else ''
                nuevas_obs = st.text_area("Observaciones", value=obs_mov, key=f"edit_obs_mov_{id_mov_editar}")

                col_btn1, col_btn2 = st.columns(2)

                with col_btn1:
                    if st.button("💾 Guardar Cambios", key="guardar_movimiento", type="primary"):
                        # UPDATE solo de este movimiento (fila de servicios). Antes se
                        # reescribían todos los movimientos y se borraban los que la
                        # vista no muestra (p. ej. aprobaciones de reencauche).
                        try:
                            actualizar_fila(SHEET_SERVICIOS, id_mov_editar, {
                            'tipo_servicio': nuevo_tipo,
                            'vida': nueva_vida,
                            'placa_vehiculo': nueva_placa,
                            'posicion': nueva_posicion,
                            'kilometraje': nuevo_km,
                            'nueva_disponibilidad': nueva_disp,
                            'marca_reencauche': nueva_marca_reenc,
                            'ref_reencauche': nueva_ref_reenc,
                            'precio_reencauche': nuevo_precio_reenc,
                            'observaciones': nuevas_obs,
                            **({'comentario_fvu': nuevo_fvu} if nuevo_fvu != fvu_actual else {}),
                        })
                        except Exception as e:
                            st.error(f"❌ No se pudo actualizar el movimiento: {e}")
                            st.stop()
                        avisar_y_recargar('ed_movimiento', "✅ Movimiento actualizado con éxito",
                                          limpiar=[clave_resultado('ed_mov')])

                with col_btn2:
                    if st.button("🗑️ Eliminar Movimiento", key="eliminar_movimiento"):
                        try:
                            eliminar_fila(SHEET_MOVIMIENTOS, id_mov_editar)
                        except Exception as e:
                            st.error(f"❌ No se pudo eliminar el movimiento: {e}")
                            st.stop()
                        avisar_y_recargar('ed_movimiento', "✅ Movimiento eliminado con éxito",
                                          limpiar=[clave_resultado('ed_mov')])

                # Mostrar información de referencia
                st.divider()
                st.caption(f"ID Llanta: {movimiento.get('id_llanta', 'N/A')} | Fecha: {movimiento.get('fecha', 'N/A')} | Usuario: {movimiento.get('usuario', 'N/A')}")
            else:
                st.info("No hay movimientos con estos filtros")

# ============= FUNCIÓN: LLANTAS DISPONIBLES =============
DISPONIBILIDADES_LLANTA = ['llanta_nueva', 'al_piso', 'recambio', 'reencauche', 'FVU']
# Por encima de este número de llantas no se consulta el último servicio de cada una
LIMITE_ULTIMO_SERVICIO = 1500

def consultar_inventario_llantas(f):
    """
    Llantas que cumplen los filtros de Estado de llantas (filtrado en el servidor),
    con el km y la fecha de su último servicio. Retorna (DataFrame, con_ultimo_servicio).
    """
    nits = list(f['nits'])
    if not nits:
        return pd.DataFrame(), True
    eq = {}
    if f.get('disp'):
        eq['disponibilidad'] = f['disp']
    if f.get('placa'):
        eq['placa_actual'] = f['placa']
    in_ = None
    if f.get('frente') and not f.get('placa'):
        placas_frente = placas_de_clientes(nits, frente=f['frente'])
        if not placas_frente:
            return pd.DataFrame(), True
        in_ = ('placa_actual', placas_frente)
    contiene = {'id_llanta': f['llanta']} if f.get('llanta') else None
    df = llantas_de_clientes(nits, '*', eq=eq, contiene=contiene, in_=in_)
    if df.empty:
        return df, True
    df = df.sort_values('id_llanta')

    ids = df['id_llanta'].astype(str).tolist()
    if len(ids) > LIMITE_ULTIMO_SERVICIO:
        return df, False
    srv = leer_filtrado(SHEET_SERVICIOS, 'id_servicio,id_llanta,kilometraje,fecha,fecha_dt,timestamp',
                        in_=('id_llanta', ids))
    if not srv.empty:
        ultimo = (srv.sort_values(['fecha_dt', 'timestamp', 'id_servicio'], na_position='first')
                     .groupby('id_llanta').last().reset_index()
                     .rename(columns={'kilometraje': 'ultimo_km', 'fecha': 'fecha_ultimo_servicio'}))
        df = df.merge(ultimo[['id_llanta', 'ultimo_km', 'fecha_ultimo_servicio']], on='id_llanta', how='left')
    return df, True

def ver_llantas_disponibles():
    """Función para ver todas las llantas y su disponibilidad"""
    
    st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/megallanta-logo.png", width=200)
    st.header("🔍 Estado de Llantas")
    
    clientes_acceso = obtener_clientes_accesibles()
    if not clientes_acceso:
        st.info("No tienes clientes asignados")
        return

    tab1, tab2, tab3, tab4 = pestanas(["📋 Ver Todas", "✅ Aprobar Reencauches", "💰 Análisis de Costos", "💲 Precios y Bandas"], key="sec_estado_llantas")

    if tab1:
        st.subheader("Inventario de Llantas")

        # --- FILTROS (no se consulta nada hasta pulsar Buscar) ---
        col_f1, col_f2, col_f3 = st.columns(3)
        with col_f1:
            nit_filtro = selector_cliente("estado_filtro_cliente", label="Cliente")
        nits_estado = nits_consulta(nit_filtro)
        with col_f2:
            if nit_filtro is not None:
                df_veh_cli = filtrar_por_clientes(leer_hoja(SHEET_VEHICULOS), 'nit_cliente', [nit_filtro])
                frentes = sorted(df_veh_cli['frente'].dropna().astype(str).unique()) if not df_veh_cli.empty and 'frente' in df_veh_cli.columns else []
            else:
                frentes = []
            filtro_frente = st.selectbox("Frente", options=['Todos'] + frentes, key="estado_filtro_frente",
                                         help="Elige primero un cliente para ver sus frentes")
        with col_f3:
            filtro_disp = st.selectbox("Disponibilidad", options=['Todas'] + DISPONIBILIDADES_LLANTA, key="estado_filtro_disp")
        col_f4, col_f5 = st.columns(2)
        with col_f4:
            filtro_placa = st.selectbox("🚛 Placa", options=['Todas'] + placas_de_clientes(nits_estado), key="estado_filtro_placa")
        with col_f5:
            filtro_id = st.text_input("⚙️ ID Llanta (o parte del ID)", key="estado_filtro_id").strip()

        buscados = boton_buscar("estado_ver", {
            'nits': tuple(nits_estado), 'frente': None if filtro_frente == 'Todos' else filtro_frente,
            'disp': None if filtro_disp == 'Todas' else filtro_disp,
            'placa': None if filtro_placa == 'Todas' else filtro_placa, 'llanta': filtro_id or None})

        if buscados is not None:
            df_filtrado, con_ultimo = resultado_busqueda("estado_ver", lambda: consultar_inventario_llantas(buscados))

            columnas_mostrar = ['id_llanta', 'marca_llanta', 'referencia', 'dimension', 'disponibilidad',
                               'placa_actual', 'posicion_actual', 'vida_actual',
                               'ultimo_km', 'fecha_ultimo_servicio', 'kilometros_totales',
                               'precio_vida1', 'precio_vida2', 'precio_vida3', 'precio_vida4',
                               'costo_km_vida1', 'costo_km_vida2', 'costo_km_vida3', 'costo_km_vida4']
            if df_filtrado.empty:
                st.info("No hay llantas con estos filtros")
            else:
                columnas_disponibles = [col for col in columnas_mostrar if col in df_filtrado.columns]
                st.dataframe(df_filtrado[columnas_disponibles], use_container_width=True, hide_index=True)
                st.caption(f"Total llantas: {len(df_filtrado):,}")
                if not con_ultimo:
                    st.caption(f"ℹ️ Con más de {LIMITE_ULTIMO_SERVICIO:,} llantas no se muestra el último servicio "
                               "(km y fecha). Filtra por frente, disponibilidad o placa para verlo.")

    if tab2:
        st.subheader("✅ Aprobar Reencauches")
        mostrar_aviso('aprob_reencauche')

        if st.session_state.get('nivel', 99) not in (1, 2):
            st.warning("⚠️ Solo el administrador y el supervisor pueden aprobar reencauches")
        else:
            # Solo las llantas pendientes de aprobación (filtrado en el servidor)
            llantas_reencauche = leer_filtrado(SHEET_LLANTAS, eq={'disponibilidad': 'reencauche',
                                                                  'estado_reencauche': 'condicionada_planta'})
            llantas_reencauche = filtrar_por_clientes(llantas_reencauche, 'nit_cliente', clientes_acceso)

            if not llantas_reencauche.empty:
                st.info(f"📋 **{len(llantas_reencauche)} llantas** pendientes de aprobación de planta de reencauche")

                # Formulario de datos del reencauche (desde catalogo_reencauche)
                st.write("### Datos del Reencauche")
                try:
                    df_cat_reenc = cargar_catalogo_reencauche()
                except Exception as error:
                    st.error(f"No se pudo leer el catálogo de reencauches en Supabase: {error}")
                    df_cat_reenc = pd.DataFrame()
                reenc_sel = selector_reencauche(df_cat_reenc, "aprob_reenc", columnas=st.columns(4))
                marca_reencauche = reenc_sel["marca"] if reenc_sel is not None else ''
                referencia_reencauche = reenc_sel["referencia"] if reenc_sel is not None else ''
                precio_reencauche = st.number_input("💰 Precio Reencauche", min_value=0.0, value=0.0, step=10000.0)

                st.divider()
                st.write("### Seleccionar Llantas a Aprobar")
                st.caption("Marca las llantas que deseas aprobar con los datos ingresados arriba")

                # Inicializar estado de selección si no existe
                if 'llantas_seleccionadas' not in st.session_state:
                    st.session_state.llantas_seleccionadas = []

                # Mostrar tabla con checkboxes
                llantas_seleccionadas = []
                for idx, row in llantas_reencauche.iterrows():
                    id_llanta = row['id_llanta']
                    marca_original = row.get('marca_llanta', 'N/A')
                    referencia_original = row.get('referencia', 'N/A')
                    dimension = row.get('dimension', 'N/A')
                    vida_val = row.get('vida_actual', row.get('vida', 1))
                    vida_actual = int(vida_val) if pd.notna(vida_val) else 1
                    vida_nueva = vida_actual + 1

                    col_check, col_info, col_vida = st.columns([0.5, 3, 1])

                    with col_check:
                        seleccionada = st.checkbox("", key=f"sel_{id_llanta}", label_visibility="collapsed")
                        if seleccionada:
                            llantas_seleccionadas.append(id_llanta)

                    with col_info:
                        st.write(f"**ID {id_llanta}** - {marca_original} {referencia_original} ({dimension})")

                    with col_vida:
                        st.write(f"Vida {vida_actual} → **{vida_nueva}**")

                st.divider()

                # Botón de aprobación múltiple
                col_btn1, col_btn2 = st.columns([1, 3])
                with col_btn1:
                    aprobar_btn = st.button("✅ Aprobar Seleccionadas", type="primary", disabled=len(llantas_seleccionadas) == 0)

                with col_btn2:
                    if len(llantas_seleccionadas) > 0:
                        st.write(f"Se aprobarán **{len(llantas_seleccionadas)}** llantas")

                if aprobar_btn:
                    if reenc_sel is None:
                        st.error("⚠️ Debes elegir el reencauche del catálogo")
                    elif precio_reencauche <= 0:
                        st.error("⚠️ Debes ingresar el precio del reencauche")
                    elif len(llantas_seleccionadas) == 0:
                        st.error("⚠️ Debes seleccionar al menos una llanta")
                    else:
                        aprobadas = 0
                        texto_reenc = texto_reencauche(reenc_sel)

                        for id_llanta in llantas_seleccionadas:
                            llanta_row = llantas_reencauche[llantas_reencauche['id_llanta'] == id_llanta].iloc[0]
                            # Usar vida_actual o vida según la columna disponible
                            vida_col = 'vida_actual' if 'vida_actual' in llanta_row.index else 'vida'
                            vida_actual = int(llanta_row[vida_col]) if pd.notna(llanta_row.get(vida_col)) else 1
                            vida_nueva = vida_actual + 1

                            cambios = {
                                'vida_actual': vida_nueva,
                                'estado_reencauche': 'aprobado',
                                'disponibilidad': 'recambio',
                                'fecha_modificacion': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            }
                            # Reencauche de la vida nueva: id del catálogo + texto
                            # "marca, referencia, dimensión, rin" (vida 2 → reencauche1, ...)
                            if 2 <= vida_nueva <= 4:
                                n = vida_nueva - 1
                                cambios[f'reencauche{n}'] = texto_reenc
                                cambios[f'id_reencauche{n}'] = valor_nativo(reenc_sel['id'])
                                cambios[f'precio_vida{vida_nueva}'] = precio_reencauche

                            # Guardar SOLO esta llanta
                            try:
                                actualizar_fila(SHEET_LLANTAS, id_llanta, cambios)
                            except Exception as e:
                                st.error(f"❌ No se pudo aprobar la llanta {id_llanta}: {e}")
                                st.stop()

                            # Crear movimiento de aprobación de reencauche
                            crear_movimiento(
                                id_llanta=id_llanta,
                                tipo='aprobacion_reencauche',
                                vida=vida_nueva,
                                marca_reencauche=marca_reencauche,
                                ref_reencauche=referencia_reencauche,
                                precio_reencauche=precio_reencauche,
                                nit_cliente=llanta_row.get('nit_cliente', '')
                            )
                            aprobadas += 1

                        avisar_y_recargar('aprob_reencauche', f"✅ {aprobadas} llantas aprobadas - Reencauche: {texto_reencauche(reenc_sel)}, Precio: ${precio_reencauche:,.0f}")

                # Rechazo: la planta no aprueba el reencauche y la llanta pasa a FVU
                # (con su clasificación, igual que un desmontaje a FVU)
                with st.expander("❌ Rechazar seleccionadas (la planta no aprueba el reencauche → FVU)"):
                    st.caption("Las llantas marcadas arriba quedan en **FVU** (fin de vida útil) con la "
                               "clasificación elegida. No se suma vida ni se registra precio de reencauche.")
                    try:
                        df_fvu_rech = cargar_clasificacion_fvu()
                    except Exception as error:
                        st.error(f"No se pudo leer la clasificación FVU en Supabase: {error}")
                        df_fvu_rech = pd.DataFrame()
                    codigo_rechazo = selector_fvu(df_fvu_rech, "rech_reenc_fvu")
                    obs_rechazo = st.text_input("📝 Observaciones (opcional)", key="rech_reenc_obs",
                                                placeholder="Ej: carcasa con separación de capas")
                    confirmar_rechazo = st.checkbox(
                        f"Confirmo que la planta rechazó {len(llantas_seleccionadas)} llanta(s) y pasan a FVU",
                        key="rech_reenc_confirmar")
                    rechazar_btn = st.button("❌ Rechazar y enviar a FVU", key="rech_reenc_btn",
                                             disabled=len(llantas_seleccionadas) == 0)

                if rechazar_btn:
                    if not codigo_rechazo:
                        st.error("⚠️ Debes elegir la clasificación del FVU")
                    elif not confirmar_rechazo:
                        st.error("⚠️ Marca la confirmación del rechazo")
                    else:
                        rechazadas = []
                        for id_llanta in llantas_seleccionadas:
                            try:
                                llamar_funcion('sill_rechazar_reencauche', {
                                    'p_id_llanta': str(id_llanta),
                                    'p_codigo_fvu': str(codigo_rechazo),
                                    'p_observaciones': obs_rechazo.strip(),
                                    'p_usuario': st.session_state.get('usuario', 'sistema'),
                                    'p_fecha': datetime.now().date().isoformat(),
                                })
                                rechazadas.append(str(id_llanta))
                            except ErrorOperacion as e:
                                st.error(f"❌ No se pudo rechazar la llanta {id_llanta}: {e}")
                                if rechazadas:
                                    st.warning(f"Sí quedaron en FVU: {', '.join(rechazadas)}")
                                st.stop()
                        avisar_y_recargar('aprob_reencauche',
                                          f"❌ {len(rechazadas)} llanta(s) rechazada(s) en planta y enviada(s) a FVU "
                                          f"(código {codigo_rechazo}): {', '.join(rechazadas)}",
                                          limpiar=['rech_reenc_obs', 'rech_reenc_confirmar']
                                                  + [f"sel_{i}" for i in rechazadas])
            else:
                st.info("✨ No hay llantas pendientes de aprobación de reencauche")
    
    if tab3:
        st.subheader("💰 Análisis de Costos por Kilómetro")
        mostrar_aviso('costos')
        
        # Buscar la llanta por su ID (o parte del ID) dentro de los clientes accesibles
        texto_costos = st.text_input("⚙️ ID Llanta (o parte del ID)", key="costos_id_llanta").strip()
        buscados = boton_buscar("costos", {'llanta': texto_costos})
        if buscados is None:
            st.stop()
        if not buscados['llanta']:
            st.warning("Escribe un ID de llanta y pulsa **Buscar**.")
            st.stop()
        df_costos = resultado_busqueda("costos", lambda: llantas_de_clientes(
            [str(c).strip() for c in clientes_acceso], '*', contiene={'id_llanta': buscados['llanta']}))
        if df_costos.empty:
            st.info("No se encontró ninguna llanta con ese ID")
            st.stop()

        id_llanta_analisis = st.selectbox(
            "Seleccionar Llanta",
            options=df_costos['id_llanta'].values,
            format_func=lambda x: f"ID {x} - {df_costos[df_costos['id_llanta']==x]['marca_llanta'].values[0]}"
        )

        llanta_sel = df_costos[df_costos['id_llanta'] == id_llanta_analisis].iloc[0]
        vida_val = llanta_sel.get('vida_actual', llanta_sel.get('vida', 1))
        vida_actual = int(vida_val) if pd.notna(vida_val) else 1

        st.write(f"**Llanta ID {id_llanta_analisis}** - Vida Actual: {vida_actual}")
        
        # Botón para recalcular costos
        if st.button("🔄 Recalcular Costos/km", type="secondary"):
            if actualizar_costos_km_llanta(id_llanta_analisis):
                avisar_y_recargar('costos', "✅ Costos recalculados exitosamente",
                                  limpiar=[clave_resultado('costos')])
            else:
                st.error("❌ Error al recalcular costos")
        
        st.divider()
        
        # Mostrar costos por vida (valores guardados en CSV)
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Precio Vida 1", f"${llanta_sel.get('precio_vida1', 0):,.0f}")
            costo_v1 = llanta_sel.get('costo_km_vida1', None)
            if costo_v1 and not pd.isna(costo_v1):
                st.metric("Costo/km Vida 1", f"${float(costo_v1):,.2f}")
            else:
                st.info("Sin datos suficientes")
        
        with col2:
            st.metric("Precio Vida 2", f"${llanta_sel.get('precio_vida2', 0):,.0f}")
            costo_v2 = llanta_sel.get('costo_km_vida2', None)
            if costo_v2 and not pd.isna(costo_v2):
                st.metric("Costo/km Vida 2", f"${float(costo_v2):,.2f}")
            else:
                st.info("Sin datos suficientes")
        
        with col3:
            st.metric("Precio Vida 3", f"${llanta_sel.get('precio_vida3', 0):,.0f}")
            costo_v3 = llanta_sel.get('costo_km_vida3', None)
            if costo_v3 and not pd.isna(costo_v3):
                st.metric("Costo/km Vida 3", f"${float(costo_v3):,.2f}")
            else:
                st.info("Sin datos suficientes")
        
        with col4:
            st.metric("Precio Vida 4", f"${llanta_sel.get('precio_vida4', 0):,.0f}")
            costo_v4 = llanta_sel.get('costo_km_vida4', None)
            if costo_v4 and not pd.isna(costo_v4):
                st.metric("Costo/km Vida 4", f"${float(costo_v4):,.2f}")
            else:
                st.info("Sin datos suficientes")
        
        st.divider()

        # Costo acumulado
        costo_acumulado = calcular_costo_km_acumulado(id_llanta_analisis)
        if costo_acumulado:
            st.success(f"**Costo/km Acumulado Total:** ${costo_acumulado:,.2f}")
        else:
            st.info("No hay suficientes datos de servicios para calcular el costo/km acumulado")

    if tab4:
        st.subheader("💲 Asignación de Precios y Bandas de Reencauche")
        mostrar_aviso('precios')

        if st.session_state.get('nivel', 99) not in (1, 2):
            st.warning("⚠️ Solo el administrador y el supervisor pueden asignar precios")
        else:
            cols_precio_vida = ['precio_vida1', 'precio_vida2', 'precio_vida3', 'precio_vida4']

            # ---------- ASIGNACIÓN MASIVA ----------
            st.write("### Asignación masiva")
            st.caption("Filtra las llantas, marca las que quieras y aplica el mismo precio, la misma banda de reencauche o ambos a todas.")

            df_clientes_p = filtrar_por_clientes(leer_hoja(SHEET_CLIENTES), 'nit', clientes_acceso)
            nombres_clientes = dict(zip(df_clientes_p['nit'], df_clientes_p['nombre_cliente'])) if not df_clientes_p.empty else {}

            def opciones_de(df, col):
                return ['Todas'] + sorted(df[col].dropna().astype(str).unique()) if col in df.columns else ['Todas']

            # Primero se elige el cliente y se pulsa Buscar; los demás filtros
            # se aplican sobre las llantas de ese cliente ya consultadas
            filtro_cliente_p = st.selectbox("Cliente", options=list(nombres_clientes.keys()),
                                            format_func=lambda x: nombres_clientes.get(x, x), key="precio_filtro_cliente")
            buscados_p = boton_buscar("precios", {'nit': filtro_cliente_p})
            if buscados_p is None or not buscados_p['nit']:
                st.stop()
            df_llantas = resultado_busqueda("precios", lambda: leer_filtrado(
                SHEET_LLANTAS, 'id_llanta,nit_cliente,marca_llanta,referencia,dimension,vida_actual,disponibilidad,'
                'reencauche1,reencauche2,reencauche3,' + ','.join(cols_precio_vida),
                eq={'nit_cliente': str(buscados_p['nit'])}))
            st.caption(f"{len(df_llantas):,} llantas de {nombres_clientes.get(buscados_p['nit'], buscados_p['nit'])}")

            col_f1, col_f2, col_f3 = st.columns(3)
            with col_f1:
                df_masivo = df_llantas
                filtro_marca_p = st.selectbox("Marca", options=opciones_de(df_masivo, 'marca_llanta'), key="precio_filtro_marca")
            if filtro_marca_p != 'Todas':
                df_masivo = df_masivo[df_masivo['marca_llanta'].astype(str) == filtro_marca_p]
            with col_f2:
                filtro_ref_p = st.selectbox("Referencia", options=opciones_de(df_masivo, 'referencia'), key="precio_filtro_ref")
                if filtro_ref_p != 'Todas':
                    df_masivo = df_masivo[df_masivo['referencia'].astype(str) == filtro_ref_p]
                filtro_dim_p = st.selectbox("Dimensión", options=opciones_de(df_masivo, 'dimension'), key="precio_filtro_dim")
                if filtro_dim_p != 'Todas':
                    df_masivo = df_masivo[df_masivo['dimension'].astype(str) == filtro_dim_p]
            with col_f3:
                filtro_vida_p = st.selectbox("Vida actual", options=opciones_de(df_masivo, 'vida_actual'), key="precio_filtro_vida")
                if filtro_vida_p != 'Todas':
                    df_masivo = df_masivo[df_masivo['vida_actual'].astype(str) == filtro_vida_p]
                filtro_disp_p = st.selectbox("Disponibilidad", options=opciones_de(df_masivo, 'disponibilidad'), key="precio_filtro_disp")
                if filtro_disp_p != 'Todas':
                    df_masivo = df_masivo[df_masivo['disponibilidad'].astype(str) == filtro_disp_p]

            que_asignar = st.radio("¿Qué asignar?", ["💰 Precio", "♻️ Banda de reencauche", "💰 Precio y ♻️ banda"],
                                   horizontal=True, key="masivo_que_asignar")
            con_precio = "Precio" in que_asignar
            con_banda = "banda" in que_asignar.lower()

            col_p1, col_p2 = st.columns(2)
            with col_p1:
                vida_precio = st.selectbox("Vida a la que aplica", options=[2, 3, 4] if con_banda else [1, 2, 3, 4],
                                           format_func=lambda v: f"Vida {v}", key=f"precio_masivo_vida_{con_banda}")
            precio_masivo = 0.0
            with col_p2:
                if con_precio:
                    precio_masivo = st.number_input("💰 Precio", min_value=0.0, value=0.0, step=10000.0, key="precio_masivo_valor")
            banda_sel = None
            if con_banda:
                st.caption(f"Banda (reencauche) de la vida {vida_precio}, desde el catálogo de reencauches. "
                           f"Solo se asigna a llantas que ya están en vida {vida_precio} o más.")
                try:
                    df_cat_banda = cargar_catalogo_reencauche()
                except Exception as error:
                    st.error(f"No se pudo leer el catálogo de reencauches en Supabase: {error}")
                    df_cat_banda = pd.DataFrame()
                banda_sel = selector_reencauche(df_cat_banda, "banda_masiva", columnas=st.columns(4))

            if df_masivo.empty:
                st.info("No hay llantas que cumplan los filtros")
            else:
                # La clave depende de los filtros para que la selección se reinicie al cambiarlos
                clave_filtros = f"{filtro_cliente_p}_{filtro_marca_p}_{filtro_ref_p}_{filtro_dim_p}_{filtro_vida_p}_{filtro_disp_p}"
                seleccionar_todas = st.checkbox(f"Seleccionar las {len(df_masivo)} llantas filtradas", key=f"precio_sel_todas_{clave_filtros}")

                col_precio_sel = f'precio_vida{vida_precio}'
                col_banda_sel = f'reencauche{vida_precio - 1}'
                cols_vista = [c for c in ['id_llanta', 'marca_llanta', 'referencia', 'dimension', 'vida_actual']
                              + ([col_precio_sel] if con_precio else []) + ([col_banda_sel] if con_banda else [])
                              if c in df_masivo.columns]
                df_vista = df_masivo[cols_vista].copy()
                df_vista.insert(0, 'seleccionar', seleccionar_todas)

                df_seleccion = st.data_editor(
                    df_vista,
                    column_config={
                        'seleccionar':  st.column_config.CheckboxColumn("✔", default=False),
                        'id_llanta':    st.column_config.TextColumn("ID Llanta"),
                        'marca_llanta': st.column_config.TextColumn("Marca"),
                        'referencia':   st.column_config.TextColumn("Referencia"),
                        'dimension':    st.column_config.TextColumn("Dimensión"),
                        'vida_actual':  st.column_config.NumberColumn("Vida actual"),
                        col_precio_sel: st.column_config.NumberColumn(f"Precio actual vida {vida_precio}", format="$ %d"),
                        col_banda_sel:  st.column_config.TextColumn(f"Banda actual vida {vida_precio}"),
                    },
                    disabled=[c for c in cols_vista],
                    hide_index=True,
                    use_container_width=True,
                    key=f"precio_masivo_tabla_{clave_filtros}_{vida_precio}_{que_asignar}_{seleccionar_todas}"
                )
                ids_seleccionados = df_seleccion.loc[df_seleccion['seleccionar'], 'id_llanta'].astype(str).tolist()

                # La banda de la vida N solo aplica a llantas que ya llegaron a esa vida
                ids_sin_vida = []
                if con_banda and ids_seleccionados:
                    vidas = pd.to_numeric(df_seleccion.set_index(df_seleccion['id_llanta'].astype(str))
                                          .loc[ids_seleccionados, 'vida_actual'], errors='coerce').fillna(1)
                    ids_sin_vida = vidas[vidas < vida_precio].index.tolist()
                ids_aplicar = [i for i in ids_seleccionados if i not in set(ids_sin_vida)]

                col_btn1, col_btn2 = st.columns([1, 3])
                with col_btn1:
                    aplicar_btn = st.button("✅ Aplicar a seleccionadas", type="primary",
                                            disabled=len(ids_seleccionados) == 0, key="precio_masivo_aplicar")
                with col_btn2:
                    if ids_seleccionados:
                        partes = []
                        if con_precio:
                            partes.append(f"**${precio_masivo:,.0f}** como precio")
                        if con_banda and banda_sel is not None:
                            partes.append(f"la banda **{texto_reencauche(banda_sel)}**")
                        st.write(f"Se asignará {' y '.join(partes)} de **vida {vida_precio}** a **{len(ids_aplicar)}** llantas")
                        if ids_sin_vida:
                            st.caption(f"⚠️ {len(ids_sin_vida)} llantas seleccionadas no han llegado a la vida "
                                       f"{vida_precio} y se omiten: {', '.join(ids_sin_vida[:10])}"
                                       + ("…" if len(ids_sin_vida) > 10 else ""))

                if aplicar_btn:
                    if con_precio and precio_masivo <= 0:
                        st.error("⚠️ Debes ingresar un precio mayor a cero")
                    elif con_banda and banda_sel is None:
                        st.error("⚠️ Debes elegir la banda del catálogo de reencauches")
                    elif not ids_aplicar:
                        st.error(f"⚠️ Ninguna de las llantas seleccionadas está en vida {vida_precio} o más")
                    else:
                        # Solo las llantas seleccionadas y sus servicios (filtrado en el servidor)
                        df_todos = leer_filtrado(SHEET_LLANTAS, in_=('id_llanta', ids_aplicar))
                        if con_precio:
                            df_todos[col_precio_sel] = precio_masivo
                        if con_banda:
                            df_todos[col_banda_sel] = texto_reencauche(banda_sel)
                            df_todos[f'id_reencauche{vida_precio - 1}'] = valor_nativo(banda_sel['id'])
                        df_todos['fecha_modificacion'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        if con_precio:
                            srv_sel = leer_filtrado(SHEET_SERVICIOS, 'id_servicio,id_llanta,vida,km_llanta',
                                                    in_=('id_llanta', ids_aplicar))
                            df_todos = recalcular_costos_km_lote(df_todos, srv_sel, ids_aplicar)
                        try:
                            guardar_filas(SHEET_LLANTAS, df_todos)
                        except Exception as e:
                            st.error(f"❌ No se pudieron guardar los cambios: {e}")
                            st.stop()
                        hecho = []
                        if con_precio:
                            hecho.append(f"precio ${precio_masivo:,.0f}")
                        if con_banda:
                            hecho.append(f"banda {texto_reencauche(banda_sel)}")
                        avisar_y_recargar('precios', f"✅ Vida {vida_precio}: {' y '.join(hecho)} asignado a {len(ids_aplicar)} llantas"
                                          + (f" ({len(ids_sin_vida)} omitidas por no estar en esa vida)" if ids_sin_vida else ""),
                                          limpiar=[clave_resultado('precios')])

            # ---------- EDICIÓN INDIVIDUAL ----------
            st.divider()
            with st.expander("✏️ Editar precios llanta por llanta"):
                st.info("Edita los precios directamente en la tabla y presiona **Guardar Cambios**.")

                cols_precio = ['id_llanta', 'nit_cliente', 'marca_llanta', 'referencia', 'dimension'] + cols_precio_vida
                cols_disponibles = [c for c in cols_precio if c in df_llantas.columns]
                df_precios = df_llantas[cols_disponibles].copy()

                for col in cols_precio_vida:
                    if col in df_precios.columns:
                        df_precios[col] = pd.to_numeric(df_precios[col], errors='coerce').fillna(0)

                column_config = {
                    'id_llanta':    st.column_config.TextColumn("ID Llanta",   disabled=True),
                    'nit_cliente':  st.column_config.TextColumn("NIT Cliente", disabled=True),
                    'marca_llanta': st.column_config.TextColumn("Marca",       disabled=True),
                    'referencia':   st.column_config.TextColumn("Referencia",  disabled=True),
                    'dimension':    st.column_config.TextColumn("Dimensión",   disabled=True),
                    'precio_vida1': st.column_config.NumberColumn("Precio Vida 1", min_value=0, format="$ %d"),
                    'precio_vida2': st.column_config.NumberColumn("Precio Vida 2", min_value=0, format="$ %d"),
                    'precio_vida3': st.column_config.NumberColumn("Precio Vida 3", min_value=0, format="$ %d"),
                    'precio_vida4': st.column_config.NumberColumn("Precio Vida 4", min_value=0, format="$ %d"),
                }

                edited_df = st.data_editor(
                    df_precios,
                    column_config=column_config,
                    hide_index=True,
                    use_container_width=True,
                    key="editor_precios"
                )

                if st.button("💾 Guardar Cambios de Precios", type="primary"):
                    # Solo las llantas cuyo precio cambió
                    cols_editables = [c for c in cols_precio_vida if c in edited_df.columns]
                    cambiadas = edited_df[(edited_df[cols_editables] != df_precios[cols_editables]).any(axis=1)]
                    if cambiadas.empty:
                        st.info("No hay cambios de precio para guardar")
                    else:
                        # Solo las llantas cambiadas y sus servicios (filtrado en el servidor)
                        ids_cambiadas = cambiadas['id_llanta'].astype(str).tolist()
                        df_todos = leer_filtrado(SHEET_LLANTAS, in_=('id_llanta', ids_cambiadas))
                        for _, row in cambiadas.iterrows():
                            mascara = df_todos['id_llanta'] == row['id_llanta']
                            for col in cols_editables:
                                df_todos.loc[mascara, col] = row[col]
                            df_todos.loc[mascara, 'fecha_modificacion'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        srv_sel = leer_filtrado(SHEET_SERVICIOS, 'id_servicio,id_llanta,vida,km_llanta',
                                                in_=('id_llanta', ids_cambiadas))
                        df_todos = recalcular_costos_km_lote(df_todos, srv_sel, ids_cambiadas)
                        try:
                            guardar_filas(SHEET_LLANTAS, df_todos)
                        except Exception as e:
                            st.error(f"❌ No se pudieron guardar los precios: {e}")
                            st.stop()
                        avisar_y_recargar('precios', f"✅ Precios actualizados en {len(cambiadas)} llantas",
                                          limpiar=[clave_resultado('precios')])

# Continuará en la siguiente parte debido a límite de caracteres...

# ============= FUNCIÓN 1: GESTIÓN DE CLIENTES =============
def crear_cliente():
    """Función para crear clientes con frentes"""
    
    st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/megallanta-logo.png", width=200)
    st.header("👤 Gestión de Clientes")

    if not verificar_permiso(1):  # Solo Administrador puede crear clientes
        return
    
    tab1, tab2 = pestanas(["➕ Crear Cliente", "📋 Ver Clientes"], key="sec_clientes")
    
    if tab1:
        st.subheader("Crear Nuevo Cliente")
        mostrar_aviso('cliente')
        
        col1, col2 = st.columns(2)
        
        with col1:
            nit = st.text_input("NIT (10 dígitos)", max_chars=10, key="cliente_nit")
            nombre_cliente = st.text_input("Nombre del Cliente", key="cliente_nombre")
        
        with col2:
            num_frentes = st.number_input("Número de Frentes", min_value=0, max_value=20, value=1)
        
        frentes = []
        if num_frentes > 0:
            st.write("**Nombres de los Frentes:**")
            cols = st.columns(3)
            for i in range(num_frentes):
                with cols[i % 3]:
                    frente = st.text_input(f"Frente {i+1}", key=f"frente_{i}")
                    if frente:
                        frentes.append(frente)
        
        # Evitar doble click
        guardando = st.session_state.get('guardando_cliente', False)

        if st.button("💾 Guardar Cliente", type="primary", disabled=guardando):
            if len(nit) != 10 or not nit.isdigit():
                st.error("El NIT debe tener exactamente 10 dígitos numéricos")
            elif not nombre_cliente:
                st.error("Debes ingresar el nombre del cliente")
            elif num_frentes > 0 and len(frentes) != num_frentes:
                st.error("Debes ingresar todos los nombres de frentes")
            else:
                st.session_state['guardando_cliente'] = True
                # Leer datos frescos SIN caché para verificar duplicados
                df_clientes = leer_hoja_fresco(SHEET_CLIENTES)

                # Verificar si el NIT ya existe
                if existe_valor(df_clientes, 'nit', nit):
                    st.error("Este NIT ya está registrado")
                    st.session_state['guardando_cliente'] = False
                else:
                    # Generar id_cliente automático
                    id_cliente = generar_id_cliente(nombre_cliente, df_clientes)

                    nuevo_cliente = pd.DataFrame([{
                        'id_cliente': id_cliente,
                        'nit': nit,
                        'nombre_cliente': nombre_cliente,
                        'frentes': frentes if frentes else [],
                        'fecha_creacion': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    }])

                    df_clientes = pd.concat([df_clientes, nuevo_cliente], ignore_index=True)
                    resultado = escribir_hoja(SHEET_CLIENTES, df_clientes)
                    if resultado is None:
                        st.error("❌ No se pudo guardar el cliente. Revisa los logs.")
                        st.session_state['guardando_cliente'] = False
                    else:
                        st.session_state['guardando_cliente'] = False
                        avisar_y_recargar('cliente', f"✅ Cliente {nombre_cliente} creado con éxito - ID: **{id_cliente}**",
                                          limpiar=['cliente_nit', 'cliente_nombre'] + [f"frente_{i}" for i in range(num_frentes)])
    
    if tab2:
        df_clientes = leer_hoja(SHEET_CLIENTES)
        
        if st.session_state.get('nivel') == 4:
            clientes_acceso = obtener_clientes_accesibles()
            df_clientes = filtrar_por_clientes(df_clientes, 'nit', clientes_acceso)
        
        if not df_clientes.empty:
            for idx, row in df_clientes.iterrows():
                with st.expander(f"🏢 {row.get('nombre_cliente', 'N/A')} - NIT: {row.get('nit', 'N/A')}"):
                    frentes_raw = row.get('frentes', [])
                    frentes = frentes_raw if isinstance(frentes_raw, list) else json.loads(frentes_raw) if frentes_raw else []
                    if frentes:
                        st.write(f"**Frentes:** {', '.join(frentes)}")
                    else:
                        st.write("**Sin frentes**")
                    st.write(f"**Fecha de Creación:** {row.get('fecha_creacion', 'N/A')}")
        else:
            st.info("No hay clientes registrados o no tienes acceso")

# ============= FUNCIÓN 2: GESTIÓN DE VEHÍCULOS =============
@st.cache_data(ttl=300, show_spinner=False)
def cargar_catalogo_tipologias():
    """Carga las tipologías disponibles desde Supabase."""
    respuesta = (
        get_supabase_client()
        .table("catalogo_tipologias")
        .select("tipologia")
        .execute()
    )
    tipologias = {}
    for fila in respuesta.data:
        valor = str(fila.get("tipologia") or "").strip()
        if valor:
            tipologias.setdefault(valor.casefold(), valor)
    return sorted(tipologias.values(), key=str.casefold)


def crear_vehiculos():
    """Función para crear vehículos asociados a cliente y frente"""
    
    st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/megallanta-logo.png", width=200)
    st.header("🚛 Gestión de Vehículos")
    
    if not verificar_permiso(2):
        return

    error_catalogo_tipologias = None
    try:
        tipologias_disponibles = cargar_catalogo_tipologias()
    except Exception as error:
        tipologias_disponibles = []
        error_catalogo_tipologias = error
    
    df_clientes = leer_hoja(SHEET_CLIENTES)
    
    clientes_acceso = obtener_clientes_accesibles()
    df_clientes = filtrar_por_clientes(df_clientes, 'nit', clientes_acceso)
    
    if df_clientes.empty:
        st.warning("⚠️ Primero debes crear un cliente o no tienes acceso")
        return
    
    tab1, tab2 = pestanas(["➕ Registrar Vehículo", "📋 Ver Vehículos"], key="sec_vehiculos")
    
    if tab1:
        st.subheader("Registrar Nuevo Vehículo")
        mostrar_aviso('vehiculo')
        
        col1, col2, col3 = st.columns(3)

        if error_catalogo_tipologias:
            st.error(f"No se pudo leer el catálogo de tipologías en Supabase: {error_catalogo_tipologias}")
        elif not tipologias_disponibles:
            st.warning("No hay tipologías disponibles en catalogo_tipologias.")

        with col1:
            cliente_seleccionado = st.selectbox(
                "Cliente",
                options=df_clientes['nit'].values if not df_clientes.empty and 'nit' in df_clientes.columns else [],
                format_func=lambda x: f"{df_clientes[df_clientes['nit']==x]['nombre_cliente'].values[0]} - {x}" if not df_clientes.empty else str(x)
            )

            # ID del usuario (opcional) - el sistema generará un ID único
            id_vehiculo_usuario = st.text_input("ID Vehículo (opcional)", placeholder="Ej: V01, 123, etc.", key="veh_id_usuario")
            st.caption("💡 El sistema generará un ID único: [Cliente][Frente][Consecutivo]_[Tu ID]")

            marca = st.text_input("Marca (ej: Freightliner)")
        
        with col2:
            linea = st.text_input("Línea (ej: Cascadia)")
            tipologia = (
                st.selectbox("Tipología", options=tipologias_disponibles)
                if tipologias_disponibles else ""
            )
            placa_vehiculo = st.text_input("Placa del Vehículo", key="veh_placa").upper()
        
        with col3:
            frentes_raw = df_clientes[df_clientes['nit']==cliente_seleccionado]['frentes'].values[0]
            frentes_cliente = frentes_raw if isinstance(frentes_raw, list) else json.loads(frentes_raw) if frentes_raw else []
            if frentes_cliente:
                frente = st.selectbox("Frente", options=frentes_cliente)
            else:
                frente = st.text_input("Frente (sin frentes definidos)", value="General")
            
            estado = st.selectbox("Estado", ["no_asignado", "activo", "fuera_de_servicio"])
            kilometraje_inicial = st.number_input("Kilometraje Inicial", min_value=0, value=0, key="veh_km_inicial")
        
        calculo_kms = st.selectbox("Cálculo de Kilómetros", ["odometro", "promedio", "tabla"])
        
        if st.button("💾 Registrar Vehículo", type="primary", disabled=not tipologias_disponibles):
            if not placa_vehiculo or not marca or not linea:
                st.error("Debes completar todos los campos obligatorios")
            else:
                # Leer datos frescos SIN caché para verificar duplicados
                # Verificar duplicado consultando solo esa placa en el servidor
                df_vehiculos = leer_filtrado(SHEET_VEHICULOS, 'id_vehiculo,placa_vehiculo',
                                             eq={'placa_vehiculo': str(placa_vehiculo)})

                if existe_valor(df_vehiculos, 'placa_vehiculo', placa_vehiculo):
                    st.error("Esta placa ya está registrada")
                else:
                    # Generar ID único para el vehículo
                    id_vehiculo = generar_id_unico(cliente_seleccionado, tipo='vehiculo')

                    nuevo_vehiculo = [{
                        'id_vehiculo': id_vehiculo,
                        'nit_cliente': cliente_seleccionado,
                        'marca': marca,
                        'linea': linea,
                        'tipologia': tipologia,
                        'placa_vehiculo': placa_vehiculo,
                        'frente': frente,
                        'estado': estado,
                        'kilometraje_inicial': kilometraje_inicial,
                        'calculo_kms': calculo_kms,
                        'fecha_creacion': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    }]

                    # INSERT de una sola fila (antes se reescribía la tabla completa)
                    try:
                        insertar_filas(SHEET_VEHICULOS, nuevo_vehiculo)
                        guardado = True
                    except Exception as e:
                        guardado = False
                        st.error(f"❌ No se pudo guardar el vehículo: {e}")
                    if guardado:
                        avisar_y_recargar('vehiculo', f"✅ Vehículo {placa_vehiculo} creado con éxito - ID: **{id_vehiculo}**",
                                          limpiar=['veh_id_usuario', 'veh_placa', 'veh_km_inicial'])
      
    if tab2:
        # Filtros y botón Buscar: la tabla solo se muestra al pulsar Buscar
        col_f1, col_f2, col_f3, col_f4 = st.columns(4)
        with col_f1:
            nit_veh = selector_cliente("veh_ver_cliente", label="Cliente")
        nits_veh = nits_consulta(nit_veh)
        df_vehiculos = filtrar_por_clientes(leer_hoja(SHEET_VEHICULOS), 'nit_cliente', nits_veh)
        with col_f2:
            frentes = sorted(df_vehiculos['frente'].dropna().astype(str).unique()) if nit_veh is not None and not df_vehiculos.empty else []
            filtro_frente = st.selectbox("Frente", options=['Todos'] + frentes, key="veh_ver_frente",
                                         help="Elige primero un cliente para ver sus frentes")
        with col_f3:
            filtro_estado = st.selectbox("Estado", options=['Todos', 'activo', 'no_asignado', 'fuera_de_servicio'], key="veh_ver_estado")
        with col_f4:
            filtro_placa = st.text_input("Placa (o parte)", key="veh_ver_placa").strip().upper()
        buscados = boton_buscar("veh_ver", {'nits': tuple(nits_veh), 'frente': filtro_frente,
                                            'estado': filtro_estado, 'placa': filtro_placa})

        if buscados is not None:
            # Vehículos es una tabla pequeña en caché: el filtro se aplica aquí
            df_res = filtrar_por_clientes(leer_hoja(SHEET_VEHICULOS), 'nit_cliente', list(buscados['nits']))
            if not df_res.empty:
                if buscados['frente'] != 'Todos':
                    df_res = df_res[df_res['frente'].astype(str) == buscados['frente']]
                if buscados['estado'] != 'Todos':
                    df_res = df_res[df_res['estado'].astype(str) == buscados['estado']]
                if buscados['placa']:
                    df_res = df_res[df_res['placa_vehiculo'].astype(str).str.upper().str.contains(buscados['placa'], regex=False)]
            if not df_res.empty:
                df_display = df_res.merge(df_clientes[['nit', 'nombre_cliente']], left_on='nit_cliente', right_on='nit')
                columnas_mostrar = ['id_vehiculo', 'nombre_cliente', 'marca', 'linea', 'placa_vehiculo',
                                   'tipologia', 'frente', 'estado', 'kilometraje_inicial', 'kilometraje_actual',
                                   'fecha_km_actual', 'calculo_kms']
                st.dataframe(df_display[[col for col in columnas_mostrar if col in df_display.columns]], use_container_width=True, hide_index=True)
                st.caption(f"Total vehículos: {len(df_display):,}")
            else:
                st.info("No hay vehículos con estos filtros")

# ============= FUNCIÓN 3: GESTIÓN DE LLANTAS =============
@st.cache_data(ttl=300, show_spinner=False)
def cargar_catalogo_llantas():
    """Carga las combinaciones de marca, referencia y dimensión desde Supabase."""
    respuesta = (
        get_supabase_client()
        .table("catalogo_llantas")
        .select("marca,referencia,dimension")
        .execute()
    )
    columnas = ["marca", "referencia", "dimension"]
    catalogo = pd.DataFrame(respuesta.data, columns=columnas)
    if catalogo.empty:
        return catalogo

    for columna in columnas:
        catalogo[columna] = catalogo[columna].fillna("").astype(str).str.strip()

    return (
        catalogo.loc[catalogo[columnas].ne("").all(axis=1)]
        .drop_duplicates(subset=columnas)
        .sort_values(columnas, key=lambda serie: serie.str.casefold())
        .reset_index(drop=True)
    )


@st.cache_data(ttl=300, show_spinner=False)
def cargar_catalogo_reencauche():
    """Catálogo de reencauches (id, marca, referencia, dimension, rin) desde Supabase."""
    respuesta = (
        get_supabase_client()
        .table("catalogo_reencauche")
        .select("id,marca,referencia,dimension,rin")
        .execute()
    )
    columnas = ["id", "marca", "referencia", "dimension", "rin"]
    catalogo = pd.DataFrame(respuesta.data, columns=columnas)
    if catalogo.empty:
        return catalogo
    for columna in columnas[1:]:
        catalogo[columna] = catalogo[columna].apply(_texto_catalogo)
    return (catalogo.loc[catalogo["marca"].ne("")]
            .sort_values(columnas[1:], key=lambda serie: serie.str.casefold())
            .reset_index(drop=True))


@st.cache_data(ttl=300, show_spinner=False)
def cargar_clasificacion_fvu():
    """Clasificación de daños FVU (codigo, descripcion, categoria) desde Supabase."""
    respuesta = (
        get_supabase_client()
        .table("clasificacion_fvu")
        .select("codigo,descripcion,categoria")
        .execute()
    )
    columnas = ["codigo", "descripcion", "categoria"]
    catalogo = pd.DataFrame(respuesta.data, columns=columnas)
    if catalogo.empty:
        return catalogo
    for columna in columnas:
        catalogo[columna] = catalogo[columna].apply(_texto_catalogo)
    return (catalogo.loc[catalogo["codigo"].ne("")]
            .sort_values(["categoria", "codigo"], key=lambda serie: serie.str.casefold())
            .reset_index(drop=True))


def _texto_catalogo(valor):
    """Texto limpio de un valor del catálogo (22.0 → '22', None → '')."""
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return ""
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor).strip()


def texto_reencauche(fila):
    """'marca, referencia, dimensión, rin' de una fila del catálogo de reencauches."""
    return ", ".join(fila[c] for c in ("marca", "referencia", "dimension", "rin") if fila[c])


def valor_nativo(v):
    """Convierte un valor de numpy/pandas a tipo de Python (para guardarlo en JSON)."""
    return v.item() if hasattr(v, "item") else v


def _opciones_ci(serie):
    valores = {}
    for valor in serie:
        if valor:
            valores.setdefault(valor.casefold(), valor)
    return sorted(valores.values(), key=str.casefold)


def selector_reencauche(df_cat, key, id_actual=None, columnas=None):
    """
    Listas encadenadas marca → referencia → dimensión → rin del catálogo de
    reencauches. Devuelve la fila elegida (id, marca, ...) o None.
    id_actual: preselecciona esa opción (para editar).
    columnas: hasta 4 contenedores (p. ej. st.columns(4)) donde dibujar las listas.
    """
    if df_cat is None or df_cat.empty:
        st.warning("No hay reencauches en catalogo_reencauche.")
        return None
    actual = None
    if id_actual is not None and str(id_actual).strip() not in ("", "nan", "None"):
        coincide = df_cat[df_cat["id"].astype(str) == str(id_actual).strip()]
        actual = coincide.iloc[0] if not coincide.empty else None
    cont = list(columnas) if columnas else [st.container() for _ in range(4)]

    def _lista(contenedor, etiqueta, opciones, sufijo, valor):
        idx = opciones.index(valor) if valor in opciones else 0
        with contenedor:
            return st.selectbox(etiqueta, options=opciones, index=idx, key=f"{key}_{sufijo}")

    df = df_cat
    marca = _lista(cont[0], "🏭 Marca reencauche", _opciones_ci(df["marca"]), "marca",
                   actual["marca"] if actual is not None else None)
    df = df[df["marca"].str.casefold() == marca.casefold()]
    referencia = _lista(cont[1], "📋 Referencia", _opciones_ci(df["referencia"]), "ref",
                        actual["referencia"] if actual is not None else None)
    df = df[df["referencia"].str.casefold() == referencia.casefold()]
    dimensiones = _opciones_ci(df["dimension"]) or [""]
    dimension = _lista(cont[2], "📏 Dimensión", dimensiones, "dim",
                       actual["dimension"] if actual is not None else None)
    df = df[df["dimension"].str.casefold() == dimension.casefold()]
    rines = _opciones_ci(df["rin"]) or [""]
    rin = _lista(cont[3], "⭕ Rin", rines, "rin", actual["rin"] if actual is not None else None)
    df = df[df["rin"].str.casefold() == rin.casefold()]
    return df.iloc[0] if not df.empty else None


def selector_fvu(df_fvu, key, codigo_actual=None, permitir_vacio=False):
    """
    Lista de la clasificación FVU ('código – descripción', agrupada por
    categoría) y debajo la información completa de la opción elegida.
    Devuelve el código elegido ('' si se permite vacío y no se eligió).
    """
    if df_fvu is None or df_fvu.empty:
        st.warning("No hay datos en clasificacion_fvu.")
        return ""
    info = {r["codigo"]: r for _, r in df_fvu.iterrows()}
    opciones = ([""] if permitir_vacio else []) + list(info)
    codigo_actual = str(codigo_actual).strip() if codigo_actual is not None else ""
    if codigo_actual and codigo_actual not in info:
        opciones.append(codigo_actual)  # valor antiguo que no está en el catálogo
    idx = opciones.index(codigo_actual) if codigo_actual in opciones else 0

    def _texto(c):
        if c == "":
            return "— Sin clasificación FVU —"
        if c not in info:
            return f"{c} (no está en el catálogo)"
        r = info[c]
        desc = r["descripcion"] if len(r["descripcion"]) <= 70 else r["descripcion"][:67] + "..."
        return f"[{r['categoria']}] {c} – {desc}"

    codigo = st.selectbox("🔎 Clasificación del FVU", options=opciones, index=idx,
                          format_func=_texto, key=key)
    if codigo in info:
        r = info[codigo]
        st.info(f"**Código:** {codigo}  \n**Categoría:** {r['categoria']}  \n**Descripción:** {r['descripcion']}")
    elif codigo:
        st.warning(f"El código **{codigo}** no está en la clasificación FVU.")
    return codigo


def crear_llantas():
    """Función para crear llantas y asociarlas a clientes"""
    
    st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/megallanta-logo.png", width=200)
    st.header("⚙️ Gestión de Llantas")
    
    if not verificar_permiso(3):
        return
    
    df_clientes = leer_hoja(SHEET_CLIENTES)

    try:
        df_catalogo = cargar_catalogo_llantas()
    except Exception as error:
        st.error(f"No se pudo leer el catálogo de llantas en Supabase: {error}")
        df_catalogo = pd.DataFrame(columns=["marca", "referencia", "dimension"])
    
    clientes_acceso = obtener_clientes_accesibles()
    df_clientes = filtrar_por_clientes(df_clientes, 'nit', clientes_acceso)
    
    if df_clientes.empty:
        st.warning("⚠️ Primero debes crear un cliente o no tienes acceso")
        return

    def valores_unicos_ci(serie):
        valores = {}
        for valor in serie:
            if valor:
                valores.setdefault(valor.casefold(), valor)
        return sorted(valores.values(), key=str.casefold)

    marcas_catalogo = valores_unicos_ci(df_catalogo["marca"])
    
    st.caption("🔍 Para consultar llantas usa **Estado de Llantas**.")
    tab1 = True

    if tab1:
        st.subheader("Registrar Nueva Llanta")
        mostrar_aviso('llanta')
        
        col1, col2 = st.columns(2)

        with col1:
            def format_cliente(x):
                try:
                    nombre = df_clientes[df_clientes['nit']==x]['nombre_cliente'].values
                    return nombre[0] if len(nombre) > 0 else f"NIT: {x}"
                except:
                    return f"NIT: {x}"

            cliente_seleccionado = st.selectbox(
                "Cliente",
                options=df_clientes['nit'].values,
                format_func=format_cliente,
                key="llanta_cliente"
            )

            # Obtener frentes del cliente seleccionado
            frentes_cliente_data = df_clientes[df_clientes['nit']==cliente_seleccionado]['frentes'].values
            if len(frentes_cliente_data) > 0 and frentes_cliente_data[0] is not None:
                try:
                    raw = frentes_cliente_data[0]
                    frentes_cliente = raw if isinstance(raw, list) else json.loads(raw) if raw else []
                except:
                    frentes_cliente = []
            else:
                frentes_cliente = []

            if frentes_cliente:
                frente_llanta = st.selectbox("Frente", options=frentes_cliente, key="llanta_frente")
            else:
                frente_llanta = st.text_input("Frente (sin frentes definidos)", value="General", key="llanta_frente_txt")

            if marcas_catalogo:
                marca_llanta = st.selectbox("Marca de Llanta", options=marcas_catalogo, key="llanta_marca")
                catalogo_marca = df_catalogo[
                    df_catalogo["marca"].str.casefold() == marca_llanta.casefold()
                ]
                referencias_catalogo = valores_unicos_ci(catalogo_marca["referencia"])
                referencia = st.selectbox(
                    "Diseño (referencia)", options=referencias_catalogo, key="llanta_referencia"
                )
            else:
                st.warning("No hay marcas disponibles en catalogo_llantas.")
                marca_llanta = referencia = ""

        with col2:
            if marcas_catalogo:
                catalogo_referencia = catalogo_marca[
                    catalogo_marca["referencia"].str.casefold() == referencia.casefold()
                ]
                dimensiones_catalogo = valores_unicos_ci(catalogo_referencia["dimension"])
                dimension = st.selectbox(
                    "Dimensión", options=dimensiones_catalogo, key="llanta_dimension"
                )
            else:
                dimension = ""

            # ID del usuario (opcional) - el sistema generará un ID único
            id_llanta_usuario = st.text_input("ID Llanta (opcional)", placeholder="Ej: L01, 123, etc.", key="llanta_id_usuario")
            st.caption("💡 El sistema generará un ID único: [Cliente][Frente][Consecutivo]_[Tu ID]")

        # Llantas que llegan ya reencauchadas (para nosotros arrancan en vida 2)
        es_reencauche = st.checkbox("♻️ ¿La llanta es un reencauche?", key="llanta_es_reencauche",
                                    help="Para llantas que llegan reencauchadas: se crea en vida 2 con los datos del catálogo de reencauches.")
        reenc_nueva = None
        marca_casco = ''
        precio_vida2_nueva = 0.0
        precio_vida1_nueva = 0.0
        if not es_reencauche:
            precio_vida1_nueva = st.number_input(
                "💰 Precio de la llanta (opcional)", min_value=0.0, value=0.0, step=10000.0,
                key="llanta_precio_nueva",
                help="Puedes dejarlo en 0 y asignarlo después en Estado de Llantas → Precios y Bandas "
                     "(por ejemplo, de forma masiva cuando llegue la factura).")
        if es_reencauche:
            st.caption("La llanta se crea en **vida 2**, en estado reencauche aprobado (disponible para montar). "
                       "La marca, la referencia y la dimensión de arriba no se usan.")
            try:
                df_cat_reenc = cargar_catalogo_reencauche()
            except Exception as error:
                st.error(f"No se pudo leer el catálogo de reencauches en Supabase: {error}")
                df_cat_reenc = pd.DataFrame()
            reenc_nueva = selector_reencauche(df_cat_reenc, "llanta_reenc", columnas=st.columns(4))
            col_r1, col_r2 = st.columns(2)
            with col_r1:
                SIN_MARCA = "— Sin identificar —"
                marca_casco = st.selectbox("🛞 Marca del casco original (opcional)",
                                           options=[SIN_MARCA] + marcas_catalogo, key="llanta_marca_casco")
                marca_casco = '' if marca_casco == SIN_MARCA else marca_casco
            with col_r2:
                precio_vida2_nueva = st.number_input("💰 Precio del reencauche (vida 2)", min_value=0.0, value=0.0,
                                                     step=10000.0, key="llanta_precio_reenc",
                                                     help="Puede quedar en 0 si la flota entregó la llanta ya reencauchada.")

        if st.button("💾 Registrar Llanta", type="primary"):
            # Leer datos frescos SIN caché para verificar duplicados
            # Solo los IDs de llantas de este cliente (filtrado en el servidor)
            df_llantas = leer_filtrado(SHEET_LLANTAS, 'id_llanta,nit_cliente',
                                       eq={'nit_cliente': str(cliente_seleccionado)})
            id_usuario_limpio = id_llanta_usuario.strip() if id_llanta_usuario else ''
            repetida = None
            if id_usuario_limpio and not df_llantas.empty:
                mismas = df_llantas[
                    (df_llantas['nit_cliente'].astype(str) == str(cliente_seleccionado)) &
                    (df_llantas['id_llanta'].astype(str).str.endswith(f"_{id_usuario_limpio}"))
                ]
                repetida = None if mismas.empty else mismas.iloc[0]['id_llanta']

            if es_reencauche and reenc_nueva is None:
                st.error("Debes elegir el reencauche del catálogo")
            elif not es_reencauche and (not dimension or not referencia or not marca_llanta):
                st.error("Debes completar todos los campos")
            elif repetida:
                st.error(f"⚠️ Ya existe una llanta de este cliente con el ID opcional **{id_usuario_limpio}**: **{repetida}**. No se creó la llanta.")
            else:
                # Generar ID único para la llanta incluyendo el frente
                id_llanta = generar_id_unico(cliente_seleccionado, frente=frente_llanta, tipo='llanta')
                # Anexar ID opcional del usuario si fue proporcionado
                if id_llanta_usuario and id_llanta_usuario.strip():
                    id_llanta = f"{id_llanta}_{id_llanta_usuario.strip()}"

                nueva_llanta = [{
                    'id_llanta': id_llanta,
                    'nit_cliente': str(cliente_seleccionado),
                    'marca_llanta': marca_llanta,
                    'referencia': referencia,
                    'dimension': dimension,
                    'vida_actual': 1,
                    'disponibilidad': 'llanta_nueva',
                    'kilometros_totales': 0,
                    'km_ultimo_montaje': 0,
                    'total_regrabaciones': 0,
                    'placa_actual': '',
                    'posicion_actual': '',
                    'estado_reencauche': '',
                    'precio_vida1': precio_vida1_nueva,
                    'reencauche1': '',
                    'precio_vida2': 0,
                    'reencauche2': '',
                    'precio_vida3': 0,
                    'reencauche3': '',
                    'precio_vida4': 0,
                    'costo_km_vida1': 0,
                    'costo_km_vida2': 0,
                    'costo_km_vida3': 0,
                    'costo_km_vida4': 0,
                    'fecha_creacion': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    'fecha_modificacion': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
                if es_reencauche:
                    # Llega reencauchada: vida 2, reencauche aprobado y disponible.
                    # El casco original se identifica solo por su marca (opcional).
                    nueva_llanta[0].update({
                        'marca_llanta': marca_casco or 'SIN IDENTIFICAR',
                        'referencia': 'SIN IDENTIFICAR',
                        'dimension': reenc_nueva['dimension'],
                        'vida_actual': 2,
                        'disponibilidad': 'reencauche',
                        'estado_reencauche': 'aprobado',
                        'reencauche1': texto_reencauche(reenc_nueva),
                        'id_reencauche1': valor_nativo(reenc_nueva['id']),
                        'precio_vida2': precio_vida2_nueva,
                    })

                # INSERT de una sola fila (antes se reescribía la tabla completa)
                try:
                    insertar_filas(SHEET_LLANTAS, nueva_llanta)
                except Exception as e:
                    st.error(f"❌ No se pudo crear la llanta: {e}")
                    st.stop()
                avisar_y_recargar('llanta', f"✅ Llanta creada con éxito - ID: **{id_llanta}**"
                                  + (f" (reencauche, vida 2: {texto_reencauche(reenc_nueva)})" if es_reencauche else ""),
                                  limpiar=['llanta_id_usuario', 'llanta_es_reencauche', 'llanta_precio_reenc',
                                           'llanta_precio_nueva'])
    

# Debido al límite de caracteres, las funciones restantes (montaje, servicios, desmontaje, reportes, gestión de usuarios y main) 
# permanecen igual que en el código original con ajustes menores para compatibilidad.
# Se incluyen las firmas principales:

def montaje_llantas(embedded=False):
    """Función para montar llantas en vehículos"""

    if not embedded:
        st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/megallanta-logo.png", width=200)
        st.header("🔧 Montaje de Llantas")

        if not verificar_permiso(3):
            return

    mostrar_aviso('montaje')

    # Vehículos: tabla pequeña en caché. Las llantas se consultan filtradas
    # en el servidor cuando ya se sabe el vehículo (y por tanto el cliente).
    df_vehiculos = leer_hoja(SHEET_VEHICULOS)
    df_vehiculos = filtrar_por_clientes(df_vehiculos, 'nit_cliente', nits_servicios())

    if df_vehiculos.empty:
        st.warning("⚠️ No hay vehículos registrados para tus clientes")
        return

    # Campos de orden de trabajo y planilla (primeras columnas)
    col_ot1, col_ot2 = st.columns(2)
    with col_ot1:
        orden_trabajo = st.text_input("📋 Orden de Trabajo", placeholder="Ej: OT-2024-001", key="montaje_ot")
    with col_ot2:
        planilla = st.text_input("📄 Planilla", placeholder="Número de planilla", key="montaje_planilla")

    st.divider()

    col1, col2 = st.columns(2)

    # PRIMERO: Seleccionar vehículo
    with col1:
        textos_veh = etiquetas(df_vehiculos, 'placa_vehiculo', lambda f: f"{f['placa_vehiculo']} - {f.get('marca', '')}")
        placa_vehiculo = st.selectbox(
            "1️⃣ Seleccionar Vehículo",
            options=df_vehiculos['placa_vehiculo'].values,
            format_func=lambda x: textos_veh.get(x, x),
            key="montaje_placa"
        )

    # Obtener el nit_cliente y kilometraje del vehículo seleccionado
    vehiculo_seleccionado = df_vehiculos[df_vehiculos['placa_vehiculo'] == placa_vehiculo]
    nit_cliente_vehiculo = vehiculo_seleccionado['nit_cliente'].values[0] if not vehiculo_seleccionado.empty else None

    # Llantas disponibles SOLO del mismo cliente que el vehículo (filtradas en el servidor)
    llantas_cliente = llantas_por_estado([nit_cliente_vehiculo] if nit_cliente_vehiculo else [],
                                         ['llanta_nueva', 'recambio', 'reencauche'])
    if llantas_cliente.empty:
        llantas_disponibles = llantas_cliente
    else:
        llantas_disponibles = llantas_cliente[
            (llantas_cliente['disponibilidad'].isin(['llanta_nueva', 'recambio'])) |
            ((llantas_cliente['disponibilidad'] == 'reencauche') & (llantas_cliente['estado_reencauche'] == 'aprobado'))
        ]

    # SEGUNDO: Seleccionar llanta (filtrada por cliente del vehículo)
    with col2:
        if llantas_disponibles.empty:
            st.warning(f"⚠️ No hay llantas disponibles para este cliente")
            id_llanta = None
        else:
            textos_ll = etiquetas(
                llantas_disponibles, 'id_llanta',
                lambda f: f"ID {f['id_llanta']} - {f.get('marca_llanta', '')} {f.get('dimension', '')} "
                          f"(Vida {int(f['vida_actual']) if pd.notna(f.get('vida_actual')) else 1})")
            id_llanta = st.selectbox(
                "2️⃣ Seleccionar Llanta",
                options=llantas_disponibles['id_llanta'].values,
                format_func=lambda x: textos_ll.get(x, x),
                key="montaje_llanta"
            )

    # Verificar posiciones ocupadas en el vehículo seleccionado (consulta al servidor)
    posiciones_ocupadas = posiciones_ocupadas_vehiculo(placa_vehiculo)

    # Información del vehículo seleccionado (recuadro azul)
    marca_veh = vehiculo_seleccionado.iloc[0].get('marca', '') if not vehiculo_seleccionado.empty else ''
    km_act, fecha_km_act = km_actual_vehiculo(placa_vehiculo)
    if posiciones_ocupadas:
        ocupadas_texto = " | ".join([f"**{pos}**: {id_ll}" for pos, id_ll in sorted(posiciones_ocupadas.items())])
        st.info(f"🚛 Vehículo: **{placa_vehiculo}** ({marca_veh}) | {texto_km_actual(km_act, fecha_km_act)} | 📍 Posiciones ocupadas: {ocupadas_texto}")
    else:
        st.info(f"🚛 Vehículo: **{placa_vehiculo}** ({marca_veh}) | {texto_km_actual(km_act, fecha_km_act)} | 📍 Sin llantas montadas")

    col3, col4 = st.columns(2)
    with col3:
        posicion = st.text_input("3️⃣ Posición (ej: DI, DD, TI1)", key="montaje_posicion")
    with col4:
        kilometraje = st.number_input("4️⃣ Kilometraje del Vehículo", min_value=0, value=0, key="montaje_km")
    error_km = error_km_vehiculo(placa_vehiculo, kilometraje, datetime.now().date(), km_act, fecha_km_act)
    if error_km:
        st.error(f"⚠️ {error_km}")

    # Validar si la posición ingresada ya está ocupada
    # Normalizar igual que las posiciones almacenadas
    posicion_stripped = posicion.strip() if posicion else ''
    try:
        posicion_normalizada = str(int(float(posicion_stripped)))
    except (ValueError, TypeError):
        posicion_normalizada = posicion_stripped.upper()
    posicion_ocupada = posicion_normalizada in posiciones_ocupadas if posicion_normalizada else False
    if posicion_ocupada:
        st.error(f"⚠️ La posición **{posicion_normalizada}** ya está ocupada por la llanta **{posiciones_ocupadas[posicion_normalizada]}**. Desmonta esa llanta primero o elige otra posición.")

    # 5. Profundidad real medida al montar (obligatoria): cada vida arranca con
    # su medición y no con la del catálogo, que cambia según el país de fabricación.
    # Una llanta montada tiene el labrado parejo: se mide una vez y el valor se
    # guarda en las 3 profundidades del servicio.
    col_prof, _ = st.columns(2)
    with col_prof:
        profundidad = st.number_input("5️⃣ Profundidad medida (mm)", min_value=0.0, max_value=30.0,
                                      value=0.0, step=0.5, key="montaje_prof")
    falta_profundidad = profundidad <= 0

    # Obtener operarios del cliente
    operarios_disponibles = obtener_operarios_cliente(nit_cliente_vehiculo)

    if operarios_disponibles:
        operario = st.selectbox("👷 Operario", options=operarios_disponibles, key="montaje_operario")
    else:
        operario = st.text_input("👷 Operario", placeholder="No hay operarios asignados a este cliente", key="montaje_operario_txt")

    if st.button("🔧 Montar Llanta", type="primary", key="montaje_btn"):
        if id_llanta is None:
            st.error("No hay llantas disponibles para montar")
        elif not posicion:
            st.error("Debes especificar la posición")
        elif posicion_ocupada:
            st.error(f"No se puede montar: la posición **{posicion_normalizada}** ya está ocupada por la llanta **{posiciones_ocupadas[posicion_normalizada]}**")
        elif kilometraje <= 0:
            st.error("Debes ingresar el kilometraje actual del vehículo")
        elif error_km:
            st.error(f"⚠️ {error_km}")
        elif falta_profundidad:
            st.error("Debes medir e ingresar la profundidad de la llanta (mayor a 0 mm)")
        else:
            # Todo en la base de datos y en una sola transacción: valida que la
            # llanta siga disponible y la posición libre, actualiza la llanta y
            # crea el movimiento (_M) y el servicio (_S). Si algo falla no se
            # guarda nada.
            try:
                res = llamar_funcion('sill_montar_llanta', {
                    'p_id_llanta': str(id_llanta),
                    'p_placa': str(placa_vehiculo),
                    'p_posicion': posicion,
                    'p_kilometraje': kilometraje,
                    'p_profundidad_1': profundidad,
                    'p_profundidad_2': profundidad,
                    'p_profundidad_3': profundidad,
                    'p_orden_trabajo': orden_trabajo or '',
                    'p_planilla': planilla or '',
                    'p_operario': operario or '',
                    'p_usuario': st.session_state.get('usuario', 'sistema'),
                    'p_fecha': datetime.now().date().isoformat(),
                })
            except ErrorOperacion as e:
                st.error(f"⚠️ No se pudo montar la llanta: {e}")
                st.stop()
            id_servicio = (res or {}).get('id_servicio', '')

            avisar_y_recargar(
                'montaje',
                f"✅ Llanta {id_llanta} montada en el vehículo {placa_vehiculo} - Posición: {posicion} - Km: {kilometraje:,}"
                f"  \n📏 Profundidad: {profundidad:g} mm"
                f"  \n📋 Servicio de montaje registrado: {id_servicio}",
                limpiar=['montaje_llanta', 'montaje_posicion', 'montaje_prof'])

LIMITE_LLANTAS_SERVICIO = 200

def llantas_para_servicio(texto, nits):
    """
    Llantas (no FVU) de esos clientes cuyo ID contiene el texto o que están
    montadas en esa placa (exacta; si no existe, las placas que la contienen). Montadas primero, por placa y posición.
    """
    nits = [str(n).strip() for n in nits if str(n).strip()]
    if not nits or not texto:
        return pd.DataFrame()
    por_id = llantas_de_clientes(nits, COLS_LLANTA_SERVICIOS, contiene={'id_llanta': texto})
    # Placa: si coincide exacta, solo ese vehículo; si no, las placas que la contienen
    por_placa = llantas_de_clientes(nits, COLS_LLANTA_SERVICIOS, eq={'placa_actual': texto.upper()})
    if por_placa.empty:
        por_placa = llantas_de_clientes(nits, COLS_LLANTA_SERVICIOS, contiene={'placa_actual': texto})
    df = pd.concat([d for d in (por_id, por_placa) if not d.empty], ignore_index=True) \
        if not (por_id.empty and por_placa.empty) else pd.DataFrame()
    if df.empty:
        return df
    df = df.drop_duplicates('id_llanta')
    df = df[df['disponibilidad'].astype(str) != 'FVU']
    df['_desmontada'] = df['disponibilidad'].astype(str) != 'al_piso'
    df = df.sort_values(['_desmontada', 'placa_actual', 'posicion_actual', 'id_llanta'], na_position='last')
    return df.drop(columns='_desmontada').head(LIMITE_LLANTAS_SERVICIO).reset_index(drop=True)

def registrar_servicios(embedded=False):
    """Función para registrar servicios de mantenimiento"""

    if not embedded:
        st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/megallanta-logo.png", width=200)
        st.header("🛠️ Registro de Servicios")

        if not verificar_permiso(3):
            return

    mostrar_aviso('servicio')

    st.subheader("Formulario de Servicio")

    # La llanta se busca por lo que escribe el usuario (ID, parte del ID o
    # placa): solo se consultan las llantas que coinciden, no todas las del
    # cliente. Sirve para llantas montadas y desmontadas (p. ej. una
    # regrabación a una llanta en recambio); las FVU no se muestran.
    texto_llanta = st.text_input("🔎 Llanta: escribe el ID (o parte del ID) o la placa del vehículo y pulsa Enter",
                                 key="srv_buscar_llanta").strip()
    if not texto_llanta:
        st.info("Escribe el ID de la llanta o la placa del vehículo para elegir la llanta.")
        historial_servicios()
        return
    llantas_en_piso = llantas_para_servicio(texto_llanta, nits_servicios())
    if llantas_en_piso.empty:
        st.warning(f"⚠️ No hay llantas que coincidan con «{texto_llanta}»")
        historial_servicios()
        return
    if len(llantas_en_piso) >= LIMITE_LLANTAS_SERVICIO:
        st.caption(f"Se muestran las primeras {LIMITE_LLANTAS_SERVICIO} coincidencias: escribe más datos para acotar.")

    # Determinar nombre de columna de placa (compatibilidad)
    placa_col = 'placa_actual' if 'placa_actual' in llantas_en_piso.columns else 'placa_vehiculo'
    pos_col = 'posicion_actual' if 'posicion_actual' in llantas_en_piso.columns else 'pos_final'

    # Campos de orden de trabajo y planilla (primeras columnas)
    col_ot1, col_ot2 = st.columns(2)
    with col_ot1:
        orden_trabajo = st.text_input("📋 Orden de Trabajo", placeholder="Ej: OT-2024-001", key="srv_ot")
    with col_ot2:
        planilla = st.text_input("📄 Planilla", placeholder="Número de planilla", key="srv_planilla")

    st.divider()

    col1, col2, col3 = st.columns(3)

    with col1:
        llanta_opciones = llantas_en_piso['id_llanta'].values
        textos_ll = etiquetas(llantas_en_piso, 'id_llanta',
                              lambda f: f"ID {f['id_llanta']} - Placa: {f.get(placa_col)} · Pos. {f.get(pos_col) or '?'}"
                              if texto_limpio(f.get(placa_col)) else f"ID {f['id_llanta']} - {f.get('disponibilidad', '')}")

        id_llanta = st.selectbox(
            "ID Llanta",
            options=llanta_opciones,
            format_func=lambda x: textos_ll.get(x, x),
            key="srv_id_llanta"
        )

        fecha_servicio = st.date_input("Fecha del Servicio", datetime.now(), key="srv_fecha")
        kilometraje = st.number_input("Kilometraje", min_value=0, value=0, key="srv_km")

    # Mostrar info completa de la llanta seleccionada en recuadro azul
    llanta_sel = llantas_en_piso[llantas_en_piso['id_llanta'] == id_llanta].iloc[0]
    posicion_actual = llanta_sel.get('posicion_actual', llanta_sel.get('pos_final', ''))
    vida_actual = int(llanta_sel.get('vida_actual', llanta_sel.get('vida', 1))) if pd.notna(llanta_sel.get('vida_actual', llanta_sel.get('vida', 1))) else 1
    marca_ll = llanta_sel.get('marca_llanta', 'N/A')
    ref_ll = llanta_sel.get('referencia', 'N/A')
    dim_ll = llanta_sel.get('dimension', 'N/A')
    disp_ll = llanta_sel.get('disponibilidad', 'N/A')

    # 5.1 - Último servicio de la llanta para profundidades y km
    # (solo 1 fila, consultada en el servidor; mismo orden que antes: id_servicio)
    info_ultimo = ""
    servicios_llanta = leer_filtrado(SHEET_SERVICIOS,
                                     'id_servicio,id_llanta,kilometraje,profundidad_1,profundidad_2,profundidad_3',
                                     eq={'id_llanta': id_llanta}, orden='id_servicio', desc=True, limite=1)
    if not servicios_llanta.empty:
        ultimo_servicio = servicios_llanta.iloc[0]
        ult_km = ultimo_servicio.get('kilometraje', 'N/A')
        ult_p1 = ultimo_servicio.get('profundidad_1', 'N/A')
        ult_p2 = ultimo_servicio.get('profundidad_2', 'N/A')
        ult_p3 = ultimo_servicio.get('profundidad_3', 'N/A')
        info_ultimo = f"  \nÚltimo servicio → Km: **{ult_km}** | Prof: Int:**{ult_p1}**mm · Cen:**{ult_p2}**mm · Ext:**{ult_p3}**mm"
    else:
        info_ultimo = "  \nSin servicios previos registrados"

    pos_prefill = str(posicion_actual).strip() if pd.notna(posicion_actual) and str(posicion_actual).strip().lower() != 'nan' else ''
    placa_srv = llanta_sel.get(placa_col, '')
    placa_srv = str(placa_srv).strip() if pd.notna(placa_srv) and str(placa_srv).strip().lower() != 'nan' else ''
    if str(disp_ll) != 'al_piso':
        placa_srv = ''  # llanta desmontada: el servicio no va asociado a un vehículo
    km_act, fecha_km_act = km_actual_vehiculo(placa_srv)
    st.info(
        f"**Llanta:** {id_llanta} | **Marca:** {marca_ll} | **Ref:** {ref_ll} | **Dimensión:** {dim_ll}  \n"
        f"**Posición actual:** {pos_prefill or 'Sin asignar'} | **Vida:** {vida_actual} | **Disponibilidad:** {disp_ll}"
        + (f"  \n🚛 **Vehículo:** {placa_srv} | {texto_km_actual(km_act, fecha_km_act)}" if placa_srv else "")
        + f"{info_ultimo}"
    )
    error_km = error_km_vehiculo(placa_srv, kilometraje, fecha_servicio, km_act, fecha_km_act)
    if error_km:
        st.error(f"⚠️ {error_km}")

    # La posición no se edita aquí: los cambios de posición se hacen en "Rotación Completa".
    # Solo se exige a las llantas montadas.
    if placa_srv and not pos_prefill:
        st.warning("⚠️ Esta llanta no tiene posición asignada. Asígnala en la pestaña **🔄 Rotación Completa** antes de registrar el servicio.")

    with col2:
        st.write("**Profundidades (mm)**")
        profundidad_1 = st.number_input("Profundidad 1 (interna)", min_value=0.0, max_value=30.0, value=0.0, step=0.5, key="srv_prof1")
        profundidad_2 = st.number_input("Profundidad 2 (centro)", min_value=0.0, max_value=30.0, value=0.0, step=0.5, key="srv_prof2")
        profundidad_3 = st.number_input("Profundidad 3 (externa)", min_value=0.0, max_value=30.0, value=0.0, step=0.5, key="srv_prof3")

    with col3:
        st.write("**Servicios Realizados**")
        balanceo = st.checkbox("Balanceo", key="srv_balanceo")
        reparacion = st.checkbox("Reparación", key="srv_reparacion")
        despinche = st.checkbox("Despinche", key="srv_despinche")
        regrabacion = st.checkbox("Regrabación", key="srv_regrabacion")
        torqueo = st.checkbox("Torqueo", key="srv_torqueo")
        inspeccion = st.checkbox("Inspección", key="srv_inspeccion")

        # 5.2 - Casilla insumos cuando se marque balanceo o reparación
        insumos = ""
        if balanceo or reparacion:
            insumos = st.text_input("📦 Insumos utilizados", placeholder="Ej: Parche, pegamento, plomos", key="srv_insumos")

    # Obtener NIT del cliente de la llanta seleccionada para filtrar operarios
    llanta_sel_temp = llantas_en_piso[llantas_en_piso['id_llanta'] == id_llanta].iloc[0]
    nit_cliente_temp = llanta_sel_temp['nit_cliente']
    operarios_disponibles = obtener_operarios_cliente(nit_cliente_temp)

    # Selector de operario
    st.divider()
    if operarios_disponibles:
        operario = st.selectbox("👷 Operario", options=operarios_disponibles, key="srv_operario")
    else:
        operario = st.text_input("👷 Operario", placeholder="No hay operarios asignados a este cliente", key="srv_operario_txt")

    if st.button("💾 Registrar Servicio", type="primary", key="srv_btn_registrar"):
        if placa_srv and not pos_prefill:
            st.error("⚠️ La llanta no tiene posición asignada. Asígnala en la pestaña Rotación Completa antes de registrar el servicio")
            st.stop()
        if placa_srv and kilometraje <= 0:
            st.error("⚠️ La llanta está montada: ingresa el kilometraje actual del vehículo")
            st.stop()
        if error_km:
            st.error(f"⚠️ {error_km}")
            st.stop()

        # Solo la llanta y su vehículo (filtrado en el servidor)
        llanta_data = leer_registro(SHEET_LLANTAS, id_llanta)
        if llanta_data is None:
            st.error("No se encontró la llanta seleccionada")
            st.stop()

        placa = placa_srv
        nit_cliente = llanta_data['nit_cliente']
        posicion = pos_prefill if placa_srv else ''
        vida = llanta_data.get('vida_actual', llanta_data.get('vida', 1))
        disponibilidad = llanta_data.get('disponibilidad', '')

        vehiculo_match = leer_filtrado(SHEET_VEHICULOS, eq={'placa_vehiculo': str(placa)})
        if vehiculo_match.empty:
            frente = 'General'
            tipologia = ''
        else:
            vehiculo_data = vehiculo_match.iloc[0]
            frente = vehiculo_data.get('frente', 'General')
            tipologia = vehiculo_data.get('tipologia', '')

        id_servicio = generar_id_servicio(nit_cliente)

        # Determinar tipo de servicio principal
        tipos_servicio = []
        if balanceo: tipos_servicio.append('Balanceo')
        if reparacion: tipos_servicio.append('Reparación')
        if despinche: tipos_servicio.append('Despinche')
        if regrabacion: tipos_servicio.append('Regrabación')
        if torqueo: tipos_servicio.append('Torqueo')
        if inspeccion: tipos_servicio.append('Inspección')
        tipo_servicio = ', '.join(tipos_servicio) if tipos_servicio else 'Inspección'

        nuevo_servicio = {
            'id_servicio': id_servicio,
            'orden_trabajo': orden_trabajo,
            'planilla': planilla,
            'fecha': fecha_servicio.strftime("%d/%m/%Y"),
            'id_llanta': id_llanta,
            'placa_vehiculo': placa,
            'posicion': posicion,
            'vida': vida,
            'tipologia': tipologia,
            'tipo_servicio': tipo_servicio,
            'disponibilidad': disponibilidad,
            'kilometraje': kilometraje,
            'rotacion': 'No',
            'posicion_nueva': '',
            'profundidad_1': profundidad_1,
            'profundidad_2': profundidad_2,
            'profundidad_3': profundidad_3,
            'balanceo': 'Sí' if balanceo else 'No',
            'reparacion': 'Sí' if reparacion else 'No',
            'despinche': 'Sí' if despinche else 'No',
            'regrabacion': 'Sí' if regrabacion else 'No',
            'torqueo': 'Sí' if torqueo else 'No',
            'inspeccion': 'Sí' if inspeccion else 'No',
            'insumos': insumos,
            'comentario_fvu': '',
            'operario': operario,
            'usuario_registro': st.session_state['usuario'],
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

        # INSERT de una sola fila (antes se reescribían todos los servicios)
        try:
            insertar_filas(SHEET_SERVICIOS, [nuevo_servicio])
        except Exception as e:
            st.error(f"❌ No se pudo registrar el servicio: {mensaje_error(e)}")
            st.stop()

        # Actualizar regrabaciones si aplica (la posición no se modifica desde servicios)
        regrabaciones_nuevo = None
        if regrabacion:
            regrabaciones_actual = pd.to_numeric(llanta_data.get('total_regrabaciones', 0), errors='coerce')
            regrabaciones_actual = int(regrabaciones_actual) if pd.notna(regrabaciones_actual) else 0
            regrabaciones_nuevo = regrabaciones_actual + 1
            try:
                actualizar_fila(SHEET_LLANTAS, id_llanta, {
                    'total_regrabaciones': regrabaciones_nuevo,
                    'fecha_modificacion': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                })
            except Exception as e:
                st.error(f"❌ El servicio {id_servicio} quedó registrado, pero no se pudo actualizar el total de regrabaciones: {e}")
                st.stop()

        # ACTUALIZAR COSTOS/KM AUTOMÁTICAMENTE
        actualizar_costos_km_llanta(id_llanta)

        mensaje = f"✅ Servicio {id_servicio} registrado para la llanta {id_llanta} ({tipo_servicio})"
        if regrabacion:
            mensaje += f"  \n🔧 Regrabación registrada. Total regrabaciones: {regrabaciones_nuevo}"
        mensaje += "  \n💡 Los costos/km se actualizaron automáticamente"

        st.session_state['servicio_completado'] = True
        st.session_state['id_llanta_servicio'] = id_llanta
        st.session_state['servicio_llanta_montada'] = bool(placa_srv)
        avisar_y_recargar('servicio', mensaje, limpiar=[
            'srv_prof1', 'srv_prof2', 'srv_prof3', 'srv_balanceo', 'srv_reparacion', 'srv_despinche',
            'srv_regrabacion', 'srv_torqueo', 'srv_inspeccion', 'srv_insumos'])

    if st.session_state.get('servicio_completado', False):
        st.divider()
        st.subheader("¿Qué deseas hacer ahora?")

        col1, col2 = st.columns(2)

        with col1:
            if st.button("➕ Registrar Otro Servicio", use_container_width=True, key="srv_btn_otro"):
                st.session_state['servicio_completado'] = False
                st.rerun()

        with col2:
            if not st.session_state.get('servicio_llanta_montada', True):
                pass  # la llanta no está montada: no hay desmontaje que hacer
            elif embedded:
                # Cambia la sección de Servicios a Desmontaje (antes solo mostraba un aviso)
                def _ir_a_desmontaje():
                    st.session_state['servicio_completado'] = False
                    st.session_state['sec_servicios'] = SECCION_DESMONTAJE
                st.button("🔽 Realizar Desmontaje", use_container_width=True, type="primary",
                          key="srv_btn_desmontaje", on_click=_ir_a_desmontaje)
            else:
                if st.button("🔽 Realizar Desmontaje", use_container_width=True, type="primary", key="srv_btn_desmontaje"):
                    st.session_state['servicio_completado'] = False
                    st.session_state['ir_a_desmontaje'] = True
                    st.rerun()

    historial_servicios()


def historial_servicios():
    """
    Historial de servicios (5.4 y 5.5). No consulta nada hasta pulsar Buscar.
    Con placa o llanta trae su historial completo en el rango de fechas; sin
    ellas, solo los registros más recientes del cliente / frente.
    """
    st.divider()
    st.subheader("📋 Historial de Servicios")

    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        nit_filtro = selector_cliente("hist_filtro_cliente", label="Cliente")
    nits_hist = nits_consulta(nit_filtro)
    with col_f2:
        if nit_filtro is not None:
            df_veh_cli = filtrar_por_clientes(leer_hoja(SHEET_VEHICULOS), 'nit_cliente', [nit_filtro])
            frentes = sorted(df_veh_cli['frente'].dropna().astype(str).unique()) if not df_veh_cli.empty and 'frente' in df_veh_cli.columns else []
        else:
            frentes = []
        filtro_frente = st.selectbox("Frente", options=['Todos'] + frentes, key="hist_filtro_frente")
    frente_sel = None if filtro_frente == 'Todos' else filtro_frente
    placas_filtro = placas_de_clientes(nits_hist, frente=frente_sel)
    with col_f3:
        filtro_placa = st.selectbox("Placa Vehículo", options=['Todas'] + placas_filtro, key="hist_filtro_placa")
    col_f4, col_f5, col_f6 = st.columns(3)
    with col_f4:
        filtro_llanta = st.text_input("ID Llanta (o parte del ID)", key="hist_filtro_llanta").strip()
    with col_f5:
        filtro_fecha_ini = st.date_input("Fecha Inicial", value=(datetime.now() - pd.Timedelta(days=90)).date(), key="hist_fecha_ini")
    with col_f6:
        filtro_fecha_fin = st.date_input("Fecha Final", value=None, key="hist_fecha_fin")

    buscados = boton_buscar("hist_srv", {
        'nits': tuple(nits_hist), 'frente': frente_sel,
        'placa': None if filtro_placa == 'Todas' else filtro_placa,
        'llanta': filtro_llanta or None, 'desde': filtro_fecha_ini, 'hasta': filtro_fecha_fin})
    if buscados is None:
        return

    cols_hist = ('id_servicio,planilla,placa_vehiculo,kilometraje,fecha,id_llanta,tipo_servicio,'
                 'operario,profundidad_1,profundidad_2,profundidad_3,timestamp')
    LIMITE_HISTORIAL = 2000

    def consulta_historial():
        if buscados['placa'] or buscados['llanta']:
            # Historial completo del vehículo / llanta en el rango de fechas
            df = servicios_buscados(buscados, cols_hist)
            limitado = False
        else:
            # Solo los más recientes de las placas del cliente / frente
            placas_b = placas_de_clientes(list(buscados['nits']), frente=buscados['frente'])
            if not placas_b:
                return pd.DataFrame(), pd.DataFrame(), False
            in_placas = ('placa_vehiculo', placas_b) if len(placas_b) <= 300 else None
            df = leer_filtrado(SHEET_SERVICIOS, cols_hist, in_=in_placas, rango=rango_fechas(buscados),
                               orden='timestamp', desc=True, limite=LIMITE_HISTORIAL)
            limitado = len(df) >= LIMITE_HISTORIAL
            if not df.empty:
                df = df[df['placa_vehiculo'].isin(placas_b)]
        if df.empty:
            return df, pd.DataFrame(), limitado
        # Marca, referencia y dimensión solo de las llantas del resultado
        ids = df['id_llanta'].astype(str).unique().tolist()
        df_ll = llantas_de_clientes(list(buscados['nits']), 'id_llanta,nit_cliente,marca_llanta,referencia,dimension',
                                    in_=('id_llanta', ids))
        return df, df_ll, limitado

    df_servicios, df_llantas_hist, limitado = resultado_busqueda("hist_srv", consulta_historial)
    if df_servicios.empty:
        st.info("No hay servicios registrados para tus clientes con estos filtros")
        return

    col_f7, col_f8 = st.columns(2)
    with col_f7:
        # Filtro Tipo de Servicio (opciones según los registros consultados)
        tipos_opciones = ['Todos'] + list(df_servicios['tipo_servicio'].dropna().unique())
        filtro_tipo = st.selectbox("Tipo de Servicio", options=tipos_opciones, key="hist_filtro_tipo")
    with col_f8:

        # Filtro Operario
        operarios_opciones = ['Todos'] + list(df_servicios['operario'].dropna().unique())
        filtro_operario = st.selectbox("Operario", options=operarios_opciones, key="hist_filtro_operario")

    # Filtros que se aplican sobre los registros consultados
    df_resultado = df_servicios.copy()

    if filtro_tipo != 'Todos':
        df_resultado = df_resultado[df_resultado['tipo_servicio'] == filtro_tipo]

    if filtro_operario != 'Todos':
        df_resultado = df_resultado[df_resultado['operario'] == filtro_operario]

    # 5.4 - Enriquecer con datos de llantas (marca, referencia, dimensión)
    if not df_llantas_hist.empty:
        df_resultado = df_resultado.merge(df_llantas_hist[['id_llanta', 'marca_llanta', 'referencia', 'dimension']],
                                          on='id_llanta', how='left', suffixes=('', '_llanta'))

    # 5.4 - Columnas a mostrar
    columnas_mostrar = ['planilla', 'placa_vehiculo', 'kilometraje', 'marca_llanta', 'referencia',
                       'dimension', 'id_servicio', 'fecha', 'id_llanta', 'tipo_servicio', 'operario',
                       'profundidad_1', 'profundidad_2', 'profundidad_3']
    columnas_disponibles = [col for col in columnas_mostrar if col in df_resultado.columns]

    st.dataframe(df_resultado[columnas_disponibles].sort_values('id_servicio', ascending=False), use_container_width=True, hide_index=True)
    if limitado:
        st.caption(f"Total registros: {len(df_resultado)} — se consultaron los {LIMITE_HISTORIAL:,} registros más recientes. "
                   "Elige una placa o una llanta para ver su historial completo.")
    else:
        st.caption(f"Total registros: {len(df_resultado)}")

def desmontaje_llantas(embedded=False):
    """Función para desmontar llantas y cambiar disponibilidad"""

    if not embedded:
        st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/megallanta-logo.png", width=200)
        st.header("🔽 Desmontaje de Llantas")

        if not verificar_permiso(2):
            return

    mostrar_aviso('desmontaje')

    # Solo las llantas montadas de los clientes consultados (filtrado en el servidor)
    llantas_montadas = llantas_por_estado(nits_servicios(), ['al_piso'])

    if llantas_montadas.empty:
        st.warning("⚠️ No hay llantas montadas para desmontar")
        return

    # Filtro de vehículo para acortar la lista de llantas
    placa_col_desm = 'placa_actual' if 'placa_actual' in llantas_montadas.columns else 'placa_vehiculo'
    placas_desm = sorted(llantas_montadas[placa_col_desm].dropna().astype(str).unique()) if placa_col_desm in llantas_montadas.columns else []
    filtro_placa_desm = st.selectbox("🚛 Vehículo", options=['Todos'] + placas_desm, key="desm_filtro_placa")
    if filtro_placa_desm != 'Todos':
        llantas_montadas = llantas_montadas[llantas_montadas[placa_col_desm].astype(str) == filtro_placa_desm]

    # Campos de orden de trabajo y planilla (primeras columnas)
    col_ot1, col_ot2 = st.columns(2)
    with col_ot1:
        orden_trabajo = st.text_input("📋 Orden de Trabajo", placeholder="Ej: OT-2024-001", key="desmontaje_ot")
    with col_ot2:
        planilla = st.text_input("📄 Planilla", placeholder="Número de planilla", key="desmontaje_planilla")

    st.divider()

    col1, col2 = st.columns(2)

    with col1:
        # Usar placa_actual en lugar de placa_vehiculo
        placa_col = 'placa_actual' if 'placa_actual' in llantas_montadas.columns else 'placa_vehiculo'
        textos_desm = etiquetas(llantas_montadas, 'id_llanta',
                                lambda f: f"ID {f['id_llanta']} - Placa: {f.get(placa_col, 'N/A')}")
        id_llanta = st.selectbox(
            "Seleccionar Llanta a Desmontar",
            options=llantas_montadas['id_llanta'].values,
            format_func=lambda x: textos_desm.get(x, x),
            key="desm_id_llanta"
        )

    with col2:
        nueva_disponibilidad = st.selectbox(
            "Nueva Disponibilidad",
            options=['recambio', 'reencauche', 'FVU'],
            key="desm_nueva_disp"
        )

    # Obtener datos de la llanta seleccionada
    llanta_sel = llantas_montadas[llantas_montadas['id_llanta'] == id_llanta].iloc[0]
    posicion_actual = llanta_sel.get('posicion_actual', llanta_sel.get('pos_final', ''))
    placa_actual = llanta_sel.get('placa_actual', llanta_sel.get('placa_vehiculo', ''))
    vida_actual = int(llanta_sel.get('vida_actual', llanta_sel.get('vida', 1))) if pd.notna(llanta_sel.get('vida_actual', llanta_sel.get('vida', 1))) else 1

    km_act, fecha_km_act = km_actual_vehiculo(placa_actual)
    st.info(f"📍 Posición actual: **{posicion_actual}** | 🚛 Placa: **{placa_actual}** | 🔄 Vida: **{vida_actual}** | "
            f"{texto_km_actual(km_act, fecha_km_act)}")

    col3, col4 = st.columns(2)
    with col3:
        kilometraje = st.number_input("Kilometraje actual del vehículo", min_value=0, value=0, key="desm_km")
    error_km = error_km_vehiculo(placa_actual, kilometraje, datetime.now().date(), km_act, fecha_km_act)
    if error_km:
        st.error(f"⚠️ {error_km}")

    # FVU: se elige del catálogo clasificacion_fvu (se guarda el código)
    codigo_fvu = ''
    if nueva_disponibilidad == 'FVU':
        try:
            df_fvu = cargar_clasificacion_fvu()
        except Exception as error:
            st.error(f"No se pudo leer la clasificación FVU en Supabase: {error}")
            df_fvu = pd.DataFrame()
        codigo_fvu = selector_fvu(df_fvu, "desm_codigo_fvu")
    observaciones_desm = st.text_input("📝 Observaciones (opcional)", key="desm_observaciones",
                                       placeholder="Comentario adicional, p. ej. detalle del daño")

    # Obtener operarios del cliente
    nit_cliente_llanta = llanta_sel['nit_cliente']
    operarios_disponibles = obtener_operarios_cliente(nit_cliente_llanta)

    if operarios_disponibles:
        operario = st.selectbox("👷 Operario", options=operarios_disponibles, key="desmontaje_operario")
    else:
        operario = st.text_input("👷 Operario", placeholder="No hay operarios asignados a este cliente", key="desmontaje_operario_txt")

    if st.button("🔽 Desmontar Llanta", type="primary", key="desm_btn_desmontar"):
        if kilometraje <= 0:
            st.error("Debes ingresar el kilometraje actual del vehículo")
        elif error_km:
            st.error(f"⚠️ {error_km}")
        elif nueva_disponibilidad == 'FVU' and not codigo_fvu:
            st.error("Debes elegir la clasificación del FVU")
        else:
            # Todo en la base de datos y en una sola transacción: valida que la
            # llanta siga montada, suma los km recorridos, actualiza la llanta y
            # crea el movimiento (_M) y el servicio (_S).
            try:
                res = llamar_funcion('sill_desmontar_llanta', {
                    'p_id_llanta': str(id_llanta),
                    'p_nueva_disponibilidad': nueva_disponibilidad,
                    'p_kilometraje': kilometraje,
                    'p_codigo_fvu': codigo_fvu or '',
                    'p_observaciones': observaciones_desm or '',
                    'p_orden_trabajo': orden_trabajo or '',
                    'p_planilla': planilla or '',
                    'p_operario': operario or '',
                    'p_usuario': st.session_state.get('usuario', 'sistema'),
                    'p_fecha': datetime.now().date().isoformat(),
                })
            except ErrorOperacion as e:
                st.error(f"⚠️ No se pudo desmontar la llanta: {e}")
                st.stop()
            res = res or {}
            id_servicio = res.get('id_servicio', '')
            km_recorridos = float(res.get('km_recorridos') or 0)
            nuevo_total_km = float(res.get('kilometros_totales') or 0)
            mensaje = {
                'reencauche': f"✅ Llanta ID {id_llanta} desmontada. Estado: REENCAUCHE - Condicionada en planta",
                'FVU': f"✅ Llanta ID {id_llanta} desmontada. Estado: FVU (Fin de vida útil) - Código: {codigo_fvu}",
            }.get(nueva_disponibilidad, f"✅ Llanta ID {id_llanta} desmontada. Estado: RECAMBIO (Disponible)")

            avisar_y_recargar(
                'desmontaje',
                f"{mensaje}  \n📊 Km recorridos este período: **{km_recorridos:,.0f}** | Total acumulado: **{nuevo_total_km:,.0f}** km"
                f"  \n📋 Servicio de desmontaje registrado: {id_servicio}",
                limpiar=['desm_id_llanta', 'desm_nueva_disp', 'desm_km', 'desm_codigo_fvu', 'desm_observaciones'])

# ============= FUNCIÓN: REGISTRAR ALINEACIÓN =============
def registrar_alineacion(embedded=False):
    """Función para registrar alineaciones de vehículos"""

    if not embedded:
        st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/megallanta-logo.png", width=200)
        st.header("🔧 Registro de Alineación")

        if not verificar_permiso(3):
            return

    mostrar_aviso('alineacion')

    clientes_acceso = obtener_clientes_accesibles()

    if not clientes_acceso:
        st.warning("No tienes clientes asignados")
        return

    df_vehiculos = leer_hoja(SHEET_VEHICULOS)
    df_vehiculos = filtrar_por_clientes(df_vehiculos, 'nit_cliente', clientes_acceso)
    df_vehiculos = filtrar_cliente(df_vehiculos, 'nit_cliente', cliente_servicios())

    # Solo vehículos activos
    if 'estado' in df_vehiculos.columns:
        df_vehiculos = df_vehiculos[df_vehiculos['estado'] == 'activo']

    if df_vehiculos.empty:
        st.warning("No hay vehículos activos disponibles")
        return

    tab1, tab2 = pestanas(["➕ Nueva Alineación", "📋 Historial de Alineaciones"], key="sec_alineacion")

    if tab1:
        st.subheader("Registrar Nueva Alineación")

        # Campos de orden de trabajo y planilla (primeras columnas)
        col_ot1, col_ot2 = st.columns(2)
        with col_ot1:
            orden_trabajo = st.text_input("📋 Orden de Trabajo", placeholder="Ej: OT-2024-001", key="alineacion_ot")
        with col_ot2:
            planilla = st.text_input("📄 Planilla", placeholder="Número de planilla", key="alineacion_planilla")

        st.divider()

        col1, col2 = st.columns(2)

        with col1:
            textos_alin = etiquetas(df_vehiculos, 'placa_vehiculo',
                                    lambda f: f"{f['placa_vehiculo']} - {f.get('marca', '')} {f.get('linea', '')}")
            placa_vehiculo = st.selectbox(
                "Seleccionar Vehículo",
                options=df_vehiculos['placa_vehiculo'].values,
                format_func=lambda x: textos_alin.get(x, x),
                key="alineacion_placa"
            )

            fecha_alineacion = st.date_input("Fecha del Servicio", value=datetime.now(), key="alineacion_fecha")

        # Información del vehículo seleccionado (recuadro azul)
        vehiculo_info = df_vehiculos[df_vehiculos['placa_vehiculo'] == placa_vehiculo].iloc[0]
        marca_alin = vehiculo_info.get('marca', '')
        linea_alin = vehiculo_info.get('linea', '')
        tipologia_alin = vehiculo_info.get('tipologia', '')
        km_act, fecha_km_act = km_actual_vehiculo(placa_vehiculo)
        st.info(f"🚛 Vehículo: **{placa_vehiculo}** | {marca_alin} {linea_alin} | Tipología: **{tipologia_alin}** | "
                f"{texto_km_actual(km_act, fecha_km_act)}")

        with col2:
            vehiculo_data = df_vehiculos[df_vehiculos['placa_vehiculo'] == placa_vehiculo].iloc[0]
            km_inicial = float(vehiculo_data.get('kilometraje_inicial', 0)) if pd.notna(vehiculo_data.get('kilometraje_inicial', 0)) else 0

            kilometraje = st.number_input(
                "Kilometraje del Vehículo",
                min_value=0,
                value=0,
                step=1,
                key="alineacion_km"
            )

            observaciones = st.text_area("Observaciones", key="alineacion_obs")

        error_km = error_km_vehiculo(placa_vehiculo, kilometraje, fecha_alineacion, km_act, fecha_km_act)
        if error_km:
            st.error(f"⚠️ {error_km}")

        # Obtener operarios del cliente
        nit_cliente_vehiculo = vehiculo_data['nit_cliente']
        operarios_disponibles = obtener_operarios_cliente(nit_cliente_vehiculo)

        if operarios_disponibles:
            operario = st.selectbox("👷 Operario", options=operarios_disponibles, key="alineacion_operario")
        else:
            operario = st.text_input("👷 Operario", placeholder="No hay operarios asignados a este cliente", key="alineacion_operario_txt")

        if st.button("💾 Registrar Alineación", type="primary", key="btn_registrar_alineacion"):
            if kilometraje <= 0:
                st.error("⚠️ Ingresa el kilometraje del vehículo")
                st.stop()
            if error_km:
                st.error(f"⚠️ {error_km}")
                st.stop()
            nit_cliente = vehiculo_data['nit_cliente']

            # Generar ID de alineación con formato id_cliente
            nuevo_id = generar_id_alineacion(nit_cliente)

            nueva_alineacion = [{
                'id_alineacion': nuevo_id,
                'orden_trabajo': orden_trabajo,
                'planilla': planilla,
                'fecha': fecha_alineacion.strftime("%d/%m/%Y"),
                'placa_vehiculo': placa_vehiculo,
                'nit_cliente': nit_cliente,
                'kilometraje': kilometraje,
                'observaciones': observaciones,
                'operario': operario,
                'usuario_registro': st.session_state['usuario'],
                'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }]

            # INSERT de una sola fila (antes se reescribía la tabla completa)
            try:
                insertar_filas(SHEET_ALINEACIONES, nueva_alineacion)
            except Exception as e:
                st.error(f"❌ No se pudo registrar la alineación: {mensaje_error(e)}")
                st.stop()

            avisar_y_recargar('alineacion', f"✅ Alineación {nuevo_id} registrada para el vehículo {placa_vehiculo}",
                              limpiar=['alineacion_placa', 'alineacion_km', 'alineacion_obs'])

    if tab2:
        st.subheader("Historial de Alineaciones")

        # Solo las alineaciones de los clientes accesibles (filtrado en el servidor)
        nits_alin = [str(c).strip() for c in clientes_acceso]
        if len(nits_alin) == 1:
            df_alineaciones = leer_filtrado(SHEET_ALINEACIONES, eq={'nit_cliente': nits_alin[0]})
        else:
            df_alineaciones = leer_filtrado(SHEET_ALINEACIONES, in_=('nit_cliente', nits_alin))

        if not df_alineaciones.empty:
            # Filtrar por clientes accesibles
            df_alineaciones = filtrar_por_clientes(df_alineaciones, 'nit_cliente', clientes_acceso)

            if not df_alineaciones.empty:
                # Filtro por placa
                placas_disponibles = ['Todas'] + list(df_alineaciones['placa_vehiculo'].unique())
                filtro_placa = st.selectbox("Filtrar por Vehículo", options=placas_disponibles, key="filtro_alineacion_placa")

                if filtro_placa != 'Todas':
                    df_alineaciones = df_alineaciones[df_alineaciones['placa_vehiculo'] == filtro_placa]

                columnas_mostrar = ['id_alineacion', 'fecha', 'placa_vehiculo', 'kilometraje', 'observaciones', 'usuario_registro']
                columnas_disponibles = [col for col in columnas_mostrar if col in df_alineaciones.columns]

                st.dataframe(df_alineaciones[columnas_disponibles].sort_values('id_alineacion', ascending=False), use_container_width=True, hide_index=True)
            else:
                st.info("No hay alineaciones registradas para tus clientes")
        else:
            st.info("No hay alineaciones registradas")

def rotacion_completa():
    """Función para realizar rotación completa de llantas en un vehículo"""

    mostrar_aviso('rotacion')

    # Vehículos: tabla pequeña en caché. Las llantas se consultan en el servidor
    # cuando ya se eligió el vehículo.
    df_vehiculos = leer_hoja(SHEET_VEHICULOS)
    df_vehiculos = filtrar_por_clientes(df_vehiculos, 'nit_cliente', nits_servicios())

    if df_vehiculos.empty:
        st.warning("⚠️ No hay vehículos registrados para tus clientes")
        return

    # Solo vehículos activos
    if 'estado' in df_vehiculos.columns:
        df_vehiculos_activos = df_vehiculos[df_vehiculos['estado'] == 'activo']
    else:
        df_vehiculos_activos = df_vehiculos

    if df_vehiculos_activos.empty:
        st.warning("⚠️ No hay vehículos activos disponibles")
        return

    # Campos de orden de trabajo y planilla
    col_ot1, col_ot2 = st.columns(2)
    with col_ot1:
        orden_trabajo = st.text_input("📋 Orden de Trabajo", placeholder="Ej: OT-2024-001", key="rot_ot")
    with col_ot2:
        planilla = st.text_input("📄 Planilla", placeholder="Número de planilla", key="rot_planilla")

    st.divider()

    # Seleccionar vehículo
    textos_rot = etiquetas(df_vehiculos_activos, 'placa_vehiculo',
                           lambda f: f"{f['placa_vehiculo']} - {f.get('marca', '')}")
    placa_vehiculo = st.selectbox(
        "🚛 Seleccionar Vehículo",
        options=df_vehiculos_activos['placa_vehiculo'].values,
        format_func=lambda x: textos_rot.get(x, x),
        key="rot_placa"
    )

    # Obtener datos del vehículo
    vehiculo_data = df_vehiculos_activos[df_vehiculos_activos['placa_vehiculo'] == placa_vehiculo].iloc[0]
    nit_cliente = vehiculo_data['nit_cliente']
    marca_rot = vehiculo_data.get('marca', '')
    linea_rot = vehiculo_data.get('linea', '')
    tipologia_rot = vehiculo_data.get('tipologia', '')

    km_act, fecha_km_act = km_actual_vehiculo(placa_vehiculo)
    st.info(f"🚛 Vehículo: **{placa_vehiculo}** | {marca_rot} {linea_rot} | Tipología: **{tipologia_rot}** | "
            f"{texto_km_actual(km_act, fecha_km_act)}")

    # Llantas montadas en este vehículo (filtradas en el servidor, datos frescos)
    col_pos = 'posicion_actual'
    llantas_vehiculo = leer_filtrado(SHEET_LLANTAS, COLS_LLANTA_SERVICIOS,
                                     eq={'disponibilidad': 'al_piso', 'placa_actual': str(placa_vehiculo)})
    llantas_vehiculo = filtrar_por_clientes(llantas_vehiculo, 'nit_cliente', obtener_clientes_accesibles())

    if llantas_vehiculo.empty:
        st.warning(f"⚠️ No hay llantas montadas en el vehículo {placa_vehiculo}")
        return

    if len(llantas_vehiculo) < 2:
        st.warning("⚠️ Se necesitan al menos 2 llantas montadas para realizar una rotación")
        return

    # Kilometraje
    kilometraje = st.number_input("📏 Kilometraje actual del vehículo", min_value=0, value=0, key="rot_km")
    error_km = error_km_vehiculo(placa_vehiculo, kilometraje, datetime.now().date(), km_act, fecha_km_act)
    if error_km:
        st.error(f"⚠️ {error_km}")

    st.divider()
    st.subheader("📍 Asignar nuevas posiciones")
    st.caption("Ingresa la nueva posición para cada llanta. Deja igual si no se mueve.")

    # Normalizar posiciones actuales (evita "nan" cuando no hay posición guardada)
    nuevas_posiciones = {}
    posiciones_actuales = {}
    for _, row in llantas_vehiculo.iterrows():
        id_ll = str(row['id_llanta'])
        pos_raw = row.get(col_pos, '')
        if pd.isna(pos_raw) or str(pos_raw).strip().lower() in ('nan', ''):
            pos_actual = ''
        else:
            try:
                pos_actual = str(int(float(pos_raw)))
            except (ValueError, TypeError):
                pos_actual = str(pos_raw).strip()
        posiciones_actuales[id_ll] = pos_actual

    # Crear inputs para cada llanta
    cols_header = st.columns([2, 2, 1, 2, 2])
    cols_header[0].write("**ID Llanta**")
    cols_header[1].write("**Marca / Dim.**")
    cols_header[2].write("**Km montaje**")
    cols_header[3].write("**Pos. Actual**")
    cols_header[4].write("**Nueva Posición**")

    for _, row in llantas_vehiculo.iterrows():
        id_ll = str(row['id_llanta'])
        pos_actual = posiciones_actuales[id_ll]
        marca = row.get('marca_llanta', '')
        dimension = row.get('dimension', '')
        km_raw = row.get('km_ultimo_montaje', None)
        try:
            km_txt = f"{int(float(km_raw)):,}" if pd.notna(km_raw) and str(km_raw).strip().lower() != 'nan' else 'N/A'
        except (ValueError, TypeError):
            km_txt = 'N/A'

        cols = st.columns([2, 2, 1, 2, 2])
        cols[0].write(f"`{id_ll}`")
        cols[1].write(f"{marca} {dimension}")
        cols[2].write(km_txt)
        cols[3].write(f"**{pos_actual}**" if pos_actual else "⚠️ *sin pos.*")
        nueva_pos = cols[4].text_input(
            "Nueva pos.", value=pos_actual, key=f"rot_pos_{id_ll}",
            label_visibility="collapsed"
        )
        nuevas_posiciones[id_ll] = nueva_pos.strip()

    # Operario
    operarios_disponibles = obtener_operarios_cliente(nit_cliente)
    st.divider()
    if operarios_disponibles:
        operario = st.selectbox("👷 Operario", options=operarios_disponibles, key="rot_operario")
    else:
        operario = st.text_input("👷 Operario", placeholder="No hay operarios asignados", key="rot_operario_txt")

    # Validar que haya al menos un cambio
    hay_cambio = any(
        nuevas_posiciones[id_ll] != posiciones_actuales[id_ll]
        for id_ll in posiciones_actuales
    )

    # Validar duplicados en nuevas posiciones
    pos_nuevas_list = [v for v in nuevas_posiciones.values() if v]
    hay_duplicados = len(pos_nuevas_list) != len(set(pos_nuevas_list))

    if hay_duplicados:
        st.error("⚠️ Hay posiciones duplicadas en la asignación. Cada llanta debe tener una posición única.")

    if not hay_cambio:
        st.warning("⚠️ No hay cambios de posición. Modifica al menos una posición para registrar la rotación.")

    if st.button("🔄 Ejecutar Rotación", type="primary", key="rot_btn_ejecutar", disabled=(not hay_cambio or hay_duplicados)):
        if kilometraje <= 0:
            st.error("Debes ingresar el kilometraje actual del vehículo")
        elif error_km:
            st.error(f"⚠️ {error_km}")
        else:
            cambios = [{'id_llanta': id_ll, 'posicion_nueva': nueva_pos}
                       for id_ll, nueva_pos in nuevas_posiciones.items()
                       if nueva_pos != posiciones_actuales[id_ll]]

            # Todo en la base de datos y en una sola transacción: mueve las
            # llantas (sin chocar al intercambiar posiciones), verifica que no
            # queden posiciones repetidas y crea los servicios (_S) y
            # movimientos (_M). Si algo falla no se guarda nada.
            try:
                res = llamar_funcion('sill_rotar_llantas', {
                    'p_placa': str(placa_vehiculo),
                    'p_kilometraje': kilometraje,
                    'p_cambios': cambios,
                    'p_orden_trabajo': orden_trabajo or '',
                    'p_planilla': planilla or '',
                    'p_operario': operario or '',
                    'p_usuario': st.session_state.get('usuario', 'sistema'),
                    'p_fecha': datetime.now().date().isoformat(),
                })
            except ErrorOperacion as e:
                st.error(f"⚠️ No se pudo completar la rotación: {e}")
                st.stop()
            llantas_rotadas = (res or {}).get('rotadas', [])

            resumen = " | ".join([f"{ll['id_llanta']}: {ll['pos_anterior']}→{ll['pos_nueva']}" for ll in llantas_rotadas])
            avisar_y_recargar('rotacion', f"✅ Rotación completada en {placa_vehiculo}: {len(llantas_rotadas)} llanta(s) rotadas  \n📋 {resumen}",
                              limpiar=['rot_km'] + [f"rot_pos_{id_ll}" for id_ll in nuevas_posiciones])


# ============= FUNCIÓN: SERVICIOS INTEGRADOS (WRAPPER CON TABS) =============
def servicios_integrados():
    """Función principal que centraliza todos los servicios en tabs"""

    st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/megallanta-logo.png", width=200)
    st.header("🛠️ Servicios")

    if not verificar_permiso(3):
        return

    # Un solo filtro de cliente para todas las pestañas de servicios
    st.session_state['_srv_cliente_nit'] = selector_cliente("srv_filtro_cliente")

    tab_srv, tab_montaje, tab_desmontaje, tab_alineacion, tab_rotacion = pestanas([
        "🛠️ Registro de Servicio",
        "🔧 Montaje",
        SECCION_DESMONTAJE,
        "📐 Alineación",
        "🔄 Rotación Completa"
    ], key="sec_servicios")

    if tab_srv:
        registrar_servicios(embedded=True)

    if tab_montaje:
        montaje_llantas(embedded=True)

    if tab_desmontaje:
        desmontaje_llantas(embedded=True)

    if tab_alineacion:
        registrar_alineacion(embedded=True)

    if tab_rotacion:
        rotacion_completa()


# Reporte de Power BI que se muestra en "Reportes y Análisis". Se configura
# con la variable POWERBI_EMBED en Railway (o aquí mismo): puede ser el enlace
# (https://app.powerbi.com/view?r=...) o el código <iframe ...> completo.
POWERBI_EMBED = ""
ALTO_REPORTE = 820

def reportes():
    """Reportes y análisis: muestra el reporte de Power BI insertado."""

    st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/megallanta-logo.png", width=200)
    st.header("📊 Reportes y Análisis")

    embed = (leer_config("POWERBI_EMBED") or POWERBI_EMBED).strip()
    if not embed:
        st.info("📊 Aquí se verán los reportes de Power BI. Todavía no se ha configurado el reporte.")
        return
    if embed.startswith('<'):
        components.html(embed, height=ALTO_REPORTE, scrolling=True)
    else:
        components.iframe(embed, height=ALTO_REPORTE, scrolling=True)


# ============= SUBIR / EXPORTAR DATOS =============
# Tablas que se pueden exportar: (tabla, columna de cliente, columna de fecha real)
# Servicios y movimientos no tienen NIT: se filtran por las llantas del cliente.
TABLAS_EXPORTAR = {
    "Servicios":    (SHEET_SERVICIOS, None, 'fecha_dt'),
    "Movimientos":  (SHEET_MOVIMIENTOS, None, None),
    "Llantas":      (SHEET_LLANTAS, 'nit_cliente', None),
    "Vehículos":    (SHEET_VEHICULOS, 'nit_cliente', None),
    "Alineaciones": (SHEET_ALINEACIONES, 'nit_cliente', 'fecha_dt'),
    "Clientes":     (SHEET_CLIENTES, 'nit', None),
}

def subir_exportar_datos():
    """Un solo menú para cargar datos (solo administrador) y exportarlos."""
    st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/megallanta-logo.png", width=200)
    st.header("📤 Subir / Exportar Datos")

    if st.session_state.get('nivel') in (1, 2):
        tab_exportar, tab_subir = pestanas(["📥 Exportar", "📤 Subir CSV"], key="sec_datos")
    else:
        tab_exportar, tab_subir = True, False

    if tab_exportar:
        exportar_datos()
    if tab_subir:
        subir_datos_csv(embedded=True)

def exportar_datos():
    """
    Exporta una tabla a CSV filtrada por cliente y rango de fechas (por defecto
    los últimos 12 meses). El administrador puede exportar todo el historial.
    Los datos se leen por partes y el archivo se arma poco a poco, para no
    cargar la tabla completa en memoria.
    """
    st.subheader("📥 Exportar Datos")
    st.caption("Descarga los datos en CSV. Para reportes usa **Reportes y Análisis** (Power BI).")
    es_admin = st.session_state.get('nivel') == 1

    col1, col2 = st.columns(2)
    with col1:
        tabla = st.selectbox("Datos", options=list(TABLAS_EXPORTAR.keys()), key="exp_tabla")
    with col2:
        nit = selector_cliente("exp_cliente", label="Cliente")
    nombre_hoja, col_nit, col_fecha = TABLAS_EXPORTAR[tabla]
    con_fechas = tabla in ("Servicios", "Movimientos", "Alineaciones")

    todo = False
    desde = hasta = None
    if con_fechas:
        if es_admin:
            todo = st.checkbox("Todo el historial (sin rango de fechas)", key="exp_todo")
        if not todo:
            col3, col4 = st.columns(2)
            with col3:
                desde = st.date_input("Desde", value=(datetime.now() - pd.Timedelta(days=365)).date(), key="exp_desde")
            with col4:
                hasta = st.date_input("Hasta", value=datetime.now().date(), key="exp_hasta")

    filtros = {'tabla': tabla, 'nits': tuple(nits_consulta(nit)), 'desde': desde, 'hasta': hasta}
    if st.button("⚙️ Preparar archivo", type="primary", key="exp_preparar"):
        st.session_state.pop('_exp_archivo', None)
        try:
            datos, filas = armar_csv_exportacion(nombre_hoja, col_nit, col_fecha, filtros,
                                                 todos_los_clientes=es_admin and nit is None)
        except Exception as e:
            st.error(f"❌ No se pudo preparar el archivo: {mensaje_error(e)}")
            datos, filas = None, 0
        if datos is not None:
            sufijo = '' if nit is None else f"_{nit}"
            st.session_state['_exp_archivo'] = {
                'filtros': filtros, 'datos': datos, 'filas': filas,
                'nombre': f"{tabla.lower().replace('í', 'i')}{sufijo}_{datetime.now().strftime('%Y%m%d')}.csv"}

    archivo = st.session_state.get('_exp_archivo')
    if archivo and archivo['filtros'] == filtros:
        if archivo['filas'] == 0:
            st.info("No hay datos con estos filtros")
        else:
            st.success(f"Archivo listo: {archivo['filas']:,} filas")
            st.download_button(f"💾 Descargar {archivo['nombre']}", data=archivo['datos'],
                               file_name=archivo['nombre'], mime='text/csv', key="exp_descargar")

def armar_csv_exportacion(nombre_hoja, col_nit, col_fecha, filtros, todos_los_clientes=False):
    """Lee la tabla por partes y arma el CSV. Retorna (bytes, número de filas)."""
    nits = list(filtros['nits'])
    if not nits:
        return b'', 0
    desde, hasta = filtros.get('desde'), filtros.get('hasta')
    rango = None
    if col_fecha and (desde or hasta):
        rango = {col_fecha: (desde.isoformat() if desde else None, hasta.isoformat() if hasta else None)}

    # Filtro por cliente
    eq, in_ = None, None
    if col_nit and not todos_los_clientes:
        if len(nits) == 1:
            eq = {col_nit: nits[0]}
        else:
            in_ = (col_nit, nits)
    elif col_nit is None and not todos_los_clientes:
        # Servicios / movimientos: por las llantas de los clientes
        df_ll = llantas_de_clientes(nits, 'id_llanta,nit_cliente')
        ids = df_ll['id_llanta'].astype(str).tolist() if not df_ll.empty else []
        if not ids:
            return b'', 0
        in_ = ('id_llanta', ids)

    partes, columnas, filas = [], None, 0
    aviso = st.empty()
    aviso.info("Leyendo datos...")
    for df in leer_por_partes(nombre_hoja, eq=eq, in_=in_, rango=rango):
        if col_fecha is None and nombre_hoja == SHEET_MOVIMIENTOS and (desde or hasta):
            # La vista de movimientos no tiene fecha_dt: el rango se aplica aquí
            fechas = df['fecha'].apply(parsear_fecha)
            dentro = fechas.apply(lambda f: f is not None and (not desde or f >= desde) and (not hasta or f <= hasta))
            df = df[dentro]
        if df.empty:
            continue
        if columnas is None:
            columnas = list(df.columns)
        partes.append(df.reindex(columns=columnas).to_csv(index=False, header=not partes))
        filas += len(df)
        aviso.info(f"Leyendo datos... {filas:,} filas")
    aviso.empty()
    return ''.join(partes).encode('utf-8-sig'), filas

# ============= FUNCIÓN: MI PERFIL =============
def mi_perfil():
    """Permite a cualquier usuario editar su propio perfil"""

    st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/megallanta-logo.png", width=200)
    st.header("👤 Mi Perfil")

    usuario_actual = st.session_state.get('usuario', '')

    # Leer datos del usuario actual
    df_usuarios = leer_hoja(SHEET_USUARIOS)
    usuario_data = df_usuarios[df_usuarios['usuario'] == usuario_actual]

    if usuario_data.empty:
        st.error("Error al cargar datos del usuario")
        return

    usuario_data = usuario_data.iloc[0]

    st.subheader("Editar mis datos")
    mostrar_aviso('perfil')

    col1, col2 = st.columns(2)

    with col1:
        nuevo_usuario = st.text_input("Nombre de Usuario", value=usuario_data.get('usuario', ''), key="mi_perfil_usuario")
        nuevo_nombre = st.text_input("Nombre Completo", value=usuario_data.get('nombre', ''), key="mi_perfil_nombre")

    with col2:
        nueva_password = st.text_input("Nueva Contraseña (dejar vacío para mantener)", type="password", key="mi_perfil_password")
        confirmar_password = st.text_input("Confirmar Contraseña", type="password", key="mi_perfil_confirmar")

    st.info(f"**Nivel de acceso:** {usuario_data.get('nivel', '')} - No modificable")

    if st.button("💾 Guardar Cambios", key="guardar_mi_perfil", type="primary"):
        if not nuevo_usuario:
            st.error("El nombre de usuario no puede estar vacío")
        elif not nuevo_nombre:
            st.error("El nombre completo no puede estar vacío")
        elif nueva_password and nueva_password != confirmar_password:
            st.error("Las contraseñas no coinciden")
        else:
            df_todos = leer_hoja(SHEET_USUARIOS)

            # Verificar que el nuevo nombre de usuario no exista (si cambió)
            if nuevo_usuario != usuario_actual:
                if existe_valor(df_todos, 'usuario', nuevo_usuario):
                    st.error("Este nombre de usuario ya existe")
                    st.stop()

            # Actualizar datos
            df_todos.loc[df_todos['usuario'] == usuario_actual, 'usuario'] = nuevo_usuario
            df_todos.loc[df_todos['usuario'] == nuevo_usuario, 'nombre'] = nuevo_nombre

            # Solo actualizar contraseña si se proporcionó una nueva
            if nueva_password:
                df_todos.loc[df_todos['usuario'] == nuevo_usuario, 'password_hash'] = nueva_password

            escribir_hoja(SHEET_USUARIOS, df_todos)

            # Actualizar session_state con los nuevos datos
            st.session_state['usuario'] = nuevo_usuario
            st.session_state['nombre'] = nuevo_nombre

            avisar_y_recargar('perfil', "✅ Perfil actualizado con éxito")

def operarios_del_supervisor(df_usuarios):
    """Operarios (nivel 3) cuyos clientes están todos asignados al supervisor actual."""
    mis_clientes = {str(c).strip() for c in obtener_clientes_accesibles()}
    if df_usuarios.empty or not mis_clientes:
        return df_usuarios.iloc[0:0]

    def a_cargo(fila):
        try:
            nivel = int(fila.get('nivel'))
        except (TypeError, ValueError):
            return False
        clientes = {c.strip() for c in limpiar_clientes_asignados(fila.get('clientes_asignados', '')).split(',') if c.strip()}
        return nivel == 3 and bool(clientes) and clientes <= mis_clientes

    return df_usuarios[df_usuarios.apply(a_cargo, axis=1)]


def _selector_clientes_supervisor(key, actuales=None):
    """Multiselect con solo los clientes asignados al supervisor actual."""
    mis_clientes = [str(c).strip() for c in obtener_clientes_accesibles()]
    df_cli = leer_hoja(SHEET_CLIENTES)
    nombres = {}
    if not df_cli.empty:
        nombres = dict(zip(df_cli['nit'].astype(str).str.strip(), df_cli['nombre_cliente']))
    por_defecto = [c for c in (actuales or []) if c in mis_clientes]
    if not por_defecto and len(mis_clientes) == 1:
        por_defecto = mis_clientes
    elegidos = st.multiselect("Clientes del operario", options=mis_clientes, default=por_defecto,
                              format_func=lambda n: f"{nombres.get(n, 'NIT')} - {n}", key=key)
    return [str(c) for c in elegidos]


def crear_operario_supervisor():
    """Supervisor: crea operarios (nivel 3) solo para sus clientes."""
    st.subheader("Crear operario")
    st.caption("El usuario se crea con nivel 3 (Operario) y solo puede tener clientes que tú tienes asignados.")
    mostrar_aviso('crear_operario')

    col1, col2 = st.columns(2)
    with col1:
        nuevo_usuario = st.text_input("Nombre de Usuario", key="sup_crear_usuario")
        nuevo_nombre = st.text_input("Nombre Completo", key="sup_crear_nombre")
    with col2:
        nueva_password = st.text_input("Contraseña", type="password", key="sup_crear_password")
        confirmar = st.text_input("Confirmar Contraseña", type="password", key="sup_crear_confirmar")
    clientes = _selector_clientes_supervisor("sup_crear_clientes")

    if st.button("💾 Crear Operario", key="sup_crear_btn", type="primary"):
        nuevo_usuario, nuevo_nombre = nuevo_usuario.strip(), nuevo_nombre.strip()
        mis_clientes = {str(c).strip() for c in obtener_clientes_accesibles()}
        if not nuevo_usuario or not nuevo_nombre or not nueva_password:
            st.error("Debes completar usuario, nombre y contraseña")
            return
        if nueva_password != confirmar:
            st.error("Las contraseñas no coinciden")
            return
        if not clientes:
            st.error("Debes asignar al menos un cliente")
            return
        if not set(clientes) <= mis_clientes:
            st.error("Solo puedes asignar tus propios clientes")
            return
        df_usuarios = leer_hoja_fresco(SHEET_USUARIOS)
        if existe_valor(df_usuarios, 'usuario', nuevo_usuario):
            st.error("Este nombre de usuario ya existe")
            return
        id_usuario = generar_id_usuario(nuevo_nombre, df_usuarios)
        try:
            insertar_filas(SHEET_USUARIOS, [{
                'id_usuario': id_usuario,
                'usuario': nuevo_usuario,
                'password_hash': nueva_password,
                'nivel': 3,
                'nombre': nuevo_nombre,
                'clientes_asignados': ','.join(clientes),
                'activo': 'Sí',
            }])
        except Exception as e:
            st.error(f"❌ No se pudo crear el operario: {e}")
            return
        avisar_y_recargar('crear_operario', f"✅ Operario {nuevo_usuario} creado con éxito - ID: {id_usuario}",
                          limpiar=['sup_crear_usuario', 'sup_crear_nombre', 'sup_crear_password',
                                   'sup_crear_confirmar', 'sup_crear_clientes'])


def editar_operarios_supervisor():
    """Supervisor: edita usuario, nombre, contraseña, clientes (solo los suyos) y estado de sus operarios."""
    st.subheader("Mis operarios")
    st.caption("Puedes cambiar el nombre de usuario, el nombre completo, la contraseña, los clientes "
               "(solo entre los tuyos) y activar o desactivar a los operarios de tus clientes. "
               "El nivel solo lo cambia un administrador.")
    mostrar_aviso('ed_operario')

    df_usuarios = leer_hoja(SHEET_USUARIOS)
    operarios = operarios_del_supervisor(df_usuarios)
    if operarios.empty:
        st.info("No tienes operarios asignados a tus clientes")
        return

    vista = operarios.reindex(columns=['id_usuario', 'usuario', 'nombre', 'clientes_asignados', 'activo'])
    st.dataframe(vista, use_container_width=True, hide_index=True)

    id_sel = st.selectbox(
        "Seleccionar operario", options=operarios['id_usuario'].tolist(),
        format_func=lambda i: f"[{i}] {operarios.loc[operarios['id_usuario'] == i, 'nombre'].values[0]}",
        key="sup_operario_sel")
    op = operarios[operarios['id_usuario'] == id_sel].iloc[0]
    actuales = [c.strip() for c in limpiar_clientes_asignados(op.get('clientes_asignados', '')).split(',') if c.strip()]

    col1, col2 = st.columns(2)
    with col1:
        edit_usuario = st.text_input("Nombre de Usuario", value=op.get('usuario', ''), key=f"sup_op_usuario_{id_sel}")
        edit_nombre = st.text_input("Nombre Completo", value=op.get('nombre', ''), key=f"sup_op_nombre_{id_sel}")
    with col2:
        edit_password = st.text_input("Nueva Contraseña (dejar vacío para mantener)", type="password",
                                      key=f"sup_op_password_{id_sel}")
        confirmar = st.text_input("Confirmar Contraseña", type="password", key=f"sup_op_confirmar_{id_sel}")
    edit_clientes = _selector_clientes_supervisor(f"sup_op_clientes_{id_sel}", actuales)
    edit_activo = st.checkbox("Operario activo (puede iniciar sesión)", value=op.get('activo', 'Sí') != 'No',
                              key=f"sup_op_activo_{id_sel}")

    if st.button("💾 Guardar Cambios", key="sup_op_guardar", type="primary"):
        edit_usuario, edit_nombre = edit_usuario.strip(), edit_nombre.strip()
        if not edit_usuario or not edit_nombre:
            st.error("El nombre de usuario y el nombre completo no pueden estar vacíos")
            return
        if edit_password and edit_password != confirmar:
            st.error("Las contraseñas no coinciden")
            return
        if not edit_clientes:
            st.error("El operario debe tener al menos un cliente")
            return
        df_todos = leer_hoja_fresco(SHEET_USUARIOS)
        # Se vuelve a comprobar con datos frescos que siga siendo su operario
        if id_sel not in operarios_del_supervisor(df_todos)['id_usuario'].tolist():
            st.error("Este usuario ya no es un operario de tus clientes")
            return
        mis_clientes = {str(c).strip() for c in obtener_clientes_accesibles()}
        if not set(edit_clientes) <= mis_clientes:
            st.error("Solo puedes asignar tus propios clientes")
            return
        otros = df_todos[df_todos['id_usuario'] != id_sel]
        if existe_valor(otros, 'usuario', edit_usuario):
            st.error("Este nombre de usuario ya existe")
            return
        cambios = {'usuario': edit_usuario, 'nombre': edit_nombre,
                   'clientes_asignados': ','.join(edit_clientes),
                   'activo': 'Sí' if edit_activo else 'No'}
        if edit_password:
            cambios['password_hash'] = edit_password
        actualizar_fila(SHEET_USUARIOS, id_sel, cambios)
        avisar_y_recargar('ed_operario', f"✅ Operario {edit_usuario} actualizado",
                          limpiar=[f"sup_op_password_{id_sel}", f"sup_op_confirmar_{id_sel}"])


def gestion_usuarios():
    """Gestión de usuarios: administrador (todo) y supervisor (solo sus operarios)"""

    st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/megallanta-logo.png", width=200)
    st.header("👥 Gestión de Usuarios")

    if st.session_state.get('nivel') == 2:
        tab_editar, tab_crear = pestanas(["✏️ Mis operarios", "➕ Crear operario"], key="sec_operarios")
        if tab_crear:
            crear_operario_supervisor()
        if tab_editar:
            editar_operarios_supervisor()
        return

    if not verificar_permiso(1):
        return
    
    tab1, tab2, tab3 = pestanas(["➕ Crear Usuario", "📋 Ver Usuarios", "✏️ Editar/Eliminar"], key="sec_usuarios")

    if tab1:
        st.subheader("Crear Nuevo Usuario")
        mostrar_aviso('usuario')

        col1, col2 = st.columns(2)

        with col1:
            nuevo_usuario = st.text_input("Nombre de Usuario", key="crear_nuevo_usuario")
            nuevo_nombre = st.text_input("Nombre Completo", key="crear_nombre_completo")

        with col2:
            nueva_password = st.text_input("Contraseña", type="password", key="crear_password")
            nuevo_nivel = st.selectbox("Nivel de Acceso",
                                      options=[1, 2, 3, 4],
                                      format_func=lambda x: f"Nivel {x} - {'Administrador' if x==1 else 'Supervisor' if x==2 else 'Operario' if x==3 else 'Admin Cliente'}",
                                      key="crear_nivel_acceso")

        clientes_seleccionados = ""
        if nuevo_nivel in [2, 3, 4]:
            nivel_nombre = 'Supervisor' if nuevo_nivel == 2 else 'Operario' if nuevo_nivel == 3 else 'Admin Cliente'
            st.write(f"**Asignar Clientes para {nivel_nombre}**")
            df_clientes = leer_hoja(SHEET_CLIENTES)
            if not df_clientes.empty:
                clientes_opciones = st.multiselect(
                    "Seleccionar Clientes",
                    options=df_clientes['nit'].values,
                    format_func=lambda x: f"{df_clientes[df_clientes['nit']==x]['nombre_cliente'].values[0]} - {x}",
                    key="crear_clientes_asignados"
                )
                clientes_seleccionados = ','.join([str(c) for c in clientes_opciones])

        if st.button("💾 Crear Usuario", type="primary"):
            if not nuevo_usuario or not nueva_password or not nuevo_nombre:
                st.error("Debes completar todos los campos")
            elif nuevo_nivel in [2, 3, 4] and not clientes_seleccionados:
                st.error(f"Debes asignar al menos un cliente para este nivel de usuario")
            else:
                # Leer datos frescos SIN caché para verificar duplicados
                df_usuarios = leer_hoja_fresco(SHEET_USUARIOS)

                if existe_valor(df_usuarios, 'usuario', nuevo_usuario):
                    st.error("Este nombre de usuario ya existe")
                else:
                    # Generar ID de usuario automático
                    id_usuario = generar_id_usuario(nuevo_nombre, df_usuarios)

                    nuevo_user = pd.DataFrame([{
                        'id_usuario': id_usuario,
                        'usuario': nuevo_usuario,
                        'password_hash': nueva_password,
                        'nivel': nuevo_nivel,
                        'nombre': nuevo_nombre,
                        'clientes_asignados': clientes_seleccionados,
                        'activo': 'Sí',
                    }])

                    df_usuarios = pd.concat([df_usuarios, nuevo_user], ignore_index=True)
                    escribir_hoja(SHEET_USUARIOS, df_usuarios)
                    avisar_y_recargar('usuario', f"✅ Usuario {nuevo_usuario} creado con éxito - ID: {id_usuario}",
                                      limpiar=['crear_nuevo_usuario', 'crear_nombre_completo', 'crear_password'])
    
    if tab2:
        df_usuarios = leer_hoja(SHEET_USUARIOS)
        df_clientes = leer_hoja(SHEET_CLIENTES)
        
        for idx, row in df_usuarios.iterrows():
            desactivado = " 🔒 (desactivado)" if row.get('activo', 'Sí') == 'No' else ""
            with st.expander(f"👤 {row.get('nombre', 'N/A')} - Nivel {row.get('nivel', 'N/A')}{desactivado}"):
                st.write(f"**ID Usuario:** {row.get('id_usuario', 'N/A')}")
                st.write(f"**Usuario:** {row.get('usuario', 'N/A')}")
                st.write(f"**Estado:** {'🟢 Activo' if row.get('activo', 'Sí') != 'No' else '🔒 Desactivado'}")
                nivel = row.get('nivel', 0)
                st.write(f"**Nivel:** {nivel} - {'Administrador' if nivel==1 else 'Supervisor' if nivel==2 else 'Operario' if nivel==3 else 'Admin Cliente'}")
                
                clientes_asignados = row.get('clientes_asignados', '')
                if nivel in [2, 3, 4] and clientes_asignados and pd.notna(clientes_asignados):
                    clientes_nits = str(clientes_asignados).split(',')
                    nombres_clientes = []
                    for nit in clientes_nits:
                        if nit and existe_valor(df_clientes, 'nit', nit):
                            cliente_row = df_clientes[df_clientes['nit'].astype(str) == str(nit)]
                            if not cliente_row.empty:
                                nombre = cliente_row['nombre_cliente'].values[0]
                                nombres_clientes.append(f"{nombre} ({nit})")
                    if nombres_clientes:
                        st.write(f"**Clientes Asignados:** {', '.join(nombres_clientes)}")
        
        st.info("""
        **Niveles de Usuario:**
        - **Nivel 1 (Administrador)**: Acceso total al sistema
        - **Nivel 2 (Supervisor)**: Vehículos, Llantas, Montaje, Servicios, Desmontaje, Reportes, Editar datos (solo clientes asignados)
        - **Nivel 3 (Operario)**: Llantas, Montaje, Servicios, Desmontaje, Reportes - Solo registrar, NO editar (solo clientes asignados)
        - **Nivel 4 (Admin Cliente)**: Vehículos, Llantas, Estado, Montaje, Servicios, Desmontaje, Reportes, Editar (solo clientes asignados, NO gestión de clientes)
        """)

    if tab3:
        st.subheader("Editar o Eliminar Usuario")
        mostrar_aviso('ed_usuario')

        df_usuarios = leer_hoja(SHEET_USUARIOS)
        df_clientes = leer_hoja(SHEET_CLIENTES)

        if not df_usuarios.empty:
            usuario_editar = st.selectbox(
                "Seleccionar Usuario",
                options=df_usuarios['usuario'].values,
                format_func=lambda x: f"[{df_usuarios[df_usuarios['usuario']==x]['id_usuario'].values[0] if 'id_usuario' in df_usuarios.columns and pd.notna(df_usuarios[df_usuarios['usuario']==x]['id_usuario'].values[0]) else 'Sin ID'}] {df_usuarios[df_usuarios['usuario']==x]['nombre'].values[0]} ({x}) - Nivel {df_usuarios[df_usuarios['usuario']==x]['nivel'].values[0]}",
                key="select_usuario_editar"
            )

            usuario_data = df_usuarios[df_usuarios['usuario'] == usuario_editar].iloc[0]

            # No permitir editar el propio usuario admin que está logueado
            if usuario_editar == st.session_state.get('usuario'):
                st.warning("⚠️ No puedes editar tu propio usuario mientras estás conectado")
            else:
                st.write("**Datos del Usuario:**")

                # Mostrar ID de usuario (no editable)
                id_usuario_actual = usuario_data.get('id_usuario', 'Sin ID')
                st.info(f"🆔 **ID Usuario:** {id_usuario_actual} (no editable)")

                col1, col2 = st.columns(2)

                with col1:
                    edit_usuario = st.text_input("Nombre de Usuario", value=usuario_data.get('usuario', ''), key="edit_usuario_nombre")
                    edit_nombre = st.text_input("Nombre Completo", value=usuario_data.get('nombre', ''), key="edit_nombre_usuario")

                with col2:
                    edit_password = st.text_input("Nueva Contraseña (dejar vacío para mantener)", type="password", key="edit_password_usuario")
                    niveles = [1, 2, 3, 4]
                    nivel_actual = int(usuario_data.get('nivel', 3)) if pd.notna(usuario_data.get('nivel')) else 3
                    nivel_idx = niveles.index(nivel_actual) if nivel_actual in niveles else 2
                    edit_nivel = st.selectbox(
                        "Nivel de Acceso",
                        options=niveles,
                        index=nivel_idx,
                        format_func=lambda x: f"Nivel {x} - {'Administrador' if x==1 else 'Supervisor' if x==2 else 'Operario' if x==3 else 'Admin Cliente'}",
                        key="edit_nivel_usuario"
                    )

                edit_activo = st.checkbox(
                    "Usuario activo (puede iniciar sesión)",
                    value=usuario_data.get('activo', 'Sí') != 'No',
                    key=f"edit_activo_usuario_{usuario_editar}",
                    help="Desmárcalo para bloquear la entrada sin borrar el usuario "
                         "(p. ej. un empleado que sale temporalmente). Se puede volver a activar.")

                # Asignar clientes si el nivel lo requiere
                edit_clientes = ""
                if edit_nivel in [2, 3, 4]:
                    nivel_nombre = 'Supervisor' if edit_nivel == 2 else 'Operario' if edit_nivel == 3 else 'Admin Cliente'
                    st.write(f"**Asignar Clientes para {nivel_nombre}**")
                    if not df_clientes.empty:
                        # Obtener clientes actuales asignados
                        clientes_actuales = []
                        clientes_asignados_str = usuario_data.get('clientes_asignados', '')
                        if clientes_asignados_str and pd.notna(clientes_asignados_str) and isinstance(clientes_asignados_str, str):
                            clientes_actuales = [c.strip() for c in clientes_asignados_str.split(',') if c.strip()]

                        clientes_opciones_edit = st.multiselect(
                            "Seleccionar Clientes",
                            options=df_clientes['nit'].values,
                            default=[c for c in clientes_actuales if c in df_clientes['nit'].values],
                            format_func=lambda x: f"{df_clientes[df_clientes['nit']==x]['nombre_cliente'].values[0]} - {x}",
                            key="edit_clientes_usuario"
                        )
                        edit_clientes = ','.join([str(c) for c in clientes_opciones_edit])

                col_btn1, col_btn2 = st.columns(2)

                with col_btn1:
                    if st.button("💾 Guardar Cambios", key="guardar_usuario", type="primary"):
                        if not edit_usuario:
                            st.error("El nombre de usuario no puede estar vacío")
                        elif not edit_nombre:
                            st.error("El nombre completo no puede estar vacío")
                        elif edit_nivel in [2, 3, 4] and not edit_clientes:
                            st.error("Debes asignar al menos un cliente para este nivel")
                        else:
                            df_todos = leer_hoja(SHEET_USUARIOS)

                            # Verificar que el nuevo nombre de usuario no exista (si cambió)
                            if edit_usuario != usuario_editar:
                                if existe_valor(df_todos, 'usuario', edit_usuario):
                                    st.error("Este nombre de usuario ya existe")
                                    st.stop()

                            # Actualizar todos los campos incluyendo el nombre de usuario
                            df_todos.loc[df_todos['usuario'] == usuario_editar, 'usuario'] = edit_usuario
                            df_todos.loc[df_todos['usuario'] == edit_usuario, 'nombre'] = edit_nombre
                            df_todos.loc[df_todos['usuario'] == edit_usuario, 'nivel'] = edit_nivel
                            df_todos.loc[df_todos['usuario'] == edit_usuario, 'clientes_asignados'] = edit_clientes
                            df_todos.loc[df_todos['usuario'] == edit_usuario, 'activo'] = 'Sí' if edit_activo else 'No'

                            # Solo actualizar contraseña si se proporcionó una nueva
                            if edit_password:
                                df_todos.loc[df_todos['usuario'] == edit_usuario, 'password_hash'] = edit_password

                            escribir_hoja(SHEET_USUARIOS, df_todos)
                            avisar_y_recargar('ed_usuario', "✅ Usuario actualizado con éxito")

                with col_btn2:
                    if st.button("🗑️ Eliminar Usuario", key="eliminar_usuario"):
                        df_todos = leer_hoja(SHEET_USUARIOS)
                        df_todos = df_todos[df_todos['usuario'] != usuario_editar]
                        escribir_hoja(SHEET_USUARIOS, df_todos)
                        avisar_y_recargar('ed_usuario', "✅ Usuario eliminado con éxito")
        else:
            st.info("No hay usuarios registrados")

def main():
    """Función principal del sistema"""
    
    # Solo una vez por sesión (antes leía la tabla usuarios en cada recarga)
    if not st.session_state.get('_datos_inicializados'):
        inicializar_datos()
        st.session_state['_datos_inicializados'] = True

    if 'logged_in' not in st.session_state:
        st.session_state['logged_in'] = False
    
    if not st.session_state['logged_in']:
        login()
        return
    
    with st.sidebar:
        st.image("https://elchorroco.wordpress.com/wp-content/uploads/2025/10/logo-sill.jpg", use_container_width=True)
        
        st.markdown("""
            <div style="background-color: #272F59; padding: 15px; border-radius: 10px; margin-bottom: 20px;">
                <h2 style="color: white; text-align: center; margin: 0;">Sistema Integrado de Llantas</h2>
            </div>
        """, unsafe_allow_html=True)
        
        st.write(f"**Usuario:** {st.session_state['nombre']}")
        st.write(f"**Nivel:** {st.session_state['nivel']}")
        
        st.divider()
        
        st.subheader("¿Qué quieres hacer hoy?")

        nivel_usuario = st.session_state['nivel']

        # Menú base para todos los usuarios
        opciones_menu = {}

        # Nivel 1 (Admin): Acceso total
        if nivel_usuario == 1:
            opciones_menu = {
                "👤 Gestión de Clientes": "clientes",
                "🚛 Gestión de Vehículos": "vehiculos",
                "⚙️ Gestión de Llantas": "llantas",
                "🔍 Estado de Llantas": "estado_llantas",
                "🛠️ Servicios": "servicios_integrados",
                "📊 Reportes y Análisis": "reportes",
                "📤 Subir / Exportar Datos": "datos",
                "✏️ Editar/Eliminar Datos": "editar_datos",
                "👥 Gestión de Usuarios": "usuarios",
                "🔑 Mi Perfil": "mi_perfil"
            }
        # Nivel 2 (Supervisor): Vehículos, Llantas, Servicios, Reportes, Editar
        elif nivel_usuario == 2:
            opciones_menu = {
                "🚛 Gestión de Vehículos": "vehiculos",
                "⚙️ Gestión de Llantas": "llantas",
                "🔍 Estado de Llantas": "estado_llantas",
                "🛠️ Servicios": "servicios_integrados",
                "📊 Reportes y Análisis": "reportes",
                "📤 Subir / Exportar Datos": "datos",
                "✏️ Editar/Eliminar Datos": "editar_datos",
                "👥 Mis Operarios": "usuarios",
                "🔑 Mi Perfil": "mi_perfil"
            }
        # Nivel 3 (Operario): Llantas, Servicios, Reportes (solo ver, no editar)
        elif nivel_usuario == 3:
            opciones_menu = {
                "⚙️ Gestión de Llantas": "llantas",
                "🔍 Estado de Llantas": "estado_llantas",
                "🛠️ Servicios": "servicios_integrados",
                "📊 Reportes y Análisis": "reportes",
                "📥 Exportar Datos": "datos",
                "🔑 Mi Perfil": "mi_perfil"
            }
        # Nivel 4 (Admin Cliente): Vehículos, Llantas, Estado, Servicios, Reportes, Editar (NO clientes)
        elif nivel_usuario == 4:
            opciones_menu = {
                "🚛 Gestión de Vehículos": "vehiculos",
                "⚙️ Gestión de Llantas": "llantas",
                "🔍 Estado de Llantas": "estado_llantas",
                "🛠️ Servicios": "servicios_integrados",
                "📊 Reportes y Análisis": "reportes",
                "📥 Exportar Datos": "datos",
                "✏️ Editar/Eliminar Datos": "editar_datos",
                "🔑 Mi Perfil": "mi_perfil"
            }

        opcion = st.radio("Menú Principal", list(opciones_menu.keys()), label_visibility="collapsed")
        
        st.divider()
        
        if st.button("🚪 Cerrar Sesión", use_container_width=True):
            st.session_state.clear()
            st.rerun()
        
        st.divider()
        
        with st.expander("ℹ️ Información de Permisos"):
            if st.session_state['nivel'] == 1:
                st.success("✅ Acceso Total al Sistema")
            elif st.session_state['nivel'] == 2:
                st.info("✅ Vehículos, Llantas, Servicios (Montaje, Desmontaje, Alineación, Rotación), Aprobar reencauches, Precios y reencauches (bandas) de llantas, Reportes, Subir CSV y Exportar (sus clientes), Editar datos, Mis operarios (crear y editar, solo con sus clientes), Mi Perfil\n❌ Clientes, otros usuarios")
            elif st.session_state['nivel'] == 3:
                st.warning("✅ Llantas, Servicios (Montaje, Desmontaje, Alineación, Rotación), Reportes, Mi Perfil (solo registrar)\n❌ Vehículos, Clientes, Editar datos")
            elif st.session_state['nivel'] == 4:
                st.info("✅ Vehículos, Llantas, Estado, Servicios (Montaje, Desmontaje, Alineación, Rotación), Reportes, Editar, Mi Perfil (solo clientes asignados)\n❌ Gestión de Clientes, Subir CSV, Usuarios")
        
        st.divider()
        
        logo_url = "https://elchorro.com.co/wp-content/uploads/2025/04/ch-plano.png?w=106&h=106"
        col_logo, col_texto = st.columns([1, 3], vertical_alignment="center")
        with col_logo:
            st.image(logo_url, width=60)
        with col_texto:
            st.markdown("""
                <div style="font-size:10px; line-height:1.1;">
                    <span style="font-style:italic;">Este programa fue desarrollado por:</span><br>
                    <span style="font-weight:bold;">Daniel Cortázar Triana</span><br>
                    <span style="font-weight:bold;">El Chorro Producciones SAS</span>
                </div>
            """, unsafe_allow_html=True)
    
    opcion_seleccionada = opciones_menu[opcion]

    if opcion_seleccionada == "clientes":
        crear_cliente()
    elif opcion_seleccionada == "vehiculos":
        crear_vehiculos()
    elif opcion_seleccionada == "llantas":
        crear_llantas()
    elif opcion_seleccionada == "estado_llantas":
        ver_llantas_disponibles()
    elif opcion_seleccionada == "servicios_integrados":
        servicios_integrados()
    elif opcion_seleccionada == "reportes":
        reportes()
    elif opcion_seleccionada == "datos":
        subir_exportar_datos()
    elif opcion_seleccionada == "editar_datos":
        eliminar_corregir_datos()
    elif opcion_seleccionada == "usuarios":
        gestion_usuarios()
    elif opcion_seleccionada == "mi_perfil":
        mi_perfil()

if __name__ == "__main__":
    main()
