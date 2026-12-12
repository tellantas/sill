"""
db.py — Capa de acceso a datos para SILL usando Supabase (REST API).
Reemplaza la conexión a Google Sheets manteniendo la misma interfaz:
  leer_hoja(nombre) → pd.DataFrame
  escribir_hoja(nombre, df) → pd.DataFrame | None
"""
import bisect
import io
import os
import re
import unicodedata
import streamlit as st
import pandas as pd
from supabase import create_client, Client

# ─────────────────────────────────────────────────────────────
# Conexión a Supabase
# ─────────────────────────────────────────────────────────────

def _get_config(nombre: str) -> str:
    """Lee primero variables de entorno (Railway) y luego st.secrets (local/Streamlit Cloud)."""
    valor = os.environ.get(nombre)
    if valor:
        return valor
    try:
        return st.secrets.get(nombre, "")
    except Exception:
        # Sin .streamlit/secrets.toml (p. ej. en Railway) st.secrets lanza excepción
        return ""

def leer_config(nombre: str) -> str:
    """Valor de configuración (variable de entorno en Railway o st.secrets); "" si no existe."""
    return _get_config(nombre)

def _get_supabase_url() -> str:
    return _get_config("SUPABASE_URL")

def _get_supabase_key() -> str:
    return _get_config("SUPABASE_KEY")

@st.cache_resource
def get_supabase_client() -> Client:
    """Singleton del cliente Supabase."""
    url = _get_supabase_url()
    key = _get_supabase_key()
    if not url or not key:
        st.error("⚠️ Faltan las variables SUPABASE_URL y/o SUPABASE_KEY. "
                 "Configúralas en .streamlit/secrets.toml o como variables de entorno.")
        st.stop()
    return create_client(url, key)

# ─────────────────────────────────────────────────────────────
# Mapeo de nombres de hoja → tabla/vista
# ─────────────────────────────────────────────────────────────

TABLE_MAP = {
    "clientes": "clientes",
    "vehiculos": "vehiculos",
    "llantas": "llantas",
    "servicios": "servicios",
    "usuarios": "usuarios",
    "movimientos": "vw_movimientos",   # Vista (lectura) — escritura va a servicios
    "alineaciones": "alineaciones",
}

PRIMARY_KEYS = {
    "clientes": "id_cliente",
    "vehiculos": "id_vehiculo",
    "llantas": "id_llanta",
    "servicios": "id_servicio",
    "usuarios": "id_usuario",
    "alineaciones": "id_alineacion",
}

# Columnas de movimientos → servicios (para escritura)
MOV_TO_SERV_COLUMNS = {
    "id_movimiento": "id_servicio",
    "tipo": "tipo_servicio",
    "usuario": "usuario_registro",
}

# ─────────────────────────────────────────────────────────────
# Lectura
# ─────────────────────────────────────────────────────────────

# Supabase/PostgREST devuelve como máximo ~1000 filas por consulta.
# Se lee por páginas para no perder registros en tablas grandes.
_PAGE_SIZE = 1000

# Columna para ordenar la paginación (orden estable entre páginas)
_ORDER_COLS = {
    "clientes": "id_cliente",
    "vehiculos": "id_vehiculo",
    "llantas": "id_llanta",
    "servicios": "id_servicio",
    "usuarios": "id_usuario",
    "vw_movimientos": "id_movimiento",
    "alineaciones": "id_alineacion",
}


def _select_all(sb: Client, table_name: str, columns: str = "*", filtro=None) -> list:
    """Lee TODAS las filas de una tabla/vista paginando de 1000 en 1000."""
    order_col = _ORDER_COLS.get(table_name)
    filas = []
    inicio = 0
    while True:
        query = sb.table(table_name).select(columns)
        if filtro is not None:
            query = filtro(query)
        if order_col:
            query = query.order(order_col)
        resp = query.range(inicio, inicio + _PAGE_SIZE - 1).execute()
        lote = resp.data or []
        filas.extend(lote)
        if len(lote) < _PAGE_SIZE:
            break
        inicio += _PAGE_SIZE
    return filas


# Tablas pequeñas que se leen en casi cada pantalla: se guardan en caché
# (compartida entre usuarios) y la caché se borra en cuanto la app escribe
# en cualquiera de ellas. Llantas y servicios NO se guardan en caché: son
# grandes y se consultan filtradas con leer_filtrado.
_TABLAS_EN_CACHE = {"clientes", "usuarios", "vehiculos"}
_CACHE_TTL = 120  # segundos (cambios hechos fuera de la app tardan como máximo esto en verse)


def _leer_tabla(nombre_hoja: str) -> pd.DataFrame:
    """Lee una tabla/vista completa. Lanza la excepción si falla."""
    sb = get_supabase_client()
    table_name = TABLE_MAP.get(nombre_hoja, nombre_hoja)
    data = _select_all(sb, table_name)
    if not data:
        return pd.DataFrame()
    return _postprocess(pd.DataFrame(data), nombre_hoja)


@st.cache_data(ttl=_CACHE_TTL, show_spinner=False)
def _leer_tabla_cache(nombre_hoja: str) -> pd.DataFrame:
    return _leer_tabla(nombre_hoja)


def _invalidar_cache(nombre_hoja: str) -> None:
    """Borra la caché si se escribió en una tabla que está en caché."""
    if TABLE_MAP.get(nombre_hoja, nombre_hoja) in _TABLAS_EN_CACHE or nombre_hoja in _TABLAS_EN_CACHE:
        _leer_tabla_cache.clear()


def leer_hoja(nombre_hoja: str) -> pd.DataFrame:
    """Lee una tabla/vista de Supabase y retorna un DataFrame (con caché para tablas pequeñas)."""
    try:
        if nombre_hoja in _TABLAS_EN_CACHE:
            return _leer_tabla_cache(nombre_hoja)
        return _leer_tabla(nombre_hoja)
    except Exception as e:
        st.error(f"Error leyendo {nombre_hoja}: {str(e)}")
        return pd.DataFrame()


def leer_hoja_fresco(nombre_hoja: str) -> pd.DataFrame:
    """Lee directamente de la base de datos, sin caché."""
    try:
        return _leer_tabla(nombre_hoja)
    except Exception as e:
        st.error(f"Error leyendo {nombre_hoja}: {str(e)}")
        return pd.DataFrame()


# ─────────────────────────────────────────────────────────────
# Lectura y escritura PUNTUAL (filtran en el servidor y tocan solo
# las filas necesarias). A diferencia de leer_hoja/escribir_hoja,
# estas funciones lanzan la excepción si algo falla, para que la
# pantalla no informe un éxito que no ocurrió.
# ─────────────────────────────────────────────────────────────

