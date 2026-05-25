# AquaLimpia S.A. — Proyecto de Ciencia de Datos
## Análisis de Desempeño de Plantas de Tratamiento de Aguas Residuales

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/)
[![Pandas](https://img.shields.io/badge/Pandas-2.x-green.svg)](https://pandas.pydata.org/)
[![NumPy](https://img.shields.io/badge/NumPy-1.26+-orange.svg)](https://numpy.org/)
[![SciPy](https://img.shields.io/badge/SciPy-1.11+-red.svg)](https://scipy.org/)
[![Joblib](https://img.shields.io/badge/Joblib-1.3+-yellow.svg)](https://joblib.readthedocs.io/)

---

## 1. Descripción del Proyecto

Este proyecto desarrolla un análisis exploratorio y estadístico del desempeño operativo de las plantas de tratamiento de aguas residuales de **AquaLimpia S.A.**, con el objetivo de apoyar la toma de decisiones en las áreas de **Operaciones** y **Gestión Ambiental**.

### Problema Central
La empresa ha detectado incumplimientos intermitentes en parámetros de calidad del efluente —especialmente en DBO (Demanda Biológica de Oxígeno)— sin un patrón definido, lo que dificulta la anticipación de riesgos regulatorios.

### Preguntas de Investigación
1. ¿Existen diferencias significativas en la calidad del efluente entre plantas?
2. ¿Qué variables operativas influyen en la eficiencia de remoción de DBO?
3. ¿Cuál es la distribución temporal de los incumplimientos normativos?
4. ¿Qué alertas operativas requieren atención prioritaria?

---

## 2. Estructura del Repositorio

```
aqualimpia/
│
├── dataset_set_A_aguas_residuales.xlsx   # Dataset original
│
├── analisis_principal.py                  # Script principal del pipeline
├── utils_aqualimpia.py                    # Módulo de funciones utilitarias
├── dashboard_aqualimpia.html              # Dashboard interactivo
│
├── output/
│   ├── reporte_operaciones.xlsx           # Reporte Área de Operaciones
│   ├── reporte_gestion_ambiental.xlsx     # Reporte Área de Gestión Ambiental
│   ├── dataset_procesado.xlsx             # Dataset con variables calculadas
│   ├── estadisticas_dbo_por_planta.csv    # Estadísticas descriptivas DBO
│   └── estadisticas_avanzadas.csv         # Estadísticas avanzadas (Joblib)
│
├── graficos/
│   ├── g1_cumplimiento_por_planta.png
│   ├── g2_evolucion_dbo_salida.png
│   ├── g3_boxplot_eficiencia.png
│   ├── g4_alertas_por_planta.png
│   ├── g5_scatter_caudal_dbo.png
│   └── g6_heatmap_correlaciones.png
│
└── README.md                              # Este documento
```

---

## 3. Dataset

| Variable | Descripción | Unidad |
|---|---|---|
| `fecha_registro` | Fecha de medición | YYYY-MM-DD |
| `planta` | Planta de tratamiento | Categórica |
| `caudal_entrada_m3_d` | Caudal diario de entrada | m³/día |
| `DBO_entrada_mg_L` | DBO en agua cruda | mg/L |
| `SST_entrada_mg_L` | Sólidos Suspendidos Totales entrada | mg/L |
| `pH_entrada` | pH del afluente | Adimensional |
| `energia_aeracion_kWh` | Consumo energético en aireación | kWh |
| `lodos_generados_kg_d` | Producción de lodos | kg/día |
| `DBO_salida_mg_L` | DBO en efluente tratado | mg/L |
| `cumplimiento_norma` | Cumple normativa ambiental (1=Sí, 0=No) | Binaria |

**Período:** 2025-07-01 al 2025-10-28 | **N:** 200 registros | **Plantas:** 3

---

## 4. Variables Calculadas (Ingeniería de Características)

| Variable Derivada | Fórmula | Descripción |
|---|---|---|
| `eficiencia_remocion_DBO` | `(DBO_entrada - DBO_salida) / DBO_entrada × 100` | % de remoción de DBO |
| `eficiencia_energetica_kWh_m3` | `energia_aeracion / caudal_entrada` | kWh por m³ tratado |
| `carga_DBO_kg_d` | `DBO_entrada × caudal_entrada / 1000` | Carga contaminante diaria |
| `alerta_operativa` | Clasificación NORMAL / ALERTA / CRÍTICO | Basada en DBO salida y eficiencia |
| `mes` | Período mensual | Para análisis temporal |

---

## 5. Dependencias y Entorno

### Instalación
```bash
pip install pandas numpy scipy joblib matplotlib seaborn openpyxl
```

### Versiones Utilizadas
```
pandas>=2.0.0
numpy>=1.26.0
scipy>=1.11.0
joblib>=1.3.0
matplotlib>=3.8.0
seaborn>=0.13.0
openpyxl>=3.1.0
```

---

## 6. Ejecución del Pipeline

```bash
# Clonar repositorio
git clone https://github.com/usuario/aqualimpia-analisis.git
cd aqualimpia-analisis

# Instalar dependencias
pip install -r requirements.txt

# Ejecutar análisis completo
python analisis_principal.py
```

El script ejecuta automáticamente los siguientes pasos:
1. Carga y validación del dataset
2. Evaluación de calidad de datos
3. Ingeniería de características (eficiencia, alertas)
4. Análisis estadístico descriptivo e inferencial
5. Generación de gráficos (6 visualizaciones)
6. Exportación de reportes por área

---

## 7. Módulo `utils_aqualimpia.py`

El módulo centraliza todas las funciones reutilizables del proyecto, organizadas en 5 categorías:

### Carga y Validación
- `cargar_dataset(ruta)` — Lectura y parseo de fechas
- `evaluar_calidad_datos(df)` — Detección de nulos, duplicados y outliers

### Ingeniería de Características
- `calcular_eficiencia_dbo(df)` — Variables derivadas con **NumPy**
- `clasificar_alerta_operativa(df)` — Clasificación multinivel con `np.select`

### Análisis Estadístico (SciPy)
- `estadisticas_por_planta(df, col)` — Descriptivos + test de Shapiro-Wilk
- `test_diferencias_plantas(df, col)` — Test de **Kruskal-Wallis** (no paramétrico)
- `correlacion_spearman(df, x, y)` — Correlación de **Spearman**

### Procesamiento Paralelo (Joblib)
- `analisis_multicolumna_paralelo(df, cols)` — Estadísticas avanzadas en paralelo

### Exportación
- `exportar_reporte_operaciones(df, ruta)` — Excel con alertas coloreadas
- `exportar_reporte_ambiental(df, ruta)` — Excel con resumen mensual

---

## 8. Resultados Principales

### Hallazgos Estadísticos
- La **tasa global de cumplimiento** normativo es del **22.5%**, evidenciando un problema sistemático.
- No existen diferencias estadísticamente significativas en DBO de salida entre plantas (Kruskal-Wallis: H=0.054, p=0.973), lo que sugiere que el problema es **transversal a todas las plantas**.
- La **eficiencia de remoción de DBO** promedio es 87.1%, con baja variabilidad (CV=3.6%), indicando que el proceso biológico funciona; el problema está en los niveles de carga de entrada.
- El caudal de entrada no correlaciona significativamente con la DBO de salida (ρ=0.11, p=0.13).

### Distribución de Alertas
| Nivel | Registros | % |
|---|---|---|
| NORMAL | 73 | 36.5% |
| ALERTA | 73 | 36.5% |
| CRÍTICO | 54 | 27.0% |

---

## 9. Calidad de Datos

| Aspecto | Resultado |
|---|---|
| Valores nulos | 0 (0%) |
| Filas duplicadas | 0 |
| pH fuera de rango físico | 0 |
| DBO salida negativa | 0 |
| DBO salida > DBO entrada | 0 |
| Outliers (IQR) en DBO_salida | Detectados — ver reporte |

**Limitaciones Identificadas:**
- Período de análisis limitado (4 meses); se recomienda extender a 12+ meses.
- No se registran variables meteorológicas ni de tipo de afluente industrial/urbano.
- La variable `cumplimiento_norma` es binaria y no captura magnitud del incumplimiento.
- Ausencia de registros en tiempo real; el análisis es batch.

---

## 10. Flujo de Trabajo Reproducible

```
[Raw Data] → cargar_dataset() → evaluar_calidad_datos()
           → calcular_eficiencia_dbo() → clasificar_alerta_operativa()
           → estadisticas_por_planta() → test_diferencias_plantas()
           → correlacion_spearman() → analisis_multicolumna_paralelo()
           → [Gráficos] → [Reportes Excel] → [Dashboard HTML]
```

Cada paso es **reproducible**, **documentado** y **modular**: se puede ejecutar independientemente o reemplazar por versiones mejoradas sin afectar el resto del pipeline.

---

## 11. Colaboración y Control de Versiones

```bash
# Flujo de trabajo Git recomendado
git checkout -b feature/nueva-variable
# ... modificaciones ...
git add utils_aqualimpia.py
git commit -m "feat: agrega función de eficiencia SST"
git push origin feature/nueva-variable
# Crear Pull Request → Revisión → Merge a main
```

**Convención de commits:** `feat:`, `fix:`, `docs:`, `refactor:`, `test:`

---

## 12. Referencias

- McKinney, W. (2022). *Python for Data Analysis* (3rd ed.). O'Reilly.
- Virtanen, P. et al. (2020). SciPy 1.0: Fundamental Algorithms for Scientific Computing in Python. *Nature Methods*, 17, 261–272.
- Harris, C.R. et al. (2020). Array programming with NumPy. *Nature*, 585, 357–362.
- Joblib Development Team. (2023). *Joblib: Running Python functions as pipeline jobs*. https://joblib.readthedocs.io
- Metcalf & Eddy. (2014). *Wastewater Engineering: Treatment and Resource Recovery* (5th ed.). McGraw-Hill.
