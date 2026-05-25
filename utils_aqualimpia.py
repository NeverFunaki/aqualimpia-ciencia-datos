"""
Módulo de funciones para el análisis de datos de AquaLimpia S.A.

"""

import numpy as np
import pandas as pd
from scipy import stats
from scipy.stats import shapiro, kruskal
from joblib import Parallel, delayed
import warnings
warnings.filterwarnings('ignore')


# ─────────────────────────────────────────────
# 1. FUNCIONES DE CARGA Y VALIDACIÓN DE DATOS
# ─────────────────────────────────────────────

def cargar_dataset(ruta: str) -> pd.DataFrame:
    """
    Carga el dataset desde un archivo Excel y convierte la columna de fecha.

    Parámetros
    ----------
    ruta : str
        Ruta al archivo .xlsx

    Retorna
    -------
    pd.DataFrame con fechas parseadas
    """
    df = pd.read_excel(ruta)
    df['fecha_registro'] = pd.to_datetime(df['fecha_registro'])
    df = df.sort_values('fecha_registro').reset_index(drop=True)
    return df


def evaluar_calidad_datos(df: pd.DataFrame) -> dict:
    """
    Evalúa la calidad del dataset:
    valores nulos, duplicados, outliers y rangos físicos plausibles.

    Parámetros
    ----------
    df : pd.DataFrame

    Retorna
    -------
    dict con métricas de calidad
    """
    reporte = {}

    # Valores nulos
    reporte['valores_nulos'] = df.isnull().sum().to_dict()
    reporte['porcentaje_nulos'] = (df.isnull().mean() * 100).round(2).to_dict()

    # Duplicados
    reporte['filas_duplicadas'] = int(df.duplicated().sum())

    # Outliers por columna numérica (método IQR)
    columnas_num = df.select_dtypes(include=np.number).columns.tolist()
    outliers = {}
    for col in columnas_num:
        q1, q3 = np.percentile(df[col].dropna(), [25, 75])
        iqr = q3 - q1
        lim_inf = q1 - 1.5 * iqr
        lim_sup = q3 + 1.5 * iqr
        n_out = int(((df[col] < lim_inf) | (df[col] > lim_sup)).sum())
        outliers[col] = {'n_outliers': n_out, 'lim_inf': round(lim_inf, 2),
                         'lim_sup': round(lim_sup, 2)}
    reporte['outliers_iqr'] = outliers

    # Rangos físicos plausibles
    validaciones = {
        'pH fuera de rango (6.0-9.0)': int(
            ((df['pH_entrada'] < 6.0) | (df['pH_entrada'] > 9.0)).sum()),
        'DBO salida negativa': int((df['DBO_salida_mg_L'] < 0).sum()),
        'Caudal <= 0': int((df['caudal_entrada_m3_d'] <= 0).sum()),
        'DBO salida > DBO entrada': int(
            (df['DBO_salida_mg_L'] > df['DBO_entrada_mg_L']).sum()),
    }
    reporte['validaciones_fisicas'] = validaciones

    return reporte


# ─────────────────────────────────────────────
# 2. FUNCIONES DE INGENIERÍA DE CARACTERÍSTICAS
# ─────────────────────────────────────────────