# Máximo de valores por filtro "in" (evita URLs demasiado largas)
_IN_CHUNK = 100
# Máximo de valores de un filtro "in" combinado con limite (va en una sola URL)
_IN_MAX_LIMITE = 300


def leer_filtrado(nombre_hoja: str, columnas: str = "*", eq: dict | None = None,
                  in_: tuple | None = None, orden: str | None = None, desc: bool = False,
                  limite: int | None = None, rango: dict | None = None,
                  contiene: dict | None = None) -> pd.DataFrame:
    """
    Lee solo las filas que cumplen los filtros, aplicados en el servidor.
      eq:     {"columna": valor, ...}        → columna = valor
      contiene: {"columna": "texto"}         → columna contiene el texto (sin distinguir mayúsculas)
      in_:    ("columna", [valores, ...])    → columna IN (valores), por lotes
      rango:  {"columna": (desde, hasta)}    → desde <= columna <= hasta (None = sin límite)
      orden/desc/limite: trae solo las primeras `limite` filas en ese orden.
                         Con limite, in_ va en una sola consulta (máx. _IN_MAX_LIMITE valores).
    """
    sb = get_supabase_client()
    table_name = TABLE_MAP.get(nombre_hoja, nombre_hoja)

    def _aplicar_eq(q):
        for col, val in (eq or {}).items():
            q = q.eq(col, val)
        for col, texto in (contiene or {}).items():
            q = q.ilike(col, f"%{texto}%")
        for col, (desde, hasta) in (rango or {}).items():
            if desde is not None:
                q = q.gte(col, str(desde))
            if hasta is not None:
                q = q.lte(col, str(hasta))
        return q

    if limite is not None:
        if in_ is not None and len(in_[1]) > _IN_MAX_LIMITE:
            raise ValueError(f"leer_filtrado: in_ con limite admite máximo {_IN_MAX_LIMITE} valores")
        filas = []
        while len(filas) < limite:
            q = _aplicar_eq(sb.table(table_name).select(columnas))
            if in_ is not None:
                q = q.in_(in_[0], [str(v) for v in in_[1]])
            if orden:
                q = q.order(orden, desc=desc, nullsfirst=False)
            n = min(_PAGE_SIZE, limite - len(filas))
            lote = q.range(len(filas), len(filas) + n - 1).execute().data or []
            filas.extend(lote)
            if len(lote) < n:
                break
    elif in_ is not None:
        col_in, valores = in_
        valores = list(dict.fromkeys(str(v) for v in valores))
        filas = []
        for i in range(0, len(valores), _IN_CHUNK):
            lote = valores[i:i + _IN_CHUNK]
            filas.extend(_select_all(sb, table_name, columnas,
                                     filtro=lambda q, lote=lote: _aplicar_eq(q).in_(col_in, lote)))
    else:
        filas = _select_all(sb, table_name, columnas, filtro=_aplicar_eq)

    if not filas:
        return pd.DataFrame(columns=None if columnas == "*" else [c.strip() for c in columnas.split(",")])
    return _postprocess(pd.DataFrame(filas), nombre_hoja)


def leer_por_partes(nombre_hoja: str, columnas: str = "*", eq: dict | None = None,
                    in_: tuple | None = None, rango: dict | None = None):
    """
    Igual que leer_filtrado, pero entrega los datos por partes (DataFrames de
    hasta 1.000 filas) en vez de juntarlos todos. Sirve para exportar tablas
    grandes sin tener toda la tabla en memoria a la vez.
    """
    sb = get_supabase_client()
    table_name = TABLE_MAP.get(nombre_hoja, nombre_hoja)
    order_col = _ORDER_COLS.get(table_name)

    def _consulta(lote_in):
        q = sb.table(table_name).select(columnas)
        for col, val in (eq or {}).items():
            q = q.eq(col, val)
        for col, (desde, hasta) in (rango or {}).items():
            if desde is not None:
                q = q.gte(col, str(desde))
            if hasta is not None:
                q = q.lte(col, str(hasta))
        if lote_in is not None:
            q = q.in_(in_[0], lote_in)
        if order_col:
            q = q.order(order_col)
        return q

    if in_ is not None:
        valores = list(dict.fromkeys(str(v) for v in in_[1]))
        lotes = [valores[i:i + _IN_CHUNK] for i in range(0, len(valores), _IN_CHUNK)]
    else:
        lotes = [None]
    for lote_in in lotes:
        inicio = 0
        while True:
            filas = _consulta(lote_in).range(inicio, inicio + _PAGE_SIZE - 1).execute().data or []
            if filas:
                yield _postprocess(pd.DataFrame(filas), nombre_hoja)
            if len(filas) < _PAGE_SIZE:
                break
            inicio += _PAGE_SIZE


def leer_registro(nombre_hoja: str, pk_val, columnas: str = "*") -> pd.Series | None:
    """Lee una sola fila por su llave primaria. Retorna None si no existe."""
    pk = PRIMARY_KEYS[nombre_hoja]
    df = leer_filtrado(nombre_hoja, columnas, eq={pk: pk_val})
    return None if df.empty else df.iloc[0]


def _registros_para_escribir(nombre_hoja: str, filas) -> list:
    df = filas if isinstance(filas, pd.DataFrame) else pd.DataFrame(filas)
    if df.empty:
        return []
    return _clean_records(_prepare_for_write(df, nombre_hoja).to_dict(orient="records"))


def insertar_filas(nombre_hoja: str, filas) -> int:
    """
    INSERT de filas nuevas (lista de dicts o DataFrame). No sobrescribe:
    si el ID ya existe la base de datos rechaza la operación.
    """
    registros = _registros_para_escribir(nombre_hoja, filas)
    if registros:
        sb = get_supabase_client()
        table_name = TABLE_MAP.get(nombre_hoja, nombre_hoja)
        for i in range(0, len(registros), 500):
            sb.table(table_name).insert(registros[i:i + 500]).execute()
        _invalidar_cache(nombre_hoja)
    return len(registros)


def actualizar_fila(nombre_hoja: str, pk_val, cambios: dict) -> None:
    """UPDATE de las columnas indicadas en UNA fila (por llave primaria)."""
    registros = _registros_para_escribir(nombre_hoja, [cambios])
    if not registros:
        return
    pk = PRIMARY_KEYS[nombre_hoja]
    sb = get_supabase_client()
    table_name = TABLE_MAP.get(nombre_hoja, nombre_hoja)
    sb.table(table_name).update(registros[0]).eq(pk, pk_val).execute()
    _invalidar_cache(nombre_hoja)


