"""

Dependencias: pandas, numpy, scipy, joblib, matplotlib, seaborn, openpyxl

"""

import sys
import os
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns
from pathlib import Path

# Importar módulo propio
sys.path.insert(0, os.path.dirname(__file__))
from utils_aqualimpia import (
    cargar_dataset,
    evaluar_calidad_datos,
    calcular_eficiencia_dbo,
    clasificar_alerta_operativa,
    estadisticas_por_planta,
    test_diferencias_plantas,
    correlacion_spearman,
    analisis_multicolumna_paralelo,
    exportar_reporte_operaciones,
    exportar_reporte_ambiental,
)

# ─── Configuración ─────────────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).parent
DATA_PATH  = BASE_DIR / 'dataset_set_A_aguas_residuales.xlsx'
OUTPUT_DIR = BASE_DIR / 'output'
GRAFICOS   = BASE_DIR / 'graficos'

OUTPUT_DIR.mkdir(exist_ok=True)
GRAFICOS.mkdir(exist_ok=True)

PALETA = {'Planta Norte': '#2196F3', 'Planta Centro': '#FF9800', 'Planta Sur': '#4CAF50'}
sns.set_theme(style='whitegrid', font_scale=1.1)

# ─── PASO 1: CARGA Y PROCESAMIENTO ─────────────────────────────────────────────
print("=" * 60)
print("  AQUALIMPIA S.A. — ANÁLISIS DE DATOS SEMANA 8")
print("=" * 60)
print("\n[1/6] Cargando dataset...")

df_raw = cargar_dataset(str(DATA_PATH))
print(f"      Registros cargados: {len(df_raw)} | Variables: {df_raw.shape[1]}")

# ─── PASO 2: CALIDAD DE DATOS ──────────────────────────────────────────────────
print("\n[2/6] Evaluando calidad de datos...")
calidad = evaluar_calidad_datos(df_raw)

print(f"      Valores nulos totales: {sum(calidad['valores_nulos'].values())}")
print(f"      Filas duplicadas: {calidad['filas_duplicadas']}")
print("      Validaciones físicas:")
for k, v in calidad['validaciones_fisicas'].items():
    print(f"        • {k}: {v}")

# ─── PASO 3: INGENIERÍA DE CARACTERÍSTICAS ─────────────────────────────────────
print("\n[3/6] Calculando eficiencia y alertas...")
df = calcular_eficiencia_dbo(df_raw)
df = clasificar_alerta_operativa(df)

print(f"      Eficiencia DBO media: {df['eficiencia_remocion_DBO'].mean():.1f}%")
print(f"      Alertas operativas:")
for nivel, cnt in df['alerta_operativa'].value_counts().items():
    print(f"        • {nivel}: {cnt} registros")

# ─── PASO 4: ANÁLISIS ESTADÍSTICO ─────────────────────────────────────────────
print("\n[4/6] Análisis estadístico...")

# 4a. Estadísticas por planta
stats_dbo = estadisticas_por_planta(df, 'DBO_salida_mg_L')
stats_efic = estadisticas_por_planta(df, 'eficiencia_remocion_DBO')
print("\n  Estadísticas DBO Salida por Planta:")
print(stats_dbo[['planta','n','media','mediana','desv_std','es_normal']].to_string(index=False))

# 4b. Test Kruskal-Wallis
kw_dbo  = test_diferencias_plantas(df, 'DBO_salida_mg_L')
kw_efic = test_diferencias_plantas(df, 'eficiencia_remocion_DBO')
print(f"\n  Kruskal-Wallis DBO salida: H={kw_dbo['H_estadistico']}, p={kw_dbo['p_valor']}")
print(f"  → {kw_dbo['interpretacion']}")

