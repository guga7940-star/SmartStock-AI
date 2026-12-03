# Especificación y guía académica

## Problema, objetivo y usuarios

Pequeños comercios suelen decidir compras con registros dispersos y poca visibilidad de la demanda. SmartStock AI organiza productos, existencias y ventas, presenta una estimación auditable de demanda semanal y convierte esa estimación en una recomendación calculada. Usuarios: dueño/administrador, responsable de compras y persona que captura ventas.

## Requerimientos

### Funcionales

- Crear, consultar, modificar y eliminar productos; ajustar existencias con movimiento registrado.
- Importar CSV validado y consultar ventas persistidas.
- Mostrar métricas del negocio e historial de modelos/pedidos.
- Entrenar/evaluar modelos temporales y guardar pronóstico.
- Calcular y persistir compras sugeridas; asociarles opcionalmente una explicación informativa de Groq u Ollama.
- Consultar Groq, Ollama y fragmentos del manual PDF con fuentes trazables.

### No funcionales

- SQLite local; API tipada con Pydantic y documentación OpenAPI.
- Separación de UI/API/lógica; variables de entorno y errores claros.
- Las predicciones reflejan límites de datos; conectores externos nunca fingen éxito.
- Proveedor generativo no controla decisiones cuantitativas de compra.

## Historias de usuario y casos

1. Como dueño, quiero registrar productos y existencias para conocer el valor y alertas de inventario.
2. Como analista, quiero cargar ventas y comparar modelos con una línea base temporal.
3. Como comprador, quiero ver cómo se calcula el pedido y recuperar pedidos anteriores.
4. Como operador, quiero consultar políticas con citas de página y texto original.

Caso principal: registrar catálogo → cargar ventas → entrenar y evaluar → leer pronóstico y métricas → aplicar fórmula de compra → opcionalmente solicitar explicación → guardar/recuperar pedido.

Caso de error: producto inexistente devuelve 404; campos inválidos/stock negativo/CSV inválido devuelven 422; proveedor no configurado devuelve 503. El manual sin evidencia suficiente debe decirlo y citar contexto recuperado.

## Arquitectura y datos

```mermaid
flowchart TB
  S[Streamlit] -->|HTTP Requests| F[FastAPI]
  F --> P[Productos / inventario / ventas]
  F --> M[ML temporal]
  F --> R[Reabastecimiento determinista]
  F --> A[Groq / Ollama]
  F --> D[PyMuPDF → chunks → embeddings → Chroma]
  P --> DB[(SQLAlchemy / SQLite)]
  M --> DB
  R --> DB
```

Entidades: `products` (maestro y política de stock), `sales` (fecha/producto/cantidad/precio/promoción), `inventory_movements` (ajustes), `forecasts` (modelo, horizonte y métricas), `purchase_orders` y `purchase_order_details` (cabecera/líneas). `Product` se relaciona con ventas; órdenes relacionan detalles y productos; pronósticos y movimientos refieren producto. La etiqueta de posible exceso compara unidades disponibles por encima del stock de seguridad contra ventas de los últimos 28 días; se presenta como heurística revisable, no como pronóstico.

Contrato HTTP resumido: `/products` GET/POST, `/products/{id}` PUT/DELETE, `/inventory` GET y `/inventory/{id}` PUT, `/inventory/movements` GET, `/sales/upload` POST y `/sales` GET, `/forecast` POST y `/forecasts` GET, `/inventory/recommendation` POST, `/assistant/online` POST, `/assistant/local` POST, `/documents/ask` POST, `/orders` POST, `/orders/history` GET. Esquemas detallados disponibles en `/docs`.

### Persistencia opcional de explicaciones en pedidos

`POST /orders` recibe una o más líneas y puede incluir una explicación informativa y su proveedor:

```json
{
  "items": [{"product_id": "P001", "quantity": 8}],
  "explanation": "La cantidad sugerida cubre la demanda prevista y el stock de seguridad.",
  "explanation_provider": "groq"
}
```

`explanation` es opcional, se limita a 4.000 caracteres y, junto con `explanation_provider`, debe enviarse completo o dejarse fuera. El único conjunto permitido de proveedores es `groq` y `ollama`; espacios en blanco, proveedor desconocido, campos incompletos o texto demasiado largo responden 422. Si el producto no existe, el pedido responde 404. La respuesta de creación y cada elemento de `GET /orders/history` incluyen ambos campos; los pedidos anteriores y los nuevos sin explicación los devuelven como `null`.