def eliminar_fila(nombre_hoja: str, pk_val) -> None:
    """DELETE de UNA fila por su llave primaria."""
    if nombre_hoja == "movimientos":
        table_name, pk = "servicios", "id_servicio"
    else:
        table_name, pk = TABLE_MAP.get(nombre_hoja, nombre_hoja), PRIMARY_KEYS[nombre_hoja]
    get_supabase_client().table(table_name).delete().eq(pk, pk_val).execute()
    _invalidar_cache(nombre_hoja)


def guardar_filas(nombre_hoja: str, df: pd.DataFrame) -> int:
    """
    UPSERT solo de las filas recibidas (filas completas). No borra nada,
    a diferencia de escribir_hoja.
    """
    registros = _registros_para_escribir(nombre_hoja, df)
    if registros:
        sb = get_supabase_client()
        table_name = TABLE_MAP.get(nombre_hoja, nombre_hoja)
        for i in range(0, len(registros), 500):
            sb.table(table_name).upsert(registros[i:i + 500]).execute()
        _invalidar_cache(nombre_hoja)
    return len(registros)


def consecutivo_y_ancho(nombre_hoja: str, columna: str, prefijo: str,
                        max_digitos: int = 8) -> tuple[int, int]:
    """
    Mayor consecutivo numérico de los IDs que empiezan por `prefijo`
    (p. ej. 'TR01_S0123' → 123) y la mayor cantidad de dígitos que ya usa
    ese prefijo (p. ej. 'SI08_S053617' → 6), consultados en el servidor.

    Hace una consulta por cantidad de dígitos y trae solo 1 fila en cada una:
    entre IDs con la misma cantidad de dígitos el orden de texto coincide con
    el numérico.
    """
    import re
    sb = get_supabase_client()
    table_name = TABLE_MAP.get(nombre_hoja, nombre_hoja)
    base = re.escape(prefijo)
    maximo, ancho = 0, 0
    for digitos in range(1, max_digitos + 1):
        patron = f"^{base}[0-9]{{{digitos}}}([^0-9]|$)"
        resp = (sb.table(table_name).select(columna)
                .filter(columna, "match", patron)
                .order(columna, desc=True).limit(1).execute())
        if resp.data:
            valor = str(resp.data[0][columna])[len(prefijo):len(prefijo) + digitos]
            maximo = max(maximo, int(valor))
            ancho = digitos
    return maximo, ancho


def max_consecutivo(nombre_hoja: str, columna: str, prefijo: str, max_digitos: int = 8) -> int:
    """Mayor consecutivo numérico de los IDs que empiezan por `prefijo`."""
    return consecutivo_y_ancho(nombre_hoja, columna, prefijo, max_digitos)[0]


def formatear_consecutivo(prefijo: str, numero: int, ancho_app: int, ancho_existente: int = 0) -> str:
    """
    Arma el ID con relleno de ceros. Usa el ancho mayor entre el de la app y
    el que ya usa el prefijo (así 'SI08_S053617' sigue con 'SI08_S053618' y
    no con 'SI08_S53618'). Nunca recorta un número más largo.
    """
    return f"{prefijo}{numero:0{max(ancho_app, ancho_existente)}d}"


def siguiente_id(nombre_hoja: str, columna: str, prefijo: str, ancho_app: int) -> str:
    """Siguiente ID libre para `prefijo`, respetando el ancho existente."""
    maximo, ancho = consecutivo_y_ancho(nombre_hoja, columna, prefijo)
    return formatear_consecutivo(prefijo, maximo + 1, ancho_app, ancho)


# ─────────────────────────────────────────────────────────────
# Funciones de la base de datos (operaciones "todo o nada")
# ─────────────────────────────────────────────────────────────

class ErrorOperacion(Exception):
    """Error que devuelve una función de la base de datos (mensaje para el usuario)."""


def llamar_funcion(nombre: str, parametros: dict):
    """
    Ejecuta una función de Postgres (sill_montar_llanta, sill_desmontar_llanta,
    sill_rotar_llantas...) en una sola transacción: si falla no queda nada a
    medias. Lanza ErrorOperacion con el mensaje de la base de datos.
    """
    sb = get_supabase_client()
    try:
        return sb.rpc(nombre, parametros).execute().data
    except Exception as e:
        raise ErrorOperacion(mensaje_error(e)) from e


def mensaje_error(e: Exception) -> str:
    """Mensaje legible de un error de Supabase (p. ej. la regla de km del vehículo)."""
    mensaje = getattr(e, "message", None)
    if not mensaje and e.args and isinstance(e.args[0], dict):
        mensaje = e.args[0].get("message")
    return mensaje or str(e)


# ─────────────────────────────────────────────────────────────
# Escritura
# ─────────────────────────────────────────────────────────────

def escribir_hoja(nombre_hoja: str, df: pd.DataFrame) -> pd.DataFrame | None:
    """
    Escribe un DataFrame completo a Supabase (simula el overwrite de Google Sheets).
    Estrategia: UPSERT todas las filas + DELETE las que ya no están.
    Retorna el DataFrame actualizado desde la BD.
    """
    try:
        if df is None or df.empty:
            print(f"[DB] escribir_hoja({nombre_hoja}): DataFrame vacío o None, retornando.")
            return df

        sb = get_supabase_client()

        # Caso especial: escribir en "movimientos" → insertar en servicios
        if nombre_hoja == "movimientos":
            return _escribir_movimientos(sb, df)

        table_name = TABLE_MAP.get(nombre_hoja, nombre_hoja)
        pk = PRIMARY_KEYS.get(nombre_hoja)

        if not pk:
            st.error(f"No se encontró primary key para {nombre_hoja}")
            return None

        # Limpiar DataFrame para serialización
        df_clean = _prepare_for_write(df, nombre_hoja)
        print(f"[DB] escribir_hoja({nombre_hoja}): {len(df_clean)} filas, columnas: {list(df_clean.columns)}")

        # Obtener PKs actuales en la BD
        existing = _select_all(sb, table_name, pk)
        existing_pks = {row[pk] for row in existing}

        # PKs en el nuevo DataFrame
        new_pks = set(df_clean[pk].astype(str).values)
        print(f"[DB] existentes: {len(existing_pks)}, nuevas: {len(new_pks)}, a eliminar: {len(existing_pks - new_pks)}")

        # Eliminar filas que ya no existen
        pks_to_delete = existing_pks - new_pks
        if pks_to_delete:
            for pk_val in pks_to_delete:
                sb.table(table_name).delete().eq(pk, pk_val).execute()

        # Upsert todas las filas del DataFrame
        records = df_clean.to_dict(orient="records")
        # Limpiar NaN/inf que no son JSON-serializables
        records = _clean_records(records)
        if records:
            print(f"[DB] Upserting {len(records)} records. Sample: {records[-1]}")
            # Supabase upsert en lotes de 500
            batch_size = 500
            for i in range(0, len(records), batch_size):
                batch = records[i:i + batch_size]
                resp = sb.table(table_name).upsert(batch).execute()
                print(f"[DB] Upsert batch response: {len(resp.data)} rows returned")

        # Retornar datos frescos
        _invalidar_cache(nombre_hoja)
        return leer_hoja_fresco(nombre_hoja)

    except Exception as e:
        st.error(f"Error escribiendo en {nombre_hoja}: {str(e)}")
        return None


