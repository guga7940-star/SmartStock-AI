# Manual académico de demostración: políticas ilustrativas de inventario

Este documento es un ejemplo académico sintético para demostrar cómo una aplicación puede registrar y consultar políticas de inventario. No representa una norma legal, una política real de proveedor ni una recomendación comercial. Los códigos, existencias, niveles de seguridad y plazos mencionados como datos del catálogo son los del CSV de demostración. Las reglas operativas son ejemplos que cada negocio tendría que validar con sus propios registros y proveedores.

## Stock de seguridad

El stock de seguridad es una cantidad de unidades que se mantiene como reserva frente a variaciones de ventas o entregas. No es lo mismo que los días de cobertura: los días describen un horizonte y deben convertirse a unidades usando datos de consumo del negocio. La aplicación suma el stock de seguridad en unidades al cálculo de reabastecimiento; no lo interpreta como días.

Como punto de partida ilustrativo, un artículo estable puede revisarse con una referencia de 3 a 7 días de demanda promedio. Para artículos perecederos conviene comenzar con un horizonte más corto, de 1 a 2 días de demanda promedio, y revisar además sus fechas de caducidad. Estos intervalos son pautas para explicar el método, no valores universales. Antes de ajustarlos, se deben comparar con las ventas registradas, el plazo real de entrega y la posibilidad de vender el producto a tiempo.

## Tiempos de entrega y reabastecimiento

El catálogo demo registra plazos de entrega en días: P002, Leche 1 L, con Lácteos del Valle, tiene 3 días; P005, Refresco 600 ml, con Bebidas Rápidas, tiene 2 días; y P004, Cuaderno profesional, con Papeles MX, tiene 10 días. Son valores sintéticos del CSV, no compromisos ni garantías de esos proveedores.

En una operación real se anotaría para cada compra la fecha del pedido, el proveedor, el plazo informado y la fecha de recepción. Después se compararía el plazo informado con el observado y se actualizaría la referencia cuando hubiera evidencia suficiente. No se debe reemplazar el dato del catálogo demo por una suposición ni tratar el plazo de ejemplo como una fecha prometida.

Para explicar el reabastecimiento, puede compararse la posición de inventario - existencias más pedidos pendientes menos demanda comprometida - con la demanda esperada durante el plazo de entrega más el stock de seguridad. Las unidades y los días deben mantenerse separados durante el cálculo. La compra sugerida de SmartStock se obtiene con su fórmula determinista; esta explicación no incorpora incertidumbre de entrega ni sustituye la revisión del responsable de compras.

## Manejo de perecederos

Para los productos perecederos del catálogo de demostración, el stock de seguridad registrado es **5 unidades para Leche 1 L (P002)** y **4 unidades para Refresco 600 ml (P005)**. Ambos valores únicamente describen el escenario demo, están expresados en unidades y se copian del CSV; no son una regla general ni un cálculo de demanda. Sus plazos de entrega de catálogo son 3 y 2 días, respectivamente. El negocio tendría que contrastar esas referencias con ventas, caducidades y entregas observadas antes de adoptarlas.

Aplicar FEFO (primero en caducar, primero en salir): colocar delante los lotes con fecha de caducidad más próxima, identificar cada lote al recibirlo y revisar las fechas antes de emitir una compra. El catálogo de demostración no contiene fechas ni cantidades por lote, por lo que este manual no atribuye ninguna caducidad específica a sus productos.

Revisar diariamente el estado de los perecederos. No pedir más unidades de las que razonablemente puedan venderse antes de su fecha límite y separar cualquier producto dañado o vencido. Registrar las excepciones para que una compra sugerida no oculte problemas de rotación o calidad. Estas comprobaciones son una pauta ilustrativa y deben adaptarse a los procedimientos y requisitos aplicables al negocio.

## Mermas

Registrar cada merma con fecha, código y nombre del producto, cantidad, motivo y responsable del registro. Motivos posibles para clasificar en una demostración son daño, vencimiento o diferencia detectada durante un conteo; elegir un motivo no prueba que ese evento haya ocurrido en los datos demo. No se deben inventar mermas para completar el ejemplo.

Al cierre de cada semana, comparar las unidades registradas como merma con las unidades recibidas y vendidas en el mismo periodo. Revisar primero que las fechas y cantidades correspondan, y separar diferencias de inventario de pérdidas confirmadas. Si una causa se repite, documentar la revisión de almacenamiento, recepción o rotación antes de modificar el stock de seguridad.

El historial debe conservar el dato original y el motivo de cualquier corrección. La comparación es una señal para investigar, no una medida automática de demanda ni una autorización para cambiar una compra. En la aplicación, los datos reales del negocio reemplazarían este procedimiento ilustrativo.

## Devoluciones y garantías

Para una devolución, registrar fecha, producto, cantidad, motivo y comprobante disponible. Conservar también la comunicación con el proveedor y el resultado de la revisión. Antes de aceptar o enviar un artículo, consultar las condiciones vigentes del proveedor correspondiente; este manual no fija plazos, cobertura, reembolsos ni derechos legales.

No reincorporar al inventario artículos abiertos, dañados o cuya inocuidad no pueda verificarse. Si el producto puede volver a venderse, documentar quién lo inspeccionó y qué condición se comprobó. Separar las unidades devueltas de las existencias disponibles hasta completar esa revisión.

Los nombres de proveedores del catálogo demo sirven solo para relacionar ejemplos con productos existentes. No describen las políticas de Lácteos del Valle, Bebidas Rápidas, Papeles MX ni de ningún proveedor real. Una respuesta del asistente debe citar el fragmento de este manual y no inferir una garantía que el texto no especifique.

## Seguimiento

Revisar semanalmente existencias, ventas, pedidos pendientes, plazos de entrega observados, mermas y pronósticos. Comparar la demanda pronosticada con las ventas posteriores y registrar cuándo una recomendación se aceptó o se ajustó. Una diferencia entre pronóstico y venta es una señal para revisar datos y contexto, no una prueba automática de que el modelo o el proveedor falló.

Cuando cambie un nivel mínimo o un stock de seguridad, anotar el valor anterior, el nuevo valor, la fecha y el motivo. Documentar excepciones de temporada, recepción o caducidad sin mezclarlas con los datos del CSV original. Para el catálogo demo, las cifras citadas en las secciones anteriores siguen siendo las del archivo de productos mientras no se modifique ese escenario.

Este manual es deliberadamente ilustrativo. Antes de usar cualquier pauta en un comercio, validar los datos, las condiciones del proveedor y los requisitos aplicables. Si el documento no contiene la respuesta a una pregunta, la consulta RAG debe indicarlo y no completar la política con una suposición.