def calcular_eficiencia_dbo(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula la eficiencia de remoción de DBO (%) y la eficiencia energética.

    Parámetros
    ----------
    df : pd.DataFrame

    Retorna
    -------
    pd.DataFrame con columnas adicionales
    """
    df = df.copy()
    df['eficiencia_remocion_DBO'] = np.where(
        df['DBO_entrada_mg_L'] > 0,
        ((df['DBO_entrada_mg_L'] - df['DBO_salida_mg_L']) /
         df['DBO_entrada_mg_L']) * 100,
        np.nan
    ).round(2)

    # Eficiencia energética: kWh por m³ tratado
    df['eficiencia_energetica_kWh_m3'] = np.where(
        df['caudal_entrada_m3_d'] > 0,
        (df['energia_aeracion_kWh'] / df['caudal_entrada_m3_d']).round(4),
        np.nan
    )

    # Carga contaminante total (DBO × caudal)
    df['carga_DBO_kg_d'] = (
        df['DBO_entrada_mg_L'] * df['caudal_entrada_m3_d'] / 1000
    ).round(2)

    # Mes de registro
    df['mes'] = df['fecha_registro'].dt.to_period('M').astype(str)

    return df


def clasificar_alerta_operativa(df: pd.DataFrame,
                                 umbral_eficiencia: float = 75.0,
                                 umbral_dbo_salida: float = 30.0) -> pd.DataFrame:
    """
    Clasifica cada registro con un nivel de alerta operativa.

    Niveles:
      - 'CRÍTICO': DBO salida > 45 o eficiencia < 60%
      - 'ALERTA':  DBO salida entre 30-45 o eficiencia entre 60-75%
      - 'NORMAL':  resto

    Parámetros
    ----------
    df : pd.DataFrame (debe tener eficiencia_remocion_DBO)
    umbral_eficiencia : float
    umbral_dbo_salida : float

    Retorna
    -------
    pd.DataFrame con columna 'alerta_operativa'
    """
    df = df.copy()

    condiciones = [
        (df['DBO_salida_mg_L'] > 45) | (df['eficiencia_remocion_DBO'] < 60),
        ((df['DBO_salida_mg_L'] > umbral_dbo_salida) &
         (df['DBO_salida_mg_L'] <= 45)) |
        ((df['eficiencia_remocion_DBO'] >= 60) &
         (df['eficiencia_remocion_DBO'] < umbral_eficiencia)),
    ]
    opciones = ['CRÍTICO', 'ALERTA']
    df['alerta_operativa'] = np.select(condiciones, opciones, default='NORMAL')

    return df


# ─────────────────────────────────────────────
# 3. FUNCIONES ESTADÍSTICAS (NumPy + SciPy)
# ─────────────────────────────────────────────

def estadisticas_por_planta(df: pd.DataFrame, columna: str) -> pd.DataFrame:
    """
    Calcula estadísticas descriptivas completas por planta para una variable.

    Parámetros
    ----------
    df : pd.DataFrame
    columna : str  nombre de la variable a analizar

    Retorna
    -------
    pd.DataFrame con estadísticas por planta
    """
    resultados = []
    for planta, grupo in df.groupby('planta'):
        valores = grupo[columna].dropna().values
        stat, p_norm = shapiro(valores) if len(valores) >= 3 else (np.nan, np.nan)
        resultados.append({
            'planta': planta,
            'n': len(valores),
            'media': np.mean(valores).round(2),
            'mediana': np.median(valores).round(2),
            'desv_std': np.std(valores, ddof=1).round(2),
            'cv_%': (np.std(valores, ddof=1) / np.mean(valores) * 100).round(2),
            'p25': np.percentile(valores, 25).round(2),
            'p75': np.percentile(valores, 75).round(2),
            'min': np.min(valores).round(2),
            'max': np.max(valores).round(2),
            'shapiro_p': round(float(p_norm), 4) if not np.isnan(p_norm) else np.nan,
            'es_normal': 'Sí' if (not np.isnan(p_norm) and p_norm > 0.05) else 'No',
        })
    return pd.DataFrame(resultados)


def test_diferencias_plantas(df: pd.DataFrame, columna: str) -> dict:
    """
    Aplica el test de Kruskal-Wallis para comparar la variable entre plantas.
    (No paramétrico, no asume normalidad.)

    Parámetros
    ----------
    df : pd.DataFrame
    columna : str

    Retorna
    -------
    dict con estadístico H, p-valor e interpretación
    """
    grupos = [g[columna].dropna().values
              for _, g in df.groupby('planta')]
    if len(grupos) < 2:
        return {'error': 'Se necesitan al menos 2 grupos'}

    h_stat, p_val = kruskal(*grupos)
    return {
        'test': 'Kruskal-Wallis',
        'columna': columna,
        'H_estadistico': round(h_stat, 4),
        'p_valor': round(p_val, 6),
        'interpretacion': (
            'Existen diferencias estadísticamente significativas entre plantas (p < 0.05)'
            if p_val < 0.05
            else 'No hay diferencias estadísticamente significativas entre plantas (p ≥ 0.05)'
        )
    }


def correlacion_spearman(df: pd.DataFrame,
                          var_x: str, var_y: str) -> dict:
    """
    Calcula la correlación de Spearman entre dos variables.

    Parámetros
    ----------
    df : pd.DataFrame
    var_x, var_y : str  nombres de columnas

    Retorna
    -------
    dict con coeficiente y p-valor
    """
    x = df[var_x].dropna()
    y = df[var_y].dropna()
    idx = x.index.intersection(y.index)
    rho, p = stats.spearmanr(x[idx], y[idx])
    return {
        'variables': f'{var_x} vs {var_y}',
        'rho_spearman': round(rho, 4),
        'p_valor': round(p, 6),
        'interpretacion': (
            'Correlación significativa' if p < 0.05 else 'Sin correlación significativa'
        )
    }


# ─────────────────────────────────────────────
# 4. FUNCIONES CON JOBLIB (PARALELISMO)
# ─────────────────────────────────────────────

def _calcular_estadisticas_columna(df: pd.DataFrame, col: str) -> dict:
    """Función auxiliar para procesamiento paralelo."""
    valores = df[col].dropna().values
    if len(valores) == 0:
        return {'columna': col}
    return {
        'columna': col,
        'media': round(np.mean(valores), 3),
        'std': round(np.std(valores, ddof=1), 3),
        'skewness': round(float(stats.skew(valores)), 3),
        'kurtosis': round(float(stats.kurtosis(valores)), 3),
        'rango': round(float(np.ptp(valores)), 3),
    }


def analisis_multicolumna_paralelo(df: pd.DataFrame,
                                    columnas: list,
                                    n_jobs: int = -1) -> pd.DataFrame:
    """
    Calcula estadísticas avanzadas para múltiples columnas en paralelo
    usando Joblib.

    Parámetros
    ----------
    df : pd.DataFrame
    columnas : list  lista de nombres de columnas numéricas
    n_jobs : int  número de procesos paralelos (-1 = todos los núcleos)

    Retorna
    -------
    pd.DataFrame con resultados por columna
    """
    resultados = Parallel(n_jobs=n_jobs)(
        delayed(_calcular_estadisticas_columna)(df, col) for col in columnas
    )
    return pd.DataFrame(resultados)


# ─────────────────────────────────────────────
# 5. FUNCIONES DE EXPORTACIÓN
# ─────────────────────────────────────────────

def exportar_reporte_operaciones(df: pd.DataFrame, ruta_salida: str) -> None:
    """
    Genera archivo Excel para el Área de Operaciones con columnas relevantes
    y formato condicional de alertas.

    Parámetros
    ----------
    df : pd.DataFrame (procesado con eficiencia y alertas)
    ruta_salida : str  ruta del archivo .xlsx de salida
    """
    import openpyxl
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    columnas = ['fecha_registro', 'planta', 'caudal_entrada_m3_d',
                'DBO_entrada_mg_L', 'DBO_salida_mg_L',
                'eficiencia_remocion_DBO', 'energia_aeracion_kWh',
                'lodos_generados_kg_d', 'alerta_operativa']

    df_op = df[columnas].copy()
    df_op['fecha_registro'] = df_op['fecha_registro'].dt.strftime('%Y-%m-%d')

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Operaciones'

    # Encabezados
    encabezados = ['Fecha', 'Planta', 'Caudal (m³/d)', 'DBO Entrada (mg/L)',
                   'DBO Salida (mg/L)', 'Efic. Remoción DBO (%)',
                   'Energía Aireación (kWh)', 'Lodos (kg/d)', 'Alerta']

    header_fill = PatternFill('solid', start_color='1F4E79', end_color='1F4E79')
    header_font = Font(color='FFFFFF', bold=True, size=11)
    thin = Side(style='thin')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for c_idx, encabezado in enumerate(encabezados, 1):
        cell = ws.cell(row=1, column=c_idx, value=encabezado)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = border

    # Colores de alerta
    colores = {'CRÍTICO': 'FF0000', 'ALERTA': 'FFC000', 'NORMAL': '92D050'}

    for r_idx, row in df_op.iterrows():
        excel_row = r_idx + 2
        alerta = row['alerta_operativa']
        fill_color = colores.get(alerta, 'FFFFFF')
        alert_fill = PatternFill('solid', start_color=fill_color, end_color=fill_color)

        for c_idx, valor in enumerate(row, 1):
            cell = ws.cell(row=excel_row, column=c_idx, value=valor)
            cell.border = border
            cell.alignment = Alignment(horizontal='center')
            if c_idx == len(encabezados):  # columna alerta
                cell.fill = alert_fill
                cell.font = Font(bold=True)

    # Ancho columnas
    anchos = [14, 16, 14, 16, 14, 20, 18, 14, 12]
    for i, ancho in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(i)].width = ancho

    ws.freeze_panes = 'A2'
    wb.save(ruta_salida)


def exportar_reporte_ambiental(df: pd.DataFrame, ruta_salida: str) -> None:
    """
    Genera archivo Excel para el Área de Gestión Ambiental.

    Parámetros
    ----------
    df : pd.DataFrame (procesado)
    ruta_salida : str
    """
    import openpyxl
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    columnas = ['fecha_registro', 'planta', 'DBO_salida_mg_L',
                'eficiencia_remocion_DBO', 'cumplimiento_norma', 'alerta_operativa']

    df_amb = df[columnas].copy()
    df_amb['fecha_registro'] = df_amb['fecha_registro'].dt.strftime('%Y-%m-%d')
    df_amb['cumplimiento_norma'] = df_amb['cumplimiento_norma'].map(
        {1: 'CUMPLE', 0: 'NO CUMPLE'})

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Gestion Ambiental'

    encabezados = ['Fecha', 'Planta', 'DBO Efluente (mg/L)',
                   'Efic. Remoción DBO (%)', 'Cumplimiento Normativo', 'Alerta']

    header_fill = PatternFill('solid', start_color='375623', end_color='375623')
    header_font = Font(color='FFFFFF', bold=True, size=11)
    thin = Side(style='thin')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for c_idx, h in enumerate(encabezados, 1):
        cell = ws.cell(row=1, column=c_idx, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = border

    for r_idx, row in df_amb.iterrows():
        excel_row = r_idx + 2
        cumple = row['cumplimiento_norma']
        fill_cumple = PatternFill('solid',
                                   start_color='92D050' if cumple == 'CUMPLE' else 'FF0000',
                                   end_color='92D050' if cumple == 'CUMPLE' else 'FF0000')
        for c_idx, valor in enumerate(row, 1):
            cell = ws.cell(row=excel_row, column=c_idx, value=valor)
            cell.border = border
            cell.alignment = Alignment(horizontal='center')
            if c_idx == 5:  # cumplimiento
                cell.fill = fill_cumple
                cell.font = Font(bold=True)

    anchos = [14, 16, 18, 20, 20, 12]
    for i, ancho in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(i)].width = ancho

    ws.freeze_panes = 'A2'

    # Hoja resumen mensual
    ws2 = wb.create_sheet('Resumen Mensual')
    df_mes = df.copy()
    df_mes['mes'] = df_mes['fecha_registro'].dt.to_period('M').astype(str)
    resumen = df_mes.groupby(['mes', 'planta']).agg(
        n_registros=('DBO_salida_mg_L', 'count'),
        DBO_salida_promedio=('DBO_salida_mg_L', 'mean'),
        eficiencia_promedio=('eficiencia_remocion_DBO', 'mean'),
        tasa_cumplimiento=('cumplimiento_norma', 'mean')
    ).round(2).reset_index()

    enc2 = ['Mes', 'Planta', 'N Registros', 'DBO Salida Prom (mg/L)',
            'Efic. Prom (%)', 'Tasa Cumplimiento']
    for c, h in enumerate(enc2, 1):
        cell = ws2.cell(row=1, column=c, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center')
        cell.border = border

    for r, row in resumen.iterrows():
        for c, v in enumerate(row, 1):
            cell = ws2.cell(row=r + 2, column=c, value=v)
            cell.border = border
            cell.alignment = Alignment(horizontal='center')

    for i, ancho in enumerate([12, 16, 12, 20, 14, 18], 1):
        ws2.column_dimensions[get_column_letter(i)].width = ancho

    wb.save(ruta_salida)
