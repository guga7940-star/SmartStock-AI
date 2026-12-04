# SmartStock AI

Aplicación académica para ayudar a pequeños comercios a registrar inventario, analizar ventas, estimar demanda semanal y justificar compras. Los archivos en `data/*demo*` contienen datos **sintéticos de demostración**, no ventas reales.

## Arquitectura

```mermaid
flowchart LR
  UI[Streamlit · Requests] --> API[FastAPI · Swagger]
  API --> DB[(SQLite / SQLAlchemy)]
  API --> ML[scikit-learn · Joblib]
  API --> GR[Groq API]
  API --> OL[Ollama · Qwen]
  API --> RAG[PyMuPDF · ChromaDB · embeddings locales]
```

Streamlit realiza las operaciones de negocio llamando a la API HTTP. FastAPI expone Swagger en `/docs`. Los modelos supervisados se evalúan respetando el orden temporal; el pedido recomendado lo calcula una fórmula determinista.

## Inicio en macOS con un comando

Desde la raíz del proyecto, ejecuta:

```bash
./start.sh
```

En el primer inicio el script valida Python 3.11+, crea `.venv`, instala `requirements.txt`, crea `.env` desde el ejemplo si falta, valida configuración, crea las tablas SQLite, carga los datos sintéticos de manera idempotente, genera/actualiza el PDF, prepara el índice de Chroma y los embeddings, comprueba Ollama/Qwen y arranca FastAPI más Streamlit. En inicios posteriores omite la instalación de paquetes si `requirements.txt` no cambió. Se abre Streamlit en `http://localhost:8501` y Swagger en `http://localhost:8000/docs`; Ctrl+C detiene los servicios del proyecto.

La preparación de RAG requiere conexión a internet solo la primera vez que se descarga el modelo público de embeddings. Si no puede prepararlo, el script muestra el error en vez de marcar RAG como listo. Para intentar iniciar el resto de la app sin RAG, ejecuta manualmente `python scripts/prepare.py --allow-rag-unavailable` antes de arrancar los servidores.

Si el instalador no encuentra Python 3.11+, instala Python desde python.org o ejecuta `brew install python@3.12`. Si no encuentra Ollama, indicará la instalación de la app macOS o `brew install --cask ollama`. El launcher inicia `ollama serve` si hace falta, pero nunca descarga automáticamente Qwen: si el modelo configurado no está instalado, muestra el comando `ollama pull ...` para una decisión explícita.

## Requisitos e instalación manual

Python 3.11 o posterior. El launcher lo configura automáticamente. La instalación manual equivale a:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

El launcher crea SQLite automáticamente (`smartstock.db`) y carga el escenario reproducible con seis productos y seis meses de ventas sintéticas. Para repetirlo manualmente:

```bash
python data/generate_demo.py
python data/load_demo.py
```

En **Ventas** puedes importar CSV o Excel. El archivo `plantillas/plantilla_ventas.xlsx` incluye las 1,092 ventas de demostración del proyecto, una lista desplegable con el catálogo y una hoja de instrucciones; puedes cargarlo directamente para ver el flujo. Si esas ventas ya están registradas, la API las detecta y no las duplica. En la tabla, los productos se muestran por nombre. El CSV `data/sales_demo.csv` contiene los mismos registros y los productos deben existir previamente en el catálogo.

## Iniciar la aplicación manualmente

En dos terminales con el mismo entorno:

```bash
uvicorn backend.main:app --reload
```

```bash
streamlit run app/main.py
```

Configura `API_URL` si FastAPI no está en `http://localhost:8000`. La interfaz y API muestran errores concretos cuando el servidor no está disponible.

## Predicción y reabastecimiento

La ruta `POST /forecast` agrega ventas por semana, usa lags y medias móviles, y evalúa Random Forest y Gradient Boosting contra la predicción de la semana anterior. Entrena con el 80 % inicial y prueba con semanas posteriores, calcula métricas sobre ese tramo y luego vuelve a entrenar el estimador ganador con todo el historial antes de pronosticar. Reporta MAE (error absoluto medio en unidades), RMSE y error porcentual solo para semanas cuya demanda real es positiva. Promedios y lags usan solamente semanas anteriores al objetivo. Se requieren al menos 12 semanas utilizables; con menos historial el endpoint responde 422 y no presenta pronóstico.

