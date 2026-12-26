# Chancay y las elecciones peruanas de 2026: análisis de la conversación digital

Sistema de recolección y análisis de conversación digital para estudiar posibles indicios de **manipulación e interferencia informativa extranjera** (FIMI, *Foreign Information Manipulation and Interference*) en torno a la segunda vuelta de las elecciones peruanas de 2026 y al control del megapuerto de Chancay.

El proyecto reúne datos públicos de Twitter/X, YouTube, TikTok y medios de noticias, los integra en una base SQLite y aplica modelos de postura, coordinación, redes y narrativas. El resultado es un puntaje por actor, reportes en Excel, notebooks y mapas de red.

> **Alcance:** los puntajes son indicadores para priorizar una revisión humana. No prueban por sí solos que una cuenta sea falsa, esté coordinada o actúe para un gobierno.

## Contenido

1. [Contexto y objetivo](#1-contexto-y-objetivo)
2. [Flujo del sistema](#2-flujo-del-sistema)
3. [Fuentes de datos](#3-fuentes-de-datos)
4. [Metodología](#4-metodología)
5. [Estructura del repositorio](#5-estructura-del-repositorio)
6. [Instalación](#6-instalación)
7. [Configuración de credenciales](#7-configuración-de-credenciales)
8. [Uso](#8-uso)
9. [Modelo de datos](#9-modelo-de-datos)
10. [Resultados](#10-resultados)
11. [Limitaciones](#11-limitaciones)
12. [Ética y seguridad](#12-ética-y-seguridad)

## 1. Contexto y objetivo

El megapuerto de Chancay, operado por la empresa china COSCO, es un punto estratégico en la competencia entre China y Estados Unidos. La investigación examina si esa disputa se refleja en la conversación digital sobre las elecciones.

**Pregunta central:** ¿existen indicios de influencia de Estados Unidos o China en la conversación sobre la segunda vuelta de 2026, vinculados al control de Chancay?

**Preguntas específicas:**

- ¿Qué narrativas dominan y quiénes las difunden?
- ¿Qué postura expresan los mensajes: pro-China, pro-EE. UU. o neutral?
- ¿Hay cuentas distintas que publican contenido similar en ventanas de tiempo cortas?
- ¿Qué actores son centrales en la red?
- ¿Qué otros países aparecen en la conversación?

## 2. Flujo del sistema

```mermaid
flowchart LR
    A[Twitter/X<br>YouTube<br>TikTok<br>Noticias] --> B[Extracción<br>scripts/ext]
    B --> C[(Tablas RAW)]
    C --> D[Limpieza y<br>transformación<br>scripts/etl]
    D --> E[(DIM y FACT)]
    E --> F[Postura]
    F --> G[Coordinación]
    G --> H[Red]
    H --> I[Narrativas y<br>actores extranjeros]
    I --> J[Puntaje FIMI]
    J --> K[Excel, notebooks<br>y Kumu]
```

## 3. Fuentes de datos

| Plataforma | Acceso | Extractor |
|---|---|---|
| Twitter/X | ScrapeBadger | `scripts/ext/ext_twitter.py` |
| YouTube | YouTube Data API v3 | `scripts/ext/ext_youtube.py` |
| TikTok | TikTokApi y Playwright | `scripts/ext/ext_tiktok.py` |
| Noticias | NewsAPI | `scripts/ext/ext_noticias.py` |
| Perfiles y métricas | Apify (complementario) | `actualizar_*.py` |

Los términos de búsqueda y los volúmenes se definen en `config/settings.json`.

## 4. Metodología

| Módulo (`scripts/mod/`) | Qué hace |
|---|---|
| `mod_sentimiento.py` | Clasifica la **postura** con un léxico que separa palabras temáticas de palabras de postura. Un modelo RoBERTa añade el tono emocional como metadato, pero no decide la postura. |
| `mod_coordinacion.py` | Agrupa mensajes por similitud de contenido y luego evalúa los tiempos, las URL y los hashtags compartidos entre actores distintos. |
| `mod_red.py` | Construye el grafo de actores y calcula PageRank, intermediación, comunidades y roles. |
| `mod_narrativas_fimi.py` | Mide cinco narrativas por actor y detecta menciones a 13 países o bloques extranjeros. |
| `mod_fimi.py` | Consolida los componentes en un puntaje de 0 a 100. |

**Narrativas:** Chancay, Soberanía, Inversión, Seguridad y Transparencia.

### Puntaje FIMI

```text
FIMI = 0.25 × postura + 0.35 × coordinación + 0.20 × influencia + 0.20 × narrativas
```

| Puntaje | Categoría |
|---|---|
| Más de 70 | Alto |
| Más de 40 y hasta 70 | Medio |
| Hasta 40 | Bajo |

> **Asimetría del modelo:** en la versión actual, los componentes de postura y narrativas solo suman puntos por contenido **pro-China**. El contenido pro-EE. UU. aporta cero. El puntaje no debe usarse para comparar la influencia de ambos países.

## 5. Estructura del repositorio

```text
chancay-elecciones-peru-2026/
├── FIMI.bat                  Menú principal (Windows)
├── requirements.txt          Dependencias
├── .env.example              Plantilla de credenciales
├── config/settings.json      Búsquedas y parámetros
├── scripts/
│   ├── schema.py             Crea las tablas principales
│   ├── schema2.py            Crea las tablas de TikTok
│   ├── ext/                  Extractores por plataforma
│   ├── etl/                  Limpieza y transformación
│   ├── mod/                  Modelos de análisis
│   └── utils/                Conexión, registro y credenciales
├── gui/gui_manager.py        Interfaz gráfica (Tkinter)
├── reporte_*.py              Reportes en Excel
├── export_kumu.py            Exportación a Kumu
├── actualizar_*.py           Actualización de métricas con Apify
├── reset_flags.py            Marca los datos RAW para reprocesarlos
├── diagnostico_bd.py         Esquema y muestras de la base
├── test_*.py                 Verificación de Apify
├── *.ipynb                   Análisis y visualizaciones
└── .gitignore                Excluye credenciales, datos y resultados
```

La base de datos, los reportes, los registros y los resultados se generan en tu equipo (`database/`, `outputs/`, `documento/` y `logs/`). **No se publican** porque contienen información de cuentas de usuarios. Los notebooks se publican sin salidas por la misma razón.

## 6. Instalación

**Requisitos:** Windows, Python 3.12 y Git.

```bat
git clone https://github.com/cadionicio/chancay-elecciones-peru-2026.git
cd chancay-elecciones-peru-2026

python -m venv venv
venv\Scripts\activate

pip install -r requirements.txt
pip install apify-client
python -m playwright install chromium
```

`apify-client` solo es necesario para los scripts `actualizar_*.py` y `test_*.py`.

El repositorio no incluye datos. Crea la base vacía antes de la primera extracción:

```bat
python scripts\schema.py
python scripts\schema2.py
```

Si vas a contribuir con notebooks, activa el filtro que quita sus salidas antes de cada commit:

```bat
git config filter.nbclean.clean "python scripts/utils/limpiar_notebook.py"
git config filter.nbclean.required true
```

## 7. Configuración de credenciales

```bat
copy .env.example .env
```

Completa en `.env` las claves de los servicios que vayas a usar:

| Variable | Servicio |
|---|---|
| `SCRAPEBADGER_API_KEY` | Twitter/X |
| `YOUTUBE_API_KEY` | YouTube Data API v3 |
| `NEWSAPI_KEY` | NewsAPI |
| `TIKTOK_MS_TOKEN` | Cookie `msToken` de TikTok |
| `APIFY_TOKEN_TIKTOK` | Apify, perfiles de TikTok |
| `APIFY_TOKEN_TWITTER` | Apify, perfiles de Twitter/X |
| `APIFY_TOKEN_YOUTUBE` | Apify, YouTube |

El archivo `.env` está excluido de Git. No escribas claves en el código ni en `config/settings.json`.

## 8. Uso

Ejecuta todos los comandos desde la raíz del proyecto.

### Menú principal

```bat
FIMI.bat
```

| Opción | Acción |
|---|---|
| 1 | Extraer datos de las cuatro plataformas |
| 2 | Limpiar, transformar y analizar |
| 3 | Generar los reportes de Excel |

### Ejecución por pasos

```bat
REM 1. Extracción (modo historico o diario)
python scripts\ext\ext_twitter.py --mode diario
python scripts\ext\ext_youtube.py --mode diario
python scripts\ext\ext_tiktok.py --mode diario
python scripts\ext\ext_noticias.py --mode diario

REM 2. Limpieza y transformación
python scripts\etl\etl_cleaner.py
python scripts\etl\transformador.py

REM 3. Análisis, en este orden
python scripts\mod\mod_sentimiento.py
python scripts\mod\mod_coordinacion.py
python scripts\mod\mod_red.py
python scripts\mod\mod_narrativas_fimi.py
python scripts\mod\mod_fimi.py

REM 4. Reportes y exportación
python reporte_general.py
python export_kumu.py
```

`mod_red.py` usa la tabla de actores extranjeros que genera `mod_narrativas_fimi.py`. En una base nueva, repite el paso 3 para que la red incorpore esa información.

### Interfaz gráfica

```bat
python gui\gui_manager.py
```

### Notebooks

| Notebook | Contenido |
|---|---|
| `Analisis_Exploratorio_FIMI.ipynb` | Exploración general |
| `Visualizaciones_Avanzadas_FIMI.ipynb` | Nubes de palabras, red y mapas de calor |
| `mapeo_redes_desinformacion_2026.ipynb` | Actividad y red de actores en 2026 |
| `tablero_actividad_extranjera.ipynb` | Presencia por país y comparación 2025-2026 |
| `Extraccion_Datos_Limpio.ipynb` | Exportación de datos a `documento/` |

## 9. Modelo de datos

La base `monitoreo.db` organiza la información en cuatro capas:

| Capa | Función | Tablas principales |
|---|---|---|
| `raw_*` | Datos originales | tweets, videos, artículos, usuarios y canales |
| `dim_*` | Dimensiones | actores, narrativas y tiempos |
| `fact_*` | Hechos | interacciones y relación actor-narrativa |
| `ana_*` | Resultados | postura, coordinación, red, narrativas, actores extranjeros y puntaje |

## 10. Resultados

Corte del análisis: **10 de junio de 2026**.

### Datos analizados

| Plataforma | Interacciones |
|---|---:|
| TikTok | 2754 |
| Twitter/X | 1386 |
| YouTube | 490 |
| Noticias | 150 |
| **Total** | **4780** |

Estas interacciones corresponden a 4537 actores.

### Postura

| Categoría | Interacciones | Porcentaje |
|---|---:|---:|
| Neutral | 2914 | 61.0 % |
| No relevante | 1506 | 31.5 % |
| Pro-EE. UU. | 289 | 6.0 % |
| Pro-China | 71 | 1.5 % |

### Narrativas

| Narrativa | Publicaciones | Actores |
|---|---:|---:|
| Chancay | 793 | 617 |
| Soberanía | 406 | 332 |
| Inversión | 313 | 243 |
| Seguridad | 229 | 197 |
| Transparencia | 63 | 58 |

### Coordinación y puntaje

- De 340 grupos de mensajes similares evaluados, **21 (6.2 %)** cumplieron los criterios de coordinación: 17 por cercanía temporal y 4 por mensajes casi idénticos.
- **Ningún actor** alcanzó la categoría alta. Hubo 43 en la media y 4494 en la baja. El puntaje máximo fue 64.1.
- China apareció en 2129 documentos y Estados Unidos en 1302.

**Lectura:** Chancay es la narrativa más frecuente y la mayor parte del contenido no expresa una postura clara. Hay señales puntuales de coordinación que merecen revisión, pero estos resultados no demuestran una operación de influencia extranjera.

## 11. Limitaciones

- **Selección:** los datos provienen de búsquedas predefinidas, muchas sobre Chancay, China y EE. UU. No representan toda la conversación electoral.
- **Puntaje asimétrico:** solo la postura pro-China aumenta el riesgo (ver sección 4).
- **Léxico:** la clasificación por palabras puede fallar con ironía, citas o contexto implícito.
- **Coordinación:** una noticia o tendencia puede producir mensajes similares sin que exista un acuerdo entre cuentas.
- **Periodo:** la base incluye algunos videos antiguos, por lo que conviene filtrar por fecha antes de interpretar tendencias.
- **Validación:** el repositorio no incluye una muestra etiquetada por personas para medir la precisión.
- **Notebooks:** algunos textos describen una versión anterior con menos datos y usan un lenguaje más concluyente que la evidencia. Las cifras y la lectura vigentes son las de este README.
- **Reproducibilidad:** los datos originales no se publican y las plataformas cambian, así que una nueva extracción no dará exactamente las mismas cifras.

### Problemas técnicos conocidos

- `scripts/etl/master_etl.py` importa una clase que ya no existe. Usa `etl_cleaner.py` y `transformador.py` por separado.
- `dashboard_4plataformas.py` apunta a `monitoreo.bd`, un archivo que no existe, en lugar de `monitoreo.db`.
- La interfaz gráfica no ejecuta `mod_fimi.py`. Para obtener el puntaje, usa `FIMI.bat`.

## 12. Ética y seguridad

- Usa los datos solo con fines de investigación y respeta los términos de cada plataforma.
- No presentes a una persona o cuenta como agente extranjero a partir de su puntaje.
- Anonimiza las cuentas de particulares antes de publicar resultados.
- Si una clave se publica por error, revócala y genera otra. Borrarla en un commit nuevo no la elimina del historial.