def _escribir_movimientos(sb: Client, df: pd.DataFrame) -> pd.DataFrame | None:
    """
    Escribe movimientos en la tabla servicios (con mapeo de columnas).
    Solo hace upsert/delete de registros cuyo tipo_servicio es de tipo movimiento.
    """
    try:
        # Renombrar columnas de movimiento → servicio
        df_serv = df.copy()
        df_serv = df_serv.rename(columns=MOV_TO_SERV_COLUMNS)

        pk = "id_servicio"
        if pk not in df_serv.columns:
            return None

        # Asegurar que tipo_servicio está en los valores de movimiento
        tipos_mov = ('montaje', 'desmontaje', 'rotacion', 'aprobacion_reencauche', 'rechazo_reencauche')

        # Obtener los movimientos existentes en servicios
        existing = _select_all(sb, "servicios", "id_servicio",
                               filtro=lambda q: q.in_("tipo_servicio", list(tipos_mov)))
        existing_pks = {row["id_servicio"] for row in existing}

        new_pks = set(df_serv[pk].astype(str).values)

        # Eliminar movimientos que ya no existen
        pks_to_delete = existing_pks - new_pks
        if pks_to_delete:
            for pk_val in pks_to_delete:
                sb.table("servicios").delete().eq("id_servicio", pk_val).execute()

        # Preparar registros para upsert
        df_serv = _prepare_for_write(df_serv, "servicios")
        records = _clean_records(df_serv.to_dict(orient="records"))
        if records:
            batch_size = 500
            for i in range(0, len(records), batch_size):
                batch = records[i:i + batch_size]
                sb.table("servicios").upsert(batch).execute()

        return leer_hoja("movimientos")

    except Exception as e:
        st.error(f"Error escribiendo movimientos: {str(e)}")
        return None


# ─────────────────────────────────────────────────────────────
# Carga masiva: SOLO AGREGA (nunca modifica ni borra lo existente)
# ─────────────────────────────────────────────────────────────

def _id_texto(x) -> str:
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return ''
    s = str(x).strip()
    return '' if s.lower() in ('nan', 'none') else s


# Dato "natural" que identifica un registro además de su ID.
# Solo clientes (NIT) y vehículos (placa): en llantas y servicios un dato
# repetido puede ser legítimo (p. ej. un servicio que se volvió a ejecutar).
_LLAVES_NATURALES = {
    "clientes": "nit",
    "vehiculos": "placa_vehiculo",
}


# Valores permitidos por los enums de la base de datos (columna → valores)
_VALORES_PERMITIDOS = {
    "vehiculos": {"estado": ["no_asignado", "activo", "fuera_de_servicio"]},
    "llantas": {"disponibilidad": ["llanta_nueva", "al_piso", "recambio", "reencauche", "FVU"]},
}


def _norm_enum(x) -> str:
    """'Fuera de servicio' → 'fuera_de_servicio'."""
    return '_'.join(_id_texto(x).lower().replace('-', ' ').split())


def _norm_natural(col: str, x) -> str:
    """Normaliza placa/NIT para comparar: sin espacios, puntos ni guiones, en mayúsculas."""
    s = _id_texto(x)
    if col == 'nit':
        s = _normalize_nit(s)
    for ch in (' ', '.', '-'):
        s = s.replace(ch, '')
    return s.upper()


# ─────────────────────────────────────────────────────────────
# Textos con acentos dañados en archivos CSV
# ─────────────────────────────────────────────────────────────

_REEMPLAZO = '�'   # "�": el carácter que queda cuando se perdió una letra
_LETRAS = 'A-Za-zÁÉÍÓÚÑÜáéíóúñü'
_RE_PALABRA_DANADA = re.compile(f'[{_LETRAS}{_REEMPLAZO}]*{_REEMPLAZO}[{_LETRAS}{_REEMPLAZO}]*')
# Doble codificación: "ó" guardado como UTF-8 y leído como Windows-1252 → "Ã³"
_RE_DOBLE_CODIFICACION = re.compile('[ÃÂ][\u0080-¿‚ƒ„…†‡ˆ‰Š‹ŒŽ‘’“”•–—˜™š›œžŸ]')

# Palabras con tilde que se pueden reconstruir cuando llegan con "�"
_PALABRAS_CON_TILDE = [
    'sí', 'inspección', 'rotación', 'reparación', 'regrabación', 'aprobación',
    'alineación', 'posición', 'observación', 'revisión', 'medición', 'condición',
    'dirección', 'tracción', 'presión', 'información', 'ubicación', 'operación',
    'válvula', 'vehículo', 'neumático', 'camión', 'tráiler', 'línea', 'garantía',
    'técnico', 'mecánico', 'código', 'número', 'último', 'mínimo', 'máximo',
    'kilómetros', 'día', 'días', 'año', 'años', 'daño', 'daños', 'pestaña', 'más',
    'después', 'según', 'envía', 'pérdida', 'perforación', 'separación', 'talón',
    'compañía', 'logística', 'bogotá', 'medellín', 'cúcuta', 'ibagué',
]
_TIPOS_MOVIMIENTO = ['montaje', 'desmontaje', 'rotacion', 'aprobacion_reencauche', 'rechazo_reencauche']
_TIPOS_SERVICIO = ['Inspección', 'Regrabación', 'Reparación', 'Balanceo', 'Despinche', 'Torqueo']