Los estimadores ganadores distintos de la línea base se guardan en Joblib por producto luego del ajuste final con todo el historial. Se pueden recuperar con `GET /models/{product_id}` y cargarse mediante `ml.predict.load_model`. Si la línea base es la mejor, se selecciona explícitamente como tal y no se guarda un modelo trivial; la ruta de carga responde 404 para ese caso.

Para recomendar una compra se usa `max(0, demanda × max(cobertura, entrega)/7 + stock_seguridad − existencias − pedidos_pendientes)`, redondeado hacia arriba. La demanda semanal se supone uniforme para escalar a plazos más largos; la pantalla muestra los componentes de la cuenta.

En Recomendaciones de compra puedes pedir una explicación contextual con Groq u Ollama después de calcular la cantidad. La cantidad sugerida sigue saliendo exclusivamente de la fórmula anterior; la explicación no puede cambiarla. Si el proveedor responde, puedes dejar marcada la casilla para guardar ese texto y su proveedor (`groq` u `ollama`) con el pedido, o desmarcarla. Si el proveedor falla, el pedido todavía se puede guardar sin explicación. El Historial de pedidos muestra el proveedor y el texto guardado como texto plano.

## IA en línea y local

Groq es el proveedor en línea de SmartStock. Crea una API key gratuita en [GroqCloud](https://console.groq.com/keys) y guárdala sin mostrarla en pantalla con:

```bash
.venv/bin/python scripts/configure_groq.py
```

El script almacena `GROQ_API_KEY` en `.env` con permisos solo para tu usuario. El modelo predeterminado es `openai/gpt-oss-20b` y se puede cambiar con `GROQ_MODEL`. Groq ofrece un nivel gratuito sujeto a modelos disponibles y límites de solicitudes/tokens de la cuenta; al alcanzar el límite, SmartStock informa el error y no inventa respuestas. La inferencia en línea se ejecuta solo al pulsar **Consultar Groq**. Se confirmó una respuesta real de Groq desde la aplicación; `pytest` usa mocks y no consume cuota.

Ollama/Qwen se ejecuta localmente y es la alternativa sin costo por consulta. El launcher detecta la instalación, inicia el daemon si hace falta y comprueba si el modelo `OLLAMA_MODEL` está descargado. Este equipo tiene `qwen2.5:3b` instalado y se verificó una respuesta real. Si falta, el launcher muestra `ollama pull <modelo>` para que decidas descargarlo. Ninguno de los servicios generativos determina compras. Sin `GROQ_API_KEY`, la ruta en línea responde 503 con una instrucción clara.

### Validación manual de explicaciones y errores

1. Con la API y la UI en marcha, calcula una recomendación, pulsa **Consultar Groq**, deja marcada la casilla de guardado y guarda el pedido. Comprueba en Historial de pedidos que aparecen “Groq en línea” y el texto.
2. Repite con **Consultar Ollama**; el historial debe indicar “Ollama local”. Desmarca la casilla en otra recomendación para guardar el pedido sin explicación.
3. Para comprobar que falta la clave sin editar `.env` ni mostrar una clave, detén la API y arráncala en una terminal con `GROQ_API_KEY='' .venv/bin/python -m uvicorn backend.main:app --reload`. Pulsa **Consultar Groq**: debe mostrarse el 503 y todavía debe ser posible guardar el pedido sin explicación. Al terminar, detén esa API y vuelve a arrancar normalmente.
4. No provoques un 429 consumiendo cuota. La suite ya simula ese límite sin red; si Groq devuelve 429 de forma natural, confirma que la UI muestra el error y que el pedido se guarda sin guardar el mensaje de error como explicación.

## RAG de políticas

`data/manual_politicas_demo.md` contiene políticas explícitamente ilustrativas. Genera el PDF fuente con:

```bash
python data/create_manual_pdf.py
```

El manual tiene seis páginas, una por sección, con títulos numerados en negrita. El generador conserva los caracteres españoles con Latin-1/WinAnsi y falla explícitamente ante un carácter no representable o una sección que exceda el área imprimible. Las citas usan numeración física desde 1.

La fase de preparación carga el modelo local de embeddings configurado y crea la colección persistente en `RAG_CHROMA_PATH` (por defecto `data/chroma`). El sistema extrae páginas con PyMuPDF, asigna sección a cada fragmento usando los encabezados numerados y conserva la sección cuando continúa en otra página. La huella incluye el PDF, modelo de embeddings, tamaño/solape y `INDEX_VERSION`; si cambia, Chroma reconstruye la colección automáticamente. No borres el índice manualmente. La UI muestra archivo, página física, sección y fragmento. Si Ollama falla, `answer` queda nulo, `generation_error` explica el fallo y se devuelven los fragmentos recuperados; esto confirma recuperación, no generación.

Para ejecutar verificaciones **reales** de los servicios configurados, usa `.venv/bin/python scripts/verify_services.py`. Hace una inferencia real a Groq si `GROQ_API_KEY` existe y a Ollama/Qwen; también prueba indexación, búsqueda y respuesta RAG. Estas comprobaciones pueden consumir cuota/límites del proveedor remoto. En este equipo, Ollama/Qwen y RAG pasaron la verificación real; el usuario confirmó que Groq respondió correctamente desde la aplicación.

## Historial de inventario

La vista **Historial de movimientos** consulta `GET /inventory/movements` y presenta producto, fecha, cantidad del cambio, motivo y existencias posteriores al movimiento. Tanto los ajustes de inventario como ediciones de existencias desde Productos dejan un movimiento.

## Pruebas

```bash
pytest
```

La suite automatizada cubre validación y persistencia de API, explicaciones opcionales en pedidos, migración idempotente del esquema, movimientos, cálculo de compra, evaluación temporal y ajuste final sobre todo el historial. Groq, Ollama y Chroma/PyMuPDF se ejercitan con mocks; pytest usa SQLite en memoria y desactiva la carga de `.env`, por lo que no toca `smartstock.db`, no hace llamadas a servicios reales ni requiere tokens.

## Casos de demostración

1. Inicia API y UI; ejecuta `python data/generate_demo.py` y `python data/load_demo.py`; abre Predicción de demanda, selecciona producto, genera forecast, inspecciona MAE vs. baseline y calcula la compra. En Recomendaciones, pulsa **Consultar Groq** o **Consultar Ollama**; revisa la explicación y deja marcada o desmarca **Guardar esta explicación junto al pedido** según prefieras. Guarda el pedido y revisa explicación/proveedor en Historial de pedidos. Si un proveedor falla, guarda también un pedido sin explicación para comprobar que la compra no depende del LLM.
2. En Consulta documental pregunta: “¿Cuál es el stock de seguridad de los productos perecederos?”, “¿Qué indica el manual sobre devoluciones y garantías?” y “¿Qué tiempos de entrega registra el catálogo demo?”. Genera el PDF e inicia Ollama/Qwen para obtener respuestas; para cada pregunta revisa los cuatro fragmentos recuperados y coteja página, sección y extracto con el PDF. Como validaciones negativas, importa CSV vacío/columnas incorrectas, prueba ID desconocido y solicita un ajuste que deje stock negativo; la API responde con errores 422/404 legibles.

## Estructura

`backend/` API y contratos; `database/` SQLAlchemy y actualización aditiva del esquema; `ml/` features y evaluación; `inventory/` compra determinista; `ai/` conectores reales; `rag/` recuperación; `app/views/` secciones de Streamlit (sin multipágina automática duplicada) y `app/services/` clientes HTTP; `data/` manual/datos sintéticos; `docs/` especificación funcional y arquitectura; `tests/` pruebas.