# 4c. Correlaciones Spearman
corr1 = correlacion_spearman(df, 'caudal_entrada_m3_d', 'DBO_salida_mg_L')
corr2 = correlacion_spearman(df, 'DBO_entrada_mg_L', 'eficiencia_remocion_DBO')
corr3 = correlacion_spearman(df, 'energia_aeracion_kWh', 'eficiencia_remocion_DBO')
print(f"\n  Correlaciones Spearman:")
for c in [corr1, corr2, corr3]:
    print(f"    • {c['variables']}: ρ={c['rho_spearman']}, p={c['p_valor']} → {c['interpretacion']}")

# 4d. Análisis paralelo con Joblib
cols_num = ['caudal_entrada_m3_d', 'DBO_entrada_mg_L', 'DBO_salida_mg_L',
            'eficiencia_remocion_DBO', 'energia_aeracion_kWh', 'lodos_generados_kg_d']
print("\n  Análisis multi-columna paralelo (Joblib):")
df_estadisticas_avanzadas = analisis_multicolumna_paralelo(df, cols_num, n_jobs=2)
print(df_estadisticas_avanzadas.to_string(index=False))

# ─── PASO 5: GRÁFICOS ─────────────────────────────────────────────────────────
print("\n[5/6] Generando gráficos...")


def guardar(nombre):
    ruta = GRAFICOS / nombre
    plt.tight_layout()
    plt.savefig(ruta, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"      ✓ {nombre}")


# G1: Cumplimiento normativo por planta
fig, ax = plt.subplots(figsize=(8, 5))
cumpl = df.groupby('planta')['cumplimiento_norma'].mean() * 100
colores = [PALETA[p] for p in cumpl.index]
bars = ax.bar(cumpl.index, cumpl.values, color=colores, edgecolor='white', linewidth=1.5)
ax.axhline(50, color='red', linestyle='--', alpha=0.6, label='50%')
ax.set_title('Tasa de Cumplimiento Normativo por Planta (%)', fontsize=13, fontweight='bold')
ax.set_ylabel('Tasa de Cumplimiento (%)')
ax.set_ylim(0, 100)
for bar, val in zip(bars, cumpl.values):
    ax.text(bar.get_x() + bar.get_width()/2, val + 1.5, f'{val:.1f}%',
            ha='center', fontsize=11, fontweight='bold')
guardar('g1_cumplimiento_por_planta.png')

# G2: Evolución temporal DBO salida
fig, ax = plt.subplots(figsize=(10, 5))
for planta, grupo in df.groupby('planta'):
    grupo_mes = grupo.set_index('fecha_registro')['DBO_salida_mg_L'].resample('W').mean()
    ax.plot(grupo_mes.index, grupo_mes.values, label=planta,
            color=PALETA[planta], linewidth=2, marker='o', markersize=3)
ax.axhline(30, color='red', linestyle='--', alpha=0.7, label='Límite norma (30 mg/L)')
ax.set_title('Evolución Semanal de DBO Salida por Planta', fontsize=13, fontweight='bold')
ax.set_ylabel('DBO Salida (mg/L)')
ax.set_xlabel('Fecha')
ax.legend(loc='upper right')
guardar('g2_evolucion_dbo_salida.png')

# G3: Boxplot eficiencia de remoción por planta
fig, ax = plt.subplots(figsize=(8, 5))
data_box = [df[df['planta'] == p]['eficiencia_remocion_DBO'].dropna().values
            for p in ['Planta Norte', 'Planta Centro', 'Planta Sur']]
bp = ax.boxplot(data_box, patch_artist=True, notch=False,
                medianprops=dict(color='black', linewidth=2))
for patch, color in zip(bp['boxes'], PALETA.values()):
    patch.set_facecolor(color)
    patch.set_alpha(0.7)
ax.set_xticklabels(['Planta Norte', 'Planta Centro', 'Planta Sur'])
ax.set_title('Distribución de Eficiencia de Remoción DBO por Planta', fontsize=13, fontweight='bold')
ax.set_ylabel('Eficiencia Remoción DBO (%)')
ax.axhline(75, color='darkorange', linestyle='--', alpha=0.7, label='Umbral operativo 75%')
ax.legend()
guardar('g3_boxplot_eficiencia.png')