def _sin_tildes(s: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')


def _misma_mayuscula(original: str, palabra: str) -> str:
    letras = [c for c in original if c.isalpha() and c != _REEMPLAZO]
    if len(letras) > 1 and all(c.isupper() for c in letras):
        return palabra.upper()
    if original[:1].isupper():
        return palabra[:1].upper() + palabra[1:]
    return palabra


def _palabra_reparada(danada: str):
    """'Inspecci�n' → 'Inspección'. None si no es una palabra conocida."""
    patron = re.compile('^' + re.sub(f'{_REEMPLAZO}+', '[áéíóúñü]',
                                     re.escape(danada.lower())) + '$')
    for palabra in _PALABRAS_CON_TILDE:
        if patron.match(palabra):
            return _misma_mayuscula(danada, palabra)
    return None


def _letra_doble_codificacion(m):
    """'Ã³' → 'ó' (si el par no es una letra válida, se deja igual)."""
    for codificacion in ('cp1252', 'latin-1'):
        try:
            return m.group(0).encode(codificacion).decode('utf-8')
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
    return m.group(0)


def reparar_texto(valor):
    """
    Corrige un texto de un CSV:
      - doble codificación ("InspecciÃ³n" → "Inspección", "ï¿½" → "�")
      - palabras conocidas que llegaron con "�" ("S�" → "Sí")
    Las palabras con "�" que no se reconocen se dejan igual.
    """
    if not isinstance(valor, str) or not valor:
        return valor
    # "�" guardado en UTF-8 y leído como Windows-1252 se ve como "ï¿½"
    s = valor.replace('ï¿½', _REEMPLAZO)
    if _RE_DOBLE_CODIFICACION.search(s):
        s = _RE_DOBLE_CODIFICACION.sub(_letra_doble_codificacion, s)
    if _REEMPLAZO in s:
        for danada in sorted(set(_RE_PALABRA_DANADA.findall(s)), key=len, reverse=True):
            buena = _palabra_reparada(danada)
            if buena:
                s = s.replace(danada, buena)
    return unicodedata.normalize('NFC', s)


def normalizar_tipo_servicio(valor):
    """
    Deja tipo_servicio con el nombre que usa la app:
      movimientos (código sin tilde): 'Rotación' → 'rotacion'
      servicios: 'inspeccion, BALANCEO' → 'Inspección, Balanceo'
    Los valores desconocidos se dejan igual.
    """
    if not isinstance(valor, str) or not valor.strip():
        return valor
    clave = '_'.join(_sin_tildes(valor).lower().replace('-', ' ').split())
    if clave in _TIPOS_MOVIMIENTO:
        return clave
    oficiales = {_sin_tildes(t).lower(): t for t in _TIPOS_SERVICIO}
    partes = [p.strip() for p in valor.split(',') if p.strip()]
    return ', '.join(oficiales.get(_sin_tildes(p).lower(), p) for p in partes)


def leer_csv_subido(archivo):
    """
    Lee un CSV subido aunque no venga en UTF-8 (Excel en Windows guarda en
    Windows-1252) y aunque use ';' como separador. Retorna (df, codificación).
    """
    datos = archivo.getvalue() if hasattr(archivo, 'getvalue') else archivo.read()
    for codificacion in ('utf-8-sig', 'cp1252'):
        try:
            texto = datos.decode(codificacion)
            break
        except UnicodeDecodeError:
            continue
    else:
        texto, codificacion = datos.decode('latin-1'), 'latin-1'
    primera = texto.split('\n', 1)[0]
    separador = ';' if primera.count(';') > primera.count(',') else ','
    # dtype=str conserva ceros iniciales en NIT e IDs
    df = pd.read_csv(io.StringIO(texto), dtype=str, sep=separador)
    df.columns = [reparar_texto(str(c).strip()) for c in df.columns]
    return df, codificacion


# ─────────────────────────────────────────────────────────────
# Regla de km del vehículo en la carga masiva (sql/fase3_4_regla_km.sql)
# ─────────────────────────────────────────────────────────────
# La base no deja guardar un registro con un km menor que el del último día
# registrado del vehículo (hasta la fecha del registro). Un archivo con el
# mismo día y dos km, o con un km que baja, hacía fallar toda la carga.
# Aquí se revisa ANTES de guardar: se conservan, por vehículo, la mayor
# cantidad de filas con km que no baja (en orden de fecha y km) y que
# respetan lo que ya está en la base; las demás se omiten y se informan.

def _fecha_texto(valor):
    """Igual que sill_parse_fecha: dd/mm/aaaa o aaaa-mm-dd; None si no se entiende."""
    v = '' if valor is None or (isinstance(valor, float) and pd.isna(valor)) else str(valor).strip()
    m = re.match(r'^(\d{1,2})/(\d{1,2})/(\d{4})$', v)
    try:
        if m:
            return pd.Timestamp(int(m.group(3)), int(m.group(2)), int(m.group(1))).date()
        m = re.match(r'^(\d{4})-(\d{1,2})-(\d{1,2})', v)
        if m:
            return pd.Timestamp(int(m.group(1)), int(m.group(2)), int(m.group(3))).date()
    except ValueError:
        return None
    return None


def _km_en_base(sb, placas) -> dict:
    """{placa: {fecha: km máximo del día}} con servicios y alineaciones guardados."""
    historial = {}
    placas = sorted(placas)
    for i in range(0, len(placas), 100):
        grupo = placas[i:i + 100]
        for tabla in ("servicios", "alineaciones"):
            filas = _select_all(sb, tabla, "placa_vehiculo,fecha_dt,kilometraje",
                                filtro=lambda q, g=grupo: q.in_("placa_vehiculo", g).gt("kilometraje", 0))
            for f in filas:
                if not f.get("fecha_dt"):
                    continue
                fecha = pd.Timestamp(f["fecha_dt"]).date()
                km = float(f["kilometraje"])
                dias = historial.setdefault(f["placa_vehiculo"], {})
                dias[fecha] = max(km, dias.get(fecha, 0.0))
    return historial


def _mas_larga_sin_bajar(valores) -> set:
    """Posiciones de la subsecuencia más larga que no baja (desempata por la primera)."""
    colas, idx_colas, previo = [], [], [None] * len(valores)
    for i, v in enumerate(valores):
        j = bisect.bisect_right(colas, v)
        previo[i] = idx_colas[j - 1] if j > 0 else None
        if j == len(colas):
            colas.append(v)
            idx_colas.append(i)
        else:
            colas[j] = v
            idx_colas[j] = i
    resultado, i = set(), (idx_colas[-1] if idx_colas else None)
    while i is not None:
        resultado.add(i)
        i = previo[i]
    return resultado


def revisar_km_carga(df: pd.DataFrame, sb=None):
    """
    Revisa la regla de km del vehículo en filas de servicios por agregar.
    Retorna (omitir: Series bool con el índice de df, detalle: DataFrame con
    las filas omitidas y el motivo, orden: Series con la llave para insertar
    en orden de fecha y km).
    """
    omitir = pd.Series(False, index=df.index)
    orden = pd.Series([(0, 0)] * len(df), index=df.index, dtype=object)
    vacio = pd.DataFrame(columns=["id_servicio", "placa_vehiculo", "fecha", "kilometraje", "motivo"])
    if df.empty or "placa_vehiculo" not in df.columns or "kilometraje" not in df.columns:
        return omitir, vacio, orden
    sb = sb or get_supabase_client()
    placa = df["placa_vehiculo"].apply(lambda x: _id_texto(x).upper())
    km = pd.to_numeric(df["kilometraje"], errors="coerce").fillna(0)
    fecha = df["fecha"].apply(_fecha_texto) if "fecha" in df.columns else pd.Series(None, index=df.index)
    orden = pd.Series([(f.toordinal() if f else 0, k) for f, k in zip(fecha, km)], index=df.index)
    revisar = (placa != "") & (km > 0) & fecha.notna()
    if not revisar.any():
        return omitir, vacio, orden

    base = _km_en_base(sb, set(placa[revisar]))
    motivos = {}
    for p, filas in df[revisar].groupby(placa[revisar]):
        dias_base = base.get(p, {})
        fechas_base = sorted(dias_base)
        cand = sorted(filas.index, key=lambda i: (fecha[i], km[i]))
        validas = []
        for i in cand:
            j = bisect.bisect_right(fechas_base, fecha[i])
            if j:
                f_ant = fechas_base[j - 1]
                if km[i] < dias_base[f_ant]:
                    motivos[i] = (f"El vehículo ya iba en {dias_base[f_ant]:,.0f} km el "
                                  f"{f_ant:%d/%m/%Y} (dato guardado en el sistema)").replace(",", ".")
                    continue
            validas.append(i)
        quedan = _mas_larga_sin_bajar([km[i] for i in validas])
        for pos, i in enumerate(validas):
            if pos not in quedan:
                motivos[i] = "El km baja frente a otros registros del mismo vehículo en el archivo"
    if motivos:
        omitir.loc[list(motivos)] = True
        detalle = pd.DataFrame({
            "id_servicio": df.loc[list(motivos), "id_servicio"].values if "id_servicio" in df.columns else None,
            "placa_vehiculo": placa.loc[list(motivos)].values,
            "fecha": df.loc[list(motivos), "fecha"].values,
            "kilometraje": km.loc[list(motivos)].values,
            "motivo": list(motivos.values()),
        })
        detalle = (detalle.assign(_f=detalle["fecha"].apply(_fecha_texto))
                   .sort_values(["placa_vehiculo", "_f", "kilometraje"]).drop(columns="_f"))
        return omitir, detalle, orden
    return omitir, vacio, orden


def validar_carga_masiva(nombre_hoja: str, df: pd.DataFrame) -> dict:
    """
    Revisa (sin escribir nada) un DataFrame que se quiere AGREGAR a una tabla.
    Retorna un dict con:
      tabla, pk, total_actual, df_nuevos (filas listas para insertar),
      ids_vacios (n.º de filas sin ID), ids_duplicados_archivo (lista),
      ids_existentes (lista de IDs que ya están en la BD), columnas_ignoradas,
      llave_natural (columna o None), naturales_existentes (valores que ya
      están en la BD), naturales_duplicados_archivo (repetidos en el archivo),
      textos_danados ({columna: {valor: filas}} con "�" que no se pudo corregir;
      esas filas se omiten).
    """
    sb = get_supabase_client()
    df = df.copy()

    if nombre_hoja == "movimientos":
        df = df.rename(columns=MOV_TO_SERV_COLUMNS)
        tabla = "servicios"
    else:
        tabla = TABLE_MAP.get(nombre_hoja, nombre_hoja)
    pk = PRIMARY_KEYS.get(tabla)
    if not pk:
        raise ValueError(f"No se conoce la llave primaria de {nombre_hoja}")
    if pk not in df.columns:
        raise ValueError(f"El archivo no tiene la columna obligatoria '{pk}'")

    valid_cols = _get_table_columns(tabla) or set(df.columns)
    columnas_ignoradas = [c for c in df.columns if c not in valid_cols]

    # Acentos: se corrigen los textos dañados y tipo_servicio queda con el nombre oficial
    columnas_texto = [c for c in df.columns if c in valid_cols
                      and (df[c].dtype == object or pd.api.types.is_string_dtype(df[c]))]
    for col in columnas_texto:
        df[col] = df[col].apply(reparar_texto)
    if tabla == "servicios" and "tipo_servicio" in df.columns:
        df["tipo_servicio"] = df["tipo_servicio"].apply(normalizar_tipo_servicio)

    df[pk] = df[pk].apply(_id_texto)
    ids_vacios = int((df[pk] == '').sum())
    df = df[df[pk] != '']

    # Filas que siguen con "�" (una letra perdida que no se pudo deducir): se omiten
    textos_danados = {}
    danadas = pd.Series(False, index=df.index)
    for col in columnas_texto:
        mal = df[col].astype(str).str.contains(_REEMPLAZO, regex=False) & df[col].notna()
        if mal.any():
            textos_danados[col] = df.loc[mal, col].value_counts().to_dict()
            danadas = danadas | mal

    dup_mask = df[pk].duplicated(keep=False)
    ids_duplicados_archivo = sorted(df.loc[dup_mask, pk].unique().tolist())

    # IDs que ya existen en la tabla (todas las filas, con paginación)
    existentes = {_id_texto(r[pk]) for r in _select_all(sb, tabla, pk)}
    ids_existentes = sorted(set(df[pk]) & existentes)

    omitir = dup_mask | df[pk].isin(existentes) | danadas

    # Validación por dato natural (placa / NIT), igual que el registro manual
    llave_natural = _LLAVES_NATURALES.get(tabla)
    naturales_existentes, naturales_duplicados_archivo = [], []
    naturales_vacios = 0
    if llave_natural:
        if llave_natural not in df.columns:
            raise ValueError(f"El archivo no tiene la columna obligatoria '{llave_natural}'")
        if llave_natural == 'placa_vehiculo':
            df[llave_natural] = df[llave_natural].apply(lambda x: _id_texto(x).upper())
        norm = df[llave_natural].apply(lambda x: _norm_natural(llave_natural, x))
        vacio_nat = norm == ''
        dup_nat = norm.duplicated(keep=False) & ~vacio_nat
        en_bd = {_norm_natural(llave_natural, r[llave_natural])
                 for r in _select_all(sb, tabla, llave_natural)}
        en_bd.discard('')
        existe_nat = norm.isin(en_bd)
        naturales_existentes = sorted(df.loc[existe_nat, llave_natural].astype(str).unique().tolist())
        naturales_duplicados_archivo = sorted(df.loc[dup_nat, llave_natural].astype(str).unique().tolist())
        naturales_vacios = int((vacio_nat & ~omitir).sum())
        omitir = omitir | dup_nat | existe_nat | vacio_nat

    # Valores de columnas tipo enum: se normalizan y los no válidos se omiten
    valores_invalidos = {}
    for col, permitidos in _VALORES_PERMITIDOS.get(tabla, {}).items():
        if col not in df.columns:
            continue
        # Se compara sin mayúsculas/espacios y se guarda el valor oficial (p. ej. "fvu" → "FVU")
        oficial = {_norm_enum(v): v for v in permitidos}
        df[col] = df[col].apply(lambda x: oficial.get(_norm_enum(x), _norm_enum(x)))
        malos = (df[col] != '') & ~df[col].isin(permitidos)
        if malos.any():
            valores_invalidos[col] = {
                "permitidos": permitidos,
                "valores": df.loc[malos, col].value_counts().to_dict(),
            }
            omitir = omitir | malos
        df.loc[df[col] == '', col] = None

    # Regla de km del vehículo: se omiten las filas que la base rechazaría y
    # las demás se ordenan por fecha y km para guardarlas en ese orden
    km_conflictos = pd.DataFrame()
    if tabla == "servicios":
        km_omitir, km_conflictos, orden_km = revisar_km_carga(df[~omitir], sb)
        omitir = omitir | km_omitir.reindex(df.index, fill_value=False)
        df_nuevos = df[~omitir]
        df_nuevos = df_nuevos.loc[sorted(df_nuevos.index, key=lambda i: orden_km.get(i, (0, 0)))]
    else:
        df_nuevos = df[~omitir]

    return {
        "tabla": tabla,
        "pk": pk,
        "total_actual": len(existentes),
        "df_nuevos": df_nuevos,
        "ids_vacios": ids_vacios,
        "ids_duplicados_archivo": ids_duplicados_archivo,
        "ids_existentes": ids_existentes,
        "columnas_ignoradas": columnas_ignoradas,
        "llave_natural": llave_natural,
        "naturales_existentes": naturales_existentes,
        "naturales_duplicados_archivo": naturales_duplicados_archivo,
        "naturales_vacios": naturales_vacios,
        "valores_invalidos": valores_invalidos,
        "textos_danados": textos_danados,
        "km_conflictos": km_conflictos,
    }


def agregar_registros(tabla: str, df_nuevos: pd.DataFrame, batch_size: int = 500) -> int:
    """
    Inserta filas NUEVAS en la tabla usando INSERT (no upsert, no delete).
    Si algún ID ya existiera, la base de datos rechaza el lote en lugar de
    sobrescribir. Retorna el número de filas insertadas.
    """
    if df_nuevos is None or df_nuevos.empty:
        return 0
    sb = get_supabase_client()
    df_clean = _prepare_for_write(df_nuevos, tabla)
    records = _clean_records(df_clean.to_dict(orient="records"))
    insertadas = 0
    for i in range(0, len(records), batch_size):
        lote = records[i:i + batch_size]
        try:
            sb.table(tabla).insert(lote).execute()
        except Exception as e:
            _invalidar_cache(tabla)
            raise RuntimeError(
                f"Se insertaron {insertadas} de {len(records)} filas antes del error: {e}"
            ) from e
        insertadas += len(lote)
    _invalidar_cache(tabla)
    return insertadas


def contar_filas(tabla: str) -> int:
    """Cuenta las filas de una tabla."""
    sb = get_supabase_client()
    resp = sb.table(tabla).select(PRIMARY_KEYS.get(tabla, "*"), count="exact").limit(1).execute()
    return resp.count or 0


# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────

def _postprocess(df: pd.DataFrame, nombre_hoja: str) -> pd.DataFrame:
    """Post-procesamiento tras lectura (equivalente a lo que hacía leer_hoja original)."""
    if df.empty:
        return df

    # Normalizar NITs a string (preservando ceros iniciales)
    for col in ['nit', 'nit_cliente']:
        if col in df.columns:
            df[col] = df[col].apply(_normalize_nit)

    # Limpiar clientes_asignados
    if 'clientes_asignados' in df.columns:
        df['clientes_asignados'] = df['clientes_asignados'].apply(_limpiar_clientes_asignados)

    # Normalizar columnas ID a string
    columnas_id = ['id_vehiculo', 'id_llanta', 'id_servicio', 'id_movimiento',
                   'id_alineacion', 'id_usuario', 'placa_vehiculo', 'usuario']
    for col in columnas_id:
        if col in df.columns:
            df[col] = df[col].apply(lambda x: str(x).strip() if pd.notna(x) and str(x).strip() != 'nan' else '')

    # La app existente representa los booleanos como "Sí"/"No", mientras
    # que PostgreSQL/Supabase los devuelve como True/False.
    bool_cols = ['balanceo', 'reparacion', 'despinche', 'regrabacion',
                 'torqueo', 'inspeccion', 'rotacion', 'activo']
    for col in bool_cols:
        if col in df.columns:
            df[col] = df[col].apply(lambda value: 'Sí' if bool(value) else 'No')

    # Para movimientos: renombrar columnas de la vista para compatibilidad
    if nombre_hoja == "movimientos":
        rename_back = {v: k for k, v in MOV_TO_SERV_COLUMNS.items()}
        df = df.rename(columns=rename_back)

    return df


def _prepare_for_write(df: pd.DataFrame, nombre_hoja: str) -> pd.DataFrame:
    """Prepara un DataFrame para escritura en Supabase (limpieza de tipos)."""
    import math
    import numpy as np
    df = df.copy()

    # Obtener columnas válidas de la tabla destino
    table_name = TABLE_MAP.get(nombre_hoja, nombre_hoja)
    valid_cols = _get_table_columns(table_name)
    if valid_cols:
        # Solo mantener columnas que existen en la tabla
        df = df[[c for c in df.columns if c in valid_cols]]

    # Columnas que calcula la base de datos (no se pueden escribir)
    df = df.drop(columns=[c for c in _COLUMNAS_CALCULADAS if c in df.columns])

    # Reemplazar NaN/NaT/None con None de Python (compatible JSON)
    df = df.replace({np.nan: None, pd.NaT: None})
    df = df.where(df.notna(), None)

    # Preservar NITs como strings exactos (no convertir numéricamente)
    for col in ['nit', 'nit_cliente']:
        if col in df.columns:
            df[col] = df[col].apply(lambda x: str(x).strip() if x is not None else None)

    # Convertir columnas numéricas
    numeric_cols = ['kilometraje', 'kilometraje_inicial', 'kilometraje_actual',
                    'kilometros_totales', 'km_ultimo_montaje', 'precio_vida1',
                    'precio_vida2', 'precio_vida3', 'precio_vida4',
                    'costo_km_vida1', 'costo_km_vida2', 'costo_km_vida3', 'costo_km_vida4',
                    'profundidad_1', 'profundidad_2', 'profundidad_3',
                    'precio_reencauche', 'total_regrabaciones']
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)

    # Convertir booleanos
    bool_cols = ['balanceo', 'reparacion', 'despinche', 'regrabacion',
                 'torqueo', 'inspeccion', 'rotacion', 'activo']
    for col in bool_cols:
        if col in df.columns:
            df[col] = df[col].apply(_to_bool)

    # Nivel como int
    if 'nivel' in df.columns:
        df['nivel'] = pd.to_numeric(df['nivel'], errors='coerce').fillna(1).astype(int)

    # Vida como int
    if 'vida' in df.columns:
        df['vida'] = pd.to_numeric(df['vida'], errors='coerce').fillna(1).astype(int)
    if 'vida_actual' in df.columns:
        df['vida_actual'] = pd.to_numeric(df['vida_actual'], errors='coerce').fillna(1).astype(int)

    # frentes: asegurar que sea JSON válido
    if 'frentes' in df.columns:
        df['frentes'] = df['frentes'].apply(_ensure_json_list)

    return df


