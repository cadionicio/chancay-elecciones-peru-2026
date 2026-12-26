# 🌊 Chancay y las elecciones peruanas de 2026: análisis de la conversación digital

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-base_de_datos-003B57?logo=sqlite&logoColor=white)
![Interacciones](https://img.shields.io/badge/Interacciones-4780-2E7D32)
![Actores](https://img.shields.io/badge/Actores-4537-EF6C00)
![Corte](https://img.shields.io/badge/Corte-10_junio_2026-6A1B9A)

Sistema de recolección y análisis de conversación digital para estudiar posibles indicios de **manipulación e interferencia informativa extranjera** (FIMI, *Foreign Information Manipulation and Interference*) en torno a la segunda vuelta de las elecciones peruanas de 2026 y al control del megapuerto de Chancay.

El proyecto reúne datos públicos de Twitter/X, YouTube, TikTok y medios de noticias, los integra en una base SQLite y aplica modelos de postura, coordinación, redes y narrativas. El resultado es un puntaje por actor, reportes en Excel, notebooks y mapas de red.

> [!IMPORTANT]
> **Alcance:** los puntajes son indicadores para priorizar una revisión humana. No prueban por sí solos que una cuenta sea falsa, esté coordinada o actúe para un gobierno.

## 🧭 Cómo leer este documento

**Si tienes 5 minutos,** lee las secciones marcadas como 🔴 Esencial, empezando por la fórmula y los resultados.

| | Sección | Qué encontrarás | Prioridad |
|:---:|---|---|---|
| 🎯 | [1. Contexto y objetivo](#-1-contexto-y-objetivo) | Qué se investiga y por qué | 🟡 Recomendada |
| 📖 | [2. Conceptos clave](#-2-conceptos-clave) | Vocabulario para entender el resto | 🟡 Recomendada |
| 🔄 | [3. Flujo del sistema](#-3-flujo-del-sistema) | El sistema en un diagrama | 🟡 Recomendada |
| 📡 | [4. Fuentes de datos](#-4-fuentes-de-datos) | De dónde salen los datos | 🔵 Consulta |
| 🧩 | [5. Secuencia de los módulos](#-5-secuencia-de-los-módulos) | Qué hace cada modelo, paso a paso | 🔴 Esencial |
| 🧮 | [6. Cómo se construyó el puntaje FIMI](#-6-cómo-se-construyó-el-puntaje-fimi) | De dónde sale la fórmula final | 🔴 Esencial |
| 📊 | [7. Resultados](#-7-resultados) | Qué se encontró | 🔴 Esencial |
| 🚧 | [8. Limitaciones](#-8-limitaciones) | Qué no se puede concluir | 🔴 Esencial |
| 📁 | [9. Estructura del repositorio](#-9-estructura-del-repositorio) | Dónde está cada archivo | 🔵 Consulta |
| 💻 | [10. Instalación](#-10-instalación) | Preparar el equipo | 🔵 Consulta |
| 🔑 | [11. Configuración de credenciales](#-11-configuración-de-credenciales) | Configurar las claves | 🔵 Consulta |
| 🚀 | [12. Uso](#-12-uso) | Ejecutar el proyecto | 🔵 Consulta |
| 💾 | [13. Modelo de datos](#-13-modelo-de-datos) | Cómo se organiza la base | 🔵 Consulta |
| 🔒 | [14. Ética y seguridad](#-14-ética-y-seguridad) | Uso responsable | 🔵 Consulta |

**Significado de los recuadros de color:**

| Recuadro en GitHub | Qué contiene |
|---|---|
| 🟣 **Important** (importante) | Ideas que debes recordar |
| 🟢 **Tip** (consejo) | Ejemplos resueltos |
| 🔵 **Note** (nota) | Aclaraciones |
| 🟡 **Warning** (advertencia) | Supuestos que pueden llevar a una mala lectura |
| 🔴 **Caution** (precaución) | Errores graves de interpretación o de seguridad |

## 🎯 1. Contexto y objetivo

El megapuerto de Chancay, operado por la empresa china COSCO, es un punto estratégico en la competencia entre China y Estados Unidos. La investigación examina si esa disputa se refleja en la conversación digital sobre las elecciones.

**Pregunta central:** ¿existen indicios de influencia de Estados Unidos o China en la conversación sobre la segunda vuelta de 2026, vinculados al control de Chancay?

**Preguntas específicas:**

- ¿Qué narrativas dominan y quiénes las difunden?
- ¿Qué postura expresan los mensajes: pro-China, pro-EE. UU. o neutral?
- ¿Hay cuentas distintas que publican contenido similar en ventanas de tiempo cortas?
- ¿Qué actores son centrales en la red?
- ¿Qué otros países aparecen en la conversación?

## 📖 2. Conceptos clave

| Concepto | Significado en este proyecto |
|---|---|
| **FIMI** | Conducta manipuladora, intencional y a menudo coordinada de actores extranjeros en el espacio informativo. Lo central es la conducta, no solo si el contenido es falso. |
| **Actor** | Cuenta, canal o medio que publica. |
| **Interacción** | Una publicación: tuit, video o artículo. |
| **Compromiso** | Reacciones del público, ponderadas según su tipo (*engagement*). |
| **Postura** | Posición del texto frente a China y EE. UU. No equivale a emoción positiva o negativa. |
| **Narrativa** | Marco temático con el que se presenta un asunto. |
| **Similitud del coseno** | Parecido entre dos textos convertidos en vectores. Aquí se usa de 0 a 1. |
| **Índice de Jaccard** | Elementos compartidos entre dos conjuntos, divididos por el total de elementos distintos. |
| **PageRank** | Importancia de un nodo según sus conexiones y la importancia de sus vecinos. |
| **Intermediación** | Frecuencia con la que un nodo sirve de puente entre otros. |

## 🔄 3. Flujo del sistema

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

    classDef datos fill:#1565C0,stroke:#0D47A1,color:#FFFFFF
    classDef proceso fill:#546E7A,stroke:#37474F,color:#FFFFFF
    classDef modelo fill:#6A1B9A,stroke:#4A148C,color:#FFFFFF
    classDef puntaje fill:#C62828,stroke:#8E0000,color:#FFFFFF
    classDef salida fill:#2E7D32,stroke:#1B5E20,color:#FFFFFF
    class A,C,E datos
    class B,D proceso
    class F,G,H,I modelo
    class J puntaje
    class K salida
```

🔵 Datos · ⚫ Procesamiento · 🟣 Modelos · 🔴 Puntaje final · 🟢 Resultados

## 📡 4. Fuentes de datos

| Plataforma | Acceso | Extractor |
|---|---|---|
| Twitter/X | ScrapeBadger | `scripts/ext/ext_twitter.py` |
| YouTube | YouTube Data API v3 | `scripts/ext/ext_youtube.py` |
| TikTok | TikTokApi y Playwright | `scripts/ext/ext_tiktok.py` |
| Noticias | NewsAPI | `scripts/ext/ext_noticias.py` |
| Perfiles y métricas | Apify (complementario) | `actualizar_*.py` |

Los términos de búsqueda y los volúmenes se definen en `config/settings.json`.

## 🧩 5. Secuencia de los módulos

Cada módulo toma la salida de los anteriores y guarda la suya en la base de datos.

| Paso | Módulo | Pregunta que responde | Salida |
|---:|---|---|---|
| 1 | `scripts/ext/` | ¿Qué se publicó? | `raw_*` |
| 2 | `etl_cleaner.py` | ¿Los textos son comparables? | `raw_*` normalizadas |
| 3 | `transformador.py` | ¿Quién publicó qué y cuándo? | `dim_*`, `fact_*` |
| 4 | `mod_sentimiento.py` | ¿Qué postura expresa cada mensaje? | `ana_sentimiento` |
| 5 | `mod_coordinacion.py` | ¿Varias cuentas difunden lo mismo? | `ana_eventos_coordinacion` |
| 6 | `mod_red.py` | ¿Quién ocupa un lugar central? | `ana_nodos_red`, `ana_aristas_red`, `ana_comunidades_stakeholder` |
| 7 | `mod_narrativas_fimi.py` | ¿Qué temas y países menciona cada actor? | `ana_narrativas_fimi`, `ana_actores_extranjeros`, `ana_actor_local_extranjero` |
| 8 | `mod_fimi.py` | ¿A qué actores conviene revisar primero? | `ana_metricas_fimi` |

### 📥 5.1 Extracción

1. Lee los términos de búsqueda de `config/settings.json` y las claves de `.env`.
2. Consulta cada plataforma en modo `historico` o `diario`.
3. Guarda los registros nuevos. Los identificadores únicos evitan duplicados.

### 🧹 5.2 Limpieza y transformación

1. Vacía las tablas `dim_*` y `fact_*`, y las tablas principales de análisis, para recalcularlas.
2. Pasa los textos a minúsculas y quita tildes y signos.
3. Crea un registro por actor y otro por interacción.
4. Asigna una narrativa principal según las palabras clave encontradas.
5. Calcula el compromiso:

| Plataforma | Fórmula |
|---|---|
| Twitter/X | likes + 2 × retuits + 1.5 × respuestas + 2 × citas + guardados |
| YouTube | likes + 1.5 × comentarios + 0.01 × vistas |
| TikTok | likes + 2 × compartidos + 1.5 × comentarios + 1.5 × guardados |

Compartir pesa más que dar *like* porque amplía la difusión.

### 🧲 5.3 Postura: `mod_sentimiento.py`

1. **Relevancia.** Busca palabras temáticas, como *Chancay*, *COSCO* o *China*. Sirven para saber si el texto trata del tema, no para decidir su postura.
2. **Postura.** Suma los pesos de dos léxicos: favorable a China (*F*) y crítico con China (*C*). Si una palabra se repite *n* veces, su peso se multiplica por `1 + ln(n)`, para que la repetición sume cada vez menos.

```math
postura = \frac{F - C}{F + C}
```

3. **Fuerza y confianza.** Mide cuánta evidencia hay y le suma el compromiso, normalizado en escala logarítmica.

```math
fuerza = \min\left(\frac{F + C}{4},\ 1\right) \qquad confianza = 0.7 \cdot fuerza + 0.3 \cdot compromiso
```

4. **Clasificación.**

| Condición | Etiqueta |
|---|---|
| Sin palabras temáticas | No relevante |
| Postura mayor que 0.3 | Pro-China |
| Postura menor que −0.3 | Pro-EE. UU. |
| Entre −0.3 y 0.3 | Neutral |

> [!TIP]
> **Ejemplo.** «El puerto es una oportunidad, pero hay riesgo de dependencia».
>
> - Favorable: *oportunidad* = 0.60. Crítico: *riesgo* (0.55) + *dependencia* (0.65) = 1.20.
> - Postura = (0.60 − 1.20) / 1.80 = **−0.33**, es decir, Pro-EE. UU.
> - Fuerza = 1.80 / 4 = 0.45. Con un compromiso de 0.50, la confianza es 0.7 × 0.45 + 0.3 × 0.50 = **0.465**.

> [!WARNING]
> El modelo interpreta la crítica a China como postura pro-EE. UU. Es una simplificación: se puede criticar a China sin apoyar a Estados Unidos.

Un modelo RoBERTa registra además el tono emocional, solo como dato informativo.

### 🤝 5.4 Coordinación: `mod_coordinacion.py`

El módulo compara primero el **contenido** y después el **tiempo**. Así detecta mensajes casi copiados aunque se publiquen en fechas distintas.

1. Descarta los textos con menos de 4 palabras distintas y los que no tienen fecha.
2. Convierte cada texto en un vector con `all-MiniLM-L6-v2` y calcula la similitud del coseno. Si el modelo no está disponible, usa Jaccard.
3. Forma grupos alrededor de un mensaje semilla, con similitud mínima de 0.72.
4. Conserva los grupos con al menos 2 actores distintos y toma un mensaje por actor.
5. Mide la separación media entre publicaciones consecutivas (*Δ*) y la convierte en un puntaje de tiempo:

| Separación media | Puntaje de tiempo |
|---|---|
| Hasta 1 minuto | 1.0 |
| De 1 a 60 minutos | Baja hasta 0.4 |
| De 60 a 360 minutos | Baja de 0.4 a 0 |
| Más de 360 minutos | 0 |

6. Clasifica el grupo:
   - **Temporal:** similitud media de 0.72 o más y *Δ* de hasta 6 horas.
   - **Mensaje:** similitud media de 0.90 o más, sin importar la fecha.
   - **Sin coordinación:** los demás casos.
7. Calcula la confianza:

```math
confianza = (0.60 \cdot similitud + 0.25 \cdot tiempo + 0.15 \cdot compartidos) \cdot \min\left(\frac{actores}{5},\ 1\right)
```

*Compartidos* es el mayor índice de Jaccard entre las URL y los hashtags del grupo. El último factor reduce la confianza cuando hay pocos actores.

> [!TIP]
> **Ejemplo.** Tres actores, similitud 0.85, *Δ* de 30 minutos y compartidos 0.50.
>
> - Tiempo = 1 − (30 / 60) × 0.6 = 0.70.
> - Suma = 0.60 × 0.85 + 0.25 × 0.70 + 0.15 × 0.50 = 0.76.
> - Confianza = 0.76 × 3/5 = **0.456**.

### 🔗 5.5 Red: `mod_red.py`

1. Crea un nodo por actor.
2. Une a dos actores cuando comparten una señal:

| Relación | Peso base |
|---|---:|
| Misma URL | 3.0 |
| Evento coordinado | 2.0 × confianza |
| Mismo hashtag | 1.0 |
| Misma narrativa, postura y día | 1.0 |
| Mención del mismo país extranjero | 0.8 |

3. Divide cada peso por `log2(k + 1)`, donde *k* es el número de actores que comparten la señal. Una coincidencia entre pocas cuentas informa más que una masiva.
4. Suma los pesos de cada par y elimina las conexiones menores que 0.25.
5. Calcula PageRank, centralidad de vector propio, intermediación y comunidades (modularidad voraz).
6. Asigna un rol: medio, medio estatal extranjero, influenciador, amplificador o ciudadano.

> [!NOTE]
> El puntaje final solo usa el **PageRank**. Las demás medidas sirven para explorar la red.

### 💬 5.6 Narrativas y actores extranjeros: `mod_narrativas_fimi.py`

1. Busca en cada texto las palabras clave de cinco narrativas: Chancay, Soberanía, Inversión, Seguridad y Transparencia. Un mensaje puede pertenecer a varias.
2. Agrupa los mensajes por actor y narrativa, y calcula su volumen, su postura más frecuente y su polaridad media.
3. Detecta menciones a 13 países o bloques extranjeros y registra qué actores los mencionan.
4. Ordena esos países con un puntaje de actividad:

```math
actividad = 0.45 \cdot relevancia + 0.25 \cdot alineamiento + 0.30 \cdot amplificación
```

> [!WARNING]
> Este puntaje describe **presencia en la conversación**, no intervención de un país. No forma parte del puntaje FIMI.

### 🏁 5.7 Consolidación: `mod_fimi.py`

1. Reúne los resultados anteriores de cada actor.
2. Los convierte en cuatro componentes de 0 a 100.
3. Aplica la fórmula ponderada y asigna una categoría.
4. Guarda el puntaje junto con sus componentes, para poder explicar cada resultado.

## 🧮 6. Cómo se construyó el puntaje FIMI

### Paso 1. Elegir las señales

Ninguna señal basta por sí sola: una cuenta puede tener una postura firme, ser influyente o coincidir con otras sin manipular a nadie. Por eso el puntaje combina cuatro preguntas.

| Componente | Pregunta | Módulo de origen |
|---|---|---|
| 🧲 Postura (*S*) | ¿El actor se inclina de forma sostenida? | `mod_sentimiento.py` |
| 🤝 Coordinación (*C*) | ¿Participa en grupos coordinados? | `mod_coordinacion.py` |
| 📣 Influencia (*I*) | ¿Ocupa un lugar central en la red? | `mod_red.py` |
| 💬 Narrativas (*N*) | ¿Sus temas muestran la misma inclinación? | `mod_narrativas_fimi.py` |

### Paso 2. Llevarlas a la misma escala

Las señales originales tienen unidades distintas, así que cada una se convierte a un valor de 0 a 100.

🧲 **Postura.** Es el promedio de la postura de sus mensajes, ponderado por la confianza. Los valores negativos pasan a cero.

```math
S = 100 \cdot \max\left(0,\ \frac{\sum postura_i \cdot confianza_i}{\sum confianza_i}\right)
```

🤝 **Coordinación.** Es la proporción de sus grupos que fueron coordinados, multiplicada por la confianza media de todos sus grupos.

```math
C = 100 \cdot \frac{coordinados}{grupos} \cdot \overline{confianza}
```

📣 **Influencia.** Es el percentil de su PageRank. Se usa el percentil porque los valores de PageRank son muy pequeños y desiguales.

```math
I = 100 \cdot \frac{actores\ con\ menor\ PageRank}{total\ de\ actores - 1}
```

💬 **Narrativas.** Es la proporción de sus narrativas con postura pro-China dominante, multiplicada por su polaridad media.

```math
N = 100 \cdot \frac{narrativas\ pro\ China}{narrativas} \cdot \overline{|polaridad|}
```

> [!NOTE]
> Cuando no hay evidencia, el componente vale cero. La falta de datos no aumenta el riesgo.

### Paso 3. Asignar los pesos

```math
\boxed{FIMI = 0.25\,S + 0.35\,C + 0.20\,I + 0.20\,N}
```

| Peso | Componente | Razón |
|---:|---|---|
| **0.35** | 🤝 **Coordinación** | Es la señal más cercana a la definición de FIMI, que se centra en la conducta. |
| 0.25 | 🧲 Postura | Indica la dirección del mensaje, pero opinar es legítimo. |
| 0.20 | 📣 Influencia | Indica alcance potencial, no intención. |
| 0.20 | 💬 Narrativas | Aporta contexto, pero depende en parte de la misma postura. |

Los pesos suman 1, así que el resultado también queda entre 0 y 100.

> [!NOTE]
> **Origen de los pesos:** se fijaron por criterio de diseño. No provienen de un entrenamiento ni de una calibración estadística, porque el proyecto no cuenta con casos etiquetados.

### Paso 4. Definir las categorías

| Puntaje | Categoría |
|---|---|
| Más de 70 | 🔴 Alto |
| Más de 40 y hasta 70 | 🟡 Medio |
| Hasta 40 | 🟢 Bajo |

> [!IMPORTANT]
> Los pesos y los cortes tienen una consecuencia: sin coordinación, el máximo posible es 25 + 20 + 20 = **65**. Ningún actor puede llegar a la categoría alta solo por su postura, sus temas y su influencia.

### Paso 5. Aplicar la fórmula

Actor con el puntaje más alto del análisis (anonimizado): *S* = 100, *C* = 0, *I* = 95.3 y *N* = 100.

```math
FIMI = 0.25(100) + 0.35(0) + 0.20(95.3) + 0.20(100) = 64.1
```

Su categoría es **media**. Tiene una postura marcada y una posición central, pero ninguna señal de coordinación.

### Paso 6. Comprobar cuánto depende de las decisiones

Se recalculó el puntaje con los mismos datos y otros supuestos:

| Escenario | Alto | Medio | Máximo | Coincidencia con los 43 primeros |
|---|---:|---:|---:|---:|
| **Fórmula actual** | 0 | 43 | 64.1 | 43 |
| Pesos iguales (0.25 cada uno) | 2 | 47 | 73.8 | 38 |
| Más coordinación (0.20 / 0.50 / 0.15 / 0.15) | 0 | 23 | 49.3 | 43 |
| Menos coordinación (0.30 / 0.20 / 0.25 / 0.25) | 11 | 44 | 78.8 | 38 |
| **Postura en ambas direcciones** | 0 | 298 | 67.8 | 2 |

*Pesos en el orden S / C / I / N.*

- **Los pesos cambian las categorías, pero poco el orden:** entre 38 y 43 de los primeros 43 actores se mantienen.
- **La dirección de la postura cambia casi todo:** al contar también la postura pro-EE. UU., la categoría media pasa de 43 a 298 actores y solo 2 de los primeros 43 se conservan.

> [!CAUTION]
> **Asimetría del modelo.** La fórmula actual solo cuenta como riesgo la postura **pro-China**. Un actor pro-EE. UU. puede alcanzar como máximo 55 puntos. Por eso el puntaje **no permite comparar la influencia de ambos países** ni responde por sí solo la pregunta central. Una versión simétrica usaría el valor absoluto de la postura e informaría la dirección por separado.

## 📊 7. Resultados

Corte del análisis: **10 de junio de 2026**.

### 📦 Datos analizados

| Plataforma | Interacciones |
|---|---:|
| TikTok | 2754 |
| Twitter/X | 1386 |
| YouTube | 490 |
| Noticias | 150 |
| **Total** | **4780** |

Estas interacciones corresponden a 4537 actores.

### 🧲 Postura

| Categoría | Interacciones | Porcentaje |
|---|---:|---:|
| Neutral | 2914 | 61.0 % |
| No relevante | 1506 | 31.5 % |
| Pro-EE. UU. | 289 | 6.0 % |
| Pro-China | 71 | 1.5 % |

### 💬 Narrativas

| Narrativa | Publicaciones | Actores |
|---|---:|---:|
| Chancay | 793 | 617 |
| Soberanía | 406 | 332 |
| Inversión | 313 | 243 |
| Seguridad | 229 | 197 |
| Transparencia | 63 | 58 |

### 🤝 Coordinación y puntaje

- De 340 grupos de mensajes similares evaluados, **21 (6.2 %)** cumplieron los criterios de coordinación: 17 por cercanía temporal y 4 por mensajes casi idénticos.
- **Ningún actor** alcanzó la categoría alta. Hubo 43 en la media y 4494 en la baja. El puntaje máximo fue 64.1 (ver la asimetría descrita en la sección 6).
- China se menciona en 1058 interacciones de 850 actores; Estados Unidos, en 644 interacciones de 514 actores.

> [!IMPORTANT]
> **Lectura:** Chancay es la narrativa más frecuente y la mayor parte del contenido no expresa una postura clara. Hay señales puntuales de coordinación que merecen revisión, pero estos resultados no demuestran una operación de influencia extranjera.

## 🚧 8. Limitaciones

### 🔬 Del estudio

- **Selección:** los datos provienen de búsquedas predefinidas, muchas sobre Chancay, China y EE. UU. No representan toda la conversación electoral.
- **Asimetría:** solo la postura pro-China aumenta el puntaje (ver sección 6).
- **Señales superpuestas:** postura y narrativas parten del mismo léxico y suman 45 % del peso. No son evidencias independientes.
- **Léxico:** la clasificación por palabras puede fallar con ironía, citas, negaciones o contexto implícito.
- **Idioma:** los modelos `all-MiniLM-L6-v2` y `twitter-roberta-base-sentiment` se entrenaron sobre todo con textos en inglés, y la mayoría de las búsquedas son en español.
- **Coordinación:** una noticia o tendencia puede producir mensajes similares sin que exista un acuerdo entre cuentas.
- **Influencia:** el 54 % de los actores (2467 de 4537) no tiene conexiones en la red y recibe cero en este componente.
- **Periodo:** la base incluye algunos videos antiguos, por lo que conviene filtrar por fecha antes de interpretar tendencias.
- **Validación:** no hay una muestra etiquetada por personas para medir la precisión.
- **Reproducibilidad:** los datos originales no se publican y las plataformas cambian, así que una nueva extracción no dará exactamente las mismas cifras.
- **Notebooks:** algunos textos describen una versión anterior con menos datos y usan un lenguaje más concluyente que la evidencia. Prevalece la lectura de este README.

### 🐞 Problemas técnicos conocidos

- **Rol «medio estatal extranjero»:** busca `rt` dentro de cualquier nombre y produce muchos falsos positivos. No debe usarse sin corregirlo. No afecta el puntaje FIMI.
- **Conteo de países:** `ana_actores_extranjeros.documentos` suma tablas originales y procesadas, por lo que cuenta dos veces muchas publicaciones. Las cifras de la sección 7 no tienen ese error.
- **Intermediación:** el cálculo interpreta el peso como distancia, de modo que una conexión fuerte cuenta como lejana. No afecta el puntaje FIMI.
- **Limpieza por lotes:** `etl_cleaner.py` procesa hasta 1000 registros por tabla en cada ejecución.
- **Relación por país extranjero:** no participó en los resultados publicados, porque su tabla aún no existía al construir la red.
- **Segunda ejecución:** la limpieza asigna nuevos identificadores a los actores, pero no actualiza la tabla de países mencionados. Al repetir el análisis, `mod_red.py` puede fallar. Ejecuta antes `mod_narrativas_fimi.py`.
- `scripts/etl/master_etl.py` importa una clase que ya no existe. Usa `etl_cleaner.py` y `transformador.py` por separado.
- `dashboard_4plataformas.py` apunta a `monitoreo.bd`, un archivo que no existe, en lugar de `monitoreo.db`.
- La interfaz gráfica no ejecuta `mod_fimi.py`. Para obtener el puntaje, usa `FIMI.bat`.

## 📁 9. Estructura del repositorio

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

## 💻 10. Instalación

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

## 🔑 11. Configuración de credenciales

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

> [!CAUTION]
> El archivo `.env` está excluido de Git. No escribas claves en el código ni en `config/settings.json`.

## 🚀 12. Uso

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

> [!NOTE]
> `mod_red.py` usa la tabla de países mencionados que genera `mod_narrativas_fimi.py`. En la primera ejecución todavía no existe y esa relación se omite. Para incluirla, repite el paso 3 sin volver a ejecutar el paso 2.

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

## 💾 13. Modelo de datos

La base `monitoreo.db` organiza la información en cuatro capas:

| Capa | Función | Tablas principales |
|---|---|---|
| `raw_*` | Datos extraídos (la limpieza normaliza sus textos) | tweets, videos, artículos, usuarios y canales |
| `dim_*` | Dimensiones | actores, narrativas y tiempos |
| `fact_*` | Hechos | interacciones y relación actor-narrativa |
| `ana_*` | Resultados | postura, coordinación, red, narrativas, actores extranjeros y puntaje |

## 🔒 14. Ética y seguridad

- Usa los datos solo con fines de investigación y respeta los términos de cada plataforma.
- **No presentes a una persona o cuenta como agente extranjero a partir de su puntaje.**
- Anonimiza las cuentas de particulares antes de publicar resultados.
- Si una clave se publica por error, revócala y genera otra. Borrarla en un commit nuevo no la elimina del historial.