# G4: Distribución de alertas operativas
fig, ax = plt.subplots(figsize=(7, 5))
alertas = df.groupby(['planta', 'alerta_operativa']).size().unstack(fill_value=0)
colores_alertas = {'NORMAL': '#4CAF50', 'ALERTA': '#FFC107', 'CRÍTICO': '#F44336'}
cols_ord = [c for c in ['NORMAL', 'ALERTA', 'CRÍTICO'] if c in alertas.columns]
alertas[cols_ord].plot(kind='bar', ax=ax,
                       color=[colores_alertas[c] for c in cols_ord],
                       edgecolor='white', linewidth=1.5)
ax.set_title('Distribución de Alertas Operativas por Planta', fontsize=13, fontweight='bold')
ax.set_ylabel('Cantidad de Registros')
ax.set_xlabel('')
ax.tick_params(axis='x', rotation=20)
ax.legend(title='Nivel de Alerta')
guardar('g4_alertas_por_planta.png')

# G5: Scatter caudal vs DBO salida
fig, ax = plt.subplots(figsize=(8, 5))
for planta, grupo in df.groupby('planta'):
    ax.scatter(grupo['caudal_entrada_m3_d'], grupo['DBO_salida_mg_L'],
               label=planta, color=PALETA[planta], alpha=0.6, s=40)
m, b = np.polyfit(df['caudal_entrada_m3_d'], df['DBO_salida_mg_L'], 1)
xr = np.linspace(df['caudal_entrada_m3_d'].min(), df['caudal_entrada_m3_d'].max(), 100)
ax.plot(xr, m * xr + b, 'k--', alpha=0.5, label='Tendencia general')
ax.set_title('Caudal de Entrada vs DBO de Salida', fontsize=13, fontweight='bold')
ax.set_xlabel('Caudal Entrada (m³/d)')
ax.set_ylabel('DBO Salida (mg/L)')
ax.legend()
guardar('g5_scatter_caudal_dbo.png')

# G6: Heatmap correlaciones
fig, ax = plt.subplots(figsize=(9, 7))
corr_matrix = df[cols_num + ['cumplimiento_norma']].corr(method='spearman').round(2)
mask = np.zeros_like(corr_matrix, dtype=bool)
mask[np.triu_indices_from(mask, k=1)] = True
sns.heatmap(corr_matrix, annot=True, fmt='.2f', cmap='RdBu_r',
            center=0, ax=ax, linewidths=0.5, mask=mask,
            annot_kws={'size': 9})
ax.set_title('Matriz de Correlación Spearman\n(Variables del Proceso)', fontsize=13, fontweight='bold')
guardar('g6_heatmap_correlaciones.png')

# ─── PASO 6: EXPORTAR REPORTES ─────────────────────────────────────────────────
print("\n[6/6] Exportando reportes Excel...")
exportar_reporte_operaciones(df, str(OUTPUT_DIR / 'reporte_operaciones.xlsx'))
print("      ✓ reporte_operaciones.xlsx")

exportar_reporte_ambiental(df, str(OUTPUT_DIR / 'reporte_gestion_ambiental.xlsx'))
print("      ✓ reporte_gestion_ambiental.xlsx")

# Guardar dataset procesado
df.to_excel(str(OUTPUT_DIR / 'dataset_procesado.xlsx'), index=False)
print("      ✓ dataset_procesado.xlsx")

# Guardar estadísticas como CSV
stats_dbo.to_csv(str(OUTPUT_DIR / 'estadisticas_dbo_por_planta.csv'), index=False)
df_estadisticas_avanzadas.to_csv(str(OUTPUT_DIR / 'estadisticas_avanzadas.csv'), index=False)

print("\n" + "=" * 60)
print("  ANÁLISIS COMPLETADO EXITOSAMENTE")
print(f"  Reportes en: {OUTPUT_DIR}")
print(f"  Gráficos en: {GRAFICOS}")
print("=" * 60)