La UI permite solicitar una explicación a cualquiera de los dos proveedores y decide explícitamente si la adjunta al pedido. Un error del proveedor responde 503 y nunca se convierte en texto de explicación; el pedido se puede guardar sin esos campos. La cantidad de compra la calcula `inventory/recommendation.py` y no se modifica a partir del texto del LLM.

Las columnas opcionales son `purchase_orders.explanation` (`TEXT NULL`) y `purchase_orders.explanation_provider` (`VARCHAR(20) NULL`). `create_all` no altera tablas existentes, por lo que la app ejecuta al arrancar una actualización aditiva e idempotente de SQLite mediante `database/schema.py`; `scripts/prepare.py` invoca el mismo helper. No se eliminan ni recrean pedidos ni bases de datos.

## Metodología ML

Ventas diarias se agregan por semana. Variables: venta de semana previa, medias móviles de 4/8 semanas desplazadas una semana, mes, semana ISO, proporción de promociones de la semana anterior y tendencia temporal. Para evitar fuga, las filas iniciales sin lags se descartan y la división es cronológica (primer 80 % entrenamiento, tramo final prueba); no se barajan filas. RF y Gradient Boosting se comparan con lag de una semana. Tras comparar las métricas de prueba, el estimador ganador se vuelve a entrenar con todas las semanas y ese ajuste final genera la predicción futura. Se reportan MAE/RMSE en unidades y error porcentual absoluto medio sólo sobre semanas con demanda positiva; semanas de demanda cero se excluyen del denominador y se cuentan por separado. Se exigen al menos 12 semanas con features completas. La estimación elegida se guarda en SQLite y los estimadores no baseline se guardan con Joblib; si gana la baseline, se elimina cualquier artefacto anterior.

## Reabastecimiento

La demanda semanal se extiende proporcionalmente a `max(cobertura, lead time)` días: se asume tasa diaria constante. Pedido = techo del máximo entre cero y demanda extendida + seguridad − stock − pendientes. Es una política inicial simple; no incorpora incertidumbre ni calendario de órdenes pendientes y debe verificarse con el negocio.

## IA en línea, local y RAG

Groq usa su API de chat compatible con OpenAI y las variables `GROQ_API_KEY`/`GROQ_MODEL`; Ollama usa API HTTP `/api/chat` con Qwen configurable. Timeout y errores, incluidos los límites del nivel gratuito, se devuelven al usuario. Ambos explican escenarios estructurados sin cambiar el cálculo.

RAG extrae páginas PDF con PyMuPDF y segmenta el texto por encabezados numerados antes de aplicar el splitter; cada fragmento recibe su sección y página física. Si una sección continúa al inicio de otra página, hereda la sección anterior hasta encontrar un encabezado nuevo. Sentence Transformers genera embeddings locales y Chroma conserva la colección persistente. El fingerprint SHA-256 incorpora bytes del PDF, modelo de embeddings, tamaño y solape de fragmentos, e `INDEX_VERSION`; cualquier cambio hace que el índice se reconstruya automáticamente, sin borrar `data/chroma` a mano. Se recuperan hasta cuatro fragmentos y se manda pregunta/contexto a Qwen con instrucción de contestar sólo con las fuentes. El manual ilustrativo tiene seis páginas, una por sección, y las citas usan numeración física desde 1. El generador conserva los caracteres españoles con Latin-1/WinAnsi y codificación estricta; un carácter no representable o una sección que supere el área imprimible produce un error explícito. Si Ollama no está, `answer` es nulo, `generation_error` explica el fallo y se conservan las fuentes, sin texto simulado. Manual académico: `data/manual_politicas_demo.md`.

## Pruebas y guía breve

`pytest` cubre cálculo de compra, evaluación temporal, ajuste final con todo el historial, retirada de modelos obsoletos, validación/persistencia de API, movimientos, pedidos, huella y reconstrucción RAG. Los conectores externos se prueban con mocks; la suite no requiere token ni servidor Ollama.

Usar `data/generate_demo.py`, `data/load_demo.py`; iniciar `uvicorn backend.main:app --reload` y `streamlit run app/main.py`. Crear producto en Productos; cargar CSV; ir a Predicción, seleccionar producto y entrenar; revisar MAE/baseline; calcular y guardar pedido; consultar Historial. Para IA en línea definir `GROQ_API_KEY`; para IA local iniciar Ollama/Qwen. Para RAG generar PDF y preguntar sobre sus reglas; comparar cita y fragmento con PDF.