# Columnas que calcula la base de datos (fecha_dt, Fase 2): nunca se envían al escribir
# km_llanta (Fase 3): lo calcula la base de datos después de cada cambio en servicios
_COLUMNAS_CALCULADAS = {"fecha_dt", "km_llanta"}

# Cache de columnas por tabla
_table_columns_cache: dict = {}

# Columnas conocidas como fallback si la tabla está vacía
_KNOWN_COLUMNS = {
    "clientes": {"id_cliente", "nit", "nombre_cliente", "frentes", "fecha_creacion"},
    "vehiculos": {"id_vehiculo", "nit_cliente", "marca", "linea", "tipologia", "placa_vehiculo",
                  "frente", "estado", "kilometraje_inicial", "calculo_kms", "fecha_creacion"},
    "llantas": {"id_llanta", "nit_cliente", "marca_llanta", "referencia", "dimension", "vida_actual",
                "disponibilidad", "kilometros_totales", "km_ultimo_montaje", "total_regrabaciones",
                "placa_actual", "posicion_actual", "estado_reencauche", "precio_vida1", "reencauche1",
                "precio_vida2", "reencauche2", "precio_vida3", "reencauche3", "precio_vida4",
                "costo_km_vida1", "costo_km_vida2", "costo_km_vida3", "costo_km_vida4",
                "fecha_creacion", "fecha_modificacion"},
    "servicios": {"id_servicio", "orden_trabajo", "planilla", "fecha", "id_llanta", "placa_vehiculo",
                  "posicion", "posicion_nueva", "vida", "tipologia", "tipo_servicio", "disponibilidad",
                  "kilometraje", "rotacion", "profundidad_1", "profundidad_2", "profundidad_3",
                  "balanceo", "reparacion", "despinche", "regrabacion", "torqueo", "inspeccion",
                  "insumos", "comentario_fvu", "observaciones", "nueva_disponibilidad",
                  "marca_reencauche", "ref_reencauche", "precio_reencauche", "operario",
                  "usuario_registro", "timestamp"},
    "usuarios": {"id_usuario", "usuario", "password_hash", "nivel", "nombre", "clientes_asignados"},
    "alineaciones": {"id_alineacion", "fecha", "placa_vehiculo", "nit_cliente", "kilometraje",
                     "alineador", "angulo_inicial_izq", "angulo_final_izq",
                     "angulo_inicial_der", "angulo_final_der", "observaciones",
                     "usuario_registro", "timestamp"},
}

def _get_table_columns(table_name: str) -> set | None:
    """Obtiene las columnas de una tabla (cacheado)."""
    if table_name in _table_columns_cache:
        return _table_columns_cache[table_name]
    try:
        sb = get_supabase_client()
        # Leer una fila para obtener las columnas
        resp = sb.table(table_name).select("*").limit(1).execute()
        if resp.data:
            cols = set(resp.data[0].keys())
            _table_columns_cache[table_name] = cols
            return cols
    except:
        pass
    # Fallback a columnas conocidas
    if table_name in _KNOWN_COLUMNS:
        return _KNOWN_COLUMNS[table_name]
    return None


def _normalize_nit(x) -> str:
    """Normaliza NIT a string preservando ceros iniciales. Solo quita .0 de floats."""
    if pd.isna(x) or x is None or x == '':
        return ''
    # Si es float (ej: 1234567890.0), convertir a int para quitar .0
    if isinstance(x, float):
        return str(int(x))
    # Si es int, convertir a string directo
    if isinstance(x, int):
        return str(x)
    # Si es string, preservar tal cual (no hacer int(float()) que pierde ceros)
    s = str(x).strip()
    # Solo quitar .0 si termina en .0 (vino como "1234567890.0")
    if s.endswith('.0') and s[:-2].isdigit():
        return s[:-2]
    return s


def _is_numeric(val) -> bool:
    try:
        float(val)
        return True
    except (ValueError, TypeError):
        return False


def _to_bool(val) -> bool:
    if isinstance(val, bool):
        return val
    if pd.isna(val) or val is None or val == '':
        return False
    s = str(val).strip().lower()
    return s in ('true', '1', 'sí', 'si', 'yes')


def _limpiar_clientes_asignados(valor) -> str:
    if pd.isna(valor) or valor == '' or valor is None:
        return ''
    if isinstance(valor, (int, float)):
        return str(int(valor))
    valor_str = str(valor)
    nits = []
    for nit in valor_str.split(','):
        nit = nit.strip()
        if nit:
            # Preservar el NIT como string, solo quitar .0 si aplica
            nits.append(_normalize_nit(nit))
    return ','.join(nits)


def _clean_records(records: list) -> list:
    """Limpia valores NaN/inf/numpy types de los records para que sean JSON-serializables."""
    import json
    import math
    import numpy as np

    def _sanitize_value(v):
        if v is None:
            return None
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            return None
        if isinstance(v, (np.integer,)):
            return int(v)
        if isinstance(v, (np.floating,)):
            val = float(v)
            return None if (math.isnan(val) or math.isinf(val)) else val
        if isinstance(v, np.bool_):
            return bool(v)
        if isinstance(v, np.ndarray):
            return v.tolist()
        if hasattr(v, 'isoformat'):
            return v.isoformat()
        if isinstance(v, (dict, list)):
            # Recursively sanitize nested structures
            return json.loads(json.dumps(v, default=str))
        return v

    cleaned = []
    for record in records:
        clean = {k: _sanitize_value(v) for k, v in record.items()}
        cleaned.append(clean)
    return cleaned


def _ensure_json_list(val):
    """Asegura que el valor sea una lista JSON válida."""
    import json
    if val is None or (isinstance(val, str) and val.strip() == ''):
        return []
    if isinstance(val, list):
        return val
    if isinstance(val, str):
        try:
            parsed = json.loads(val.replace("'", '"'))
            return parsed if isinstance(parsed, list) else [parsed]
        except:
            return [val]
    return [str(val)]
