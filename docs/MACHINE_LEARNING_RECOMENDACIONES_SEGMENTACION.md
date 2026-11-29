# Recomendaciones y segmentación de clientes en Menly

## Alcance y arquitectura analizada

La solución reutiliza la arquitectura Django/DRF, React/Vite y la caché configurada con Redis. No agrega tablas ni duplica los servicios de pedidos, catálogo o métricas.

Las fuentes existentes son:

- `PedidoWhatsApp.productos_snapshot`: conserva `producto_id`, cantidad y precio histórico. Se usa en recomendaciones cuando el pedido está confirmado, en preparación, listo, en reparto o entregado.
- `PedidoManualItem.producto`: relación referencial con el catálogo. Se usa en recomendaciones sólo para pedidos manuales entregados.
- `PedidoEspecial.items`: no conserva un identificador de producto estable, por lo que no se usa para entrenar KNN.
- Los tres tipos de pedido aportan fecha, total e identificador normalizable para RFM. Se excluyen los cancelados.
- `Producto`, `Categoria` y `Restaurante` aportan catálogo, disponibilidad y pertenencia al tenant.
- No existe un modelo `Cliente` común. Para RFM se usa teléfono normalizado (mínimo ocho dígitos) y, sólo cuando no hay teléfono válido, correo normalizado. El valor se transforma con SHA-256 y `SECRET_KEY`; nunca se guarda en el artefacto expuesto.

Cada consulta y cada clave de caché están acotadas por `restaurante_id`. El endpoint público sólo devuelve datos mínimos de productos y el endpoint privado de segmentación sólo devuelve agregados.

## 1. Recomendación supervisada con KNN

### Variables

Entrada:

- vector binario por producto presente en el carrito;
- conteo por categoría de los productos seleccionados.

Salida:

- identificador del producto complementario comprado en la misma canasta.

Para una canasta `{A, B, C}` se generan tres ejemplos: `{B, C} -> A`, `{A, C} -> B` y `{A, B} -> C`. Antes de construirlos se eliminan duplicados y productos que no pertenezcan al restaurante, no estén disponibles o estén en una categoría inactiva.

Se usa `KNeighborsClassifier` de scikit-learn con hasta cinco vecinos y ponderación por distancia. Las probabilidades de clase ordenan los complementos, excluyendo los productos que ya están en el carrito.

### Evaluación

Cuando existen al menos diez ejemplos, dos clases y cuatro pedidos, `GroupShuffleSplit` separa un 25 % de los pedidos como prueba. Los ejemplos del mismo pedido nunca quedan repartidos entre entrenamiento y prueba. Se registra exactitud top-1, cantidad de ejemplos y cantidad de pedidos de cada partición.

Si no se cumplen esas condiciones, la evaluación queda marcada como `insufficient_holdout_data`; no se fabrica una métrica.

### Fallback

Si no hay historia suficiente, no hay contexto de carrito o el artefacto expiró, se ordenan productos por compras históricas válidas. Sin compras se usan clics, destacado y orden de catálogo. La respuesta indica `is_ml: false`, `source: popular`, y la interfaz dice **Productos populares del local**. Este resultado no se presenta como predicción.

La disponibilidad se comprueba nuevamente al consultar, por lo que un producto desactivado o eliminado después del entrenamiento tampoco se recomienda.

## 2. Segmentación no supervisada RFM con K-Means

Para cada cliente identificable dentro de un único restaurante se calculan:

- **Recencia:** días desde su último pedido válido.
- **Frecuencia:** cantidad de pedidos válidos.
- **Monto:** suma de sus pedidos.

Las tres variables se normalizan con `StandardScaler`. Se evalúan valores de `k` entre 2 y 8, limitados por el número de clientes. Para cada candidato se conserva la inercia (método del codo) y el coeficiente de silueta. El modelo selecciona el `k` con mejor silueta usando `random_state=42` y `n_init=20`.

Si hay menos clientes que `ML_SEGMENTATION_MIN_CUSTOMERS` o no existe variación suficiente, el estado es `insufficient_data` y no se fuerza una segmentación artificial.

Los nombres se asignan después del entrenamiento según los centros RFM reales comparados con las medianas observadas: por ejemplo, “Leales de alto valor”, “Valiosos en riesgo” u “Ocasionales inactivos”. Son interpretaciones descriptivas del resultado, no etiquetas usadas para entrenar.

La pantalla de métricas presenta cantidad y porcentaje de clientes, frecuencia, gasto y recencia promedio por segmento, junto con la cobertura y el `k` seleccionado. No devuelve filas individuales, teléfonos, correos ni hashes.

## 3. Entrenamiento, caché y endpoints

### Autorización comercial

KNN, el fallback de popularidad asociado y la segmentación RFM/K-Means son funcionalidades exclusivas de Full Pro. La autorización se determina mediante la FK real `Restaurante.plan`, el identificador canónico `Plan.slug=full_pro`, `Plan.activo=True` y la vigencia comercial existente `Restaurante.activo=True`. El nombre visible del plan no participa en la decisión.

La regla se aplica en servicios, endpoints y comandos. Básico y Pro reciben HTTP 403 y no acceden a artefactos ni resultados agregados. Al perder Full Pro o quedar inactivo el plan/restaurante, las claves KNN y K-Means del tenant se eliminan inmediatamente del caché dedicado. Al activar Full Pro no se entrena durante HTTP: el siguiente comando programado puede usar todo el historial válido existente.

Los modelos no se entrenan durante una solicitud HTTP. Los comandos son:

```bash
python manage.py train_recommendations
python manage.py segment_customers
```

Para un restaurante:

```bash
python manage.py train_recommendations --restaurant mi-slug
python manage.py segment_customers --restaurant mi-slug
```

Los comandos imprimen las métricas realmente obtenidas. Los artefactos usan un caché dedicado, distinto de `default`, para que el comando y los workers web compartan el mismo almacenamiento:

- En producción se usa exclusivamente Redis mediante el alias `ml_redis`. No existe fallback a disco.
- En desarrollo, si `REDIS_URL` está configurado y Redis responde, se consulta Redis primero.
- En desarrollo también se mantiene un respaldo `FileBasedCache` exclusivo para ML. Si Redis no responde o no está configurado, otro proceso puede recuperar el mismo artefacto desde ese directorio.

El TTL predeterminado es 48 horas y se aplica igual en ambos backends. Se recomienda ejecutar los comandos diariamente mediante el programador ya disponible en el entorno de despliegue o una automatización propia, sin servicios de ML externos.

Sin `--restaurant`, ambos comandos seleccionan exclusivamente establecimientos activos cuyo plan relacionado sea el Full Pro activo. Antes de entrenar eliminan artefactos legados de establecimientos no autorizados, sin leer ni modificar sus pedidos. Si se especifica un slug Básico, Pro, inactivo o asociado a un plan deshabilitado, el comando termina con un error explícito y no entrena.

Variables configurables:

```env
ML_ARTIFACT_TTL_SECONDS=172800
ML_RECOMMENDATION_MIN_ORDERS=5
ML_SEGMENTATION_MIN_CUSTOMERS=4
# Sólo desarrollo; ruta persistente, privada y compartida por los procesos locales.
ML_FILE_CACHE_LOCATION=.ml-cache
```

Endpoints:

- `GET /api/public/restaurantes/<slug>/recomendaciones/?products=1,2`: público, limitado por throttle, sin datos personales.
- `GET /api/mi-restaurante/metricas/segmentacion-clientes/`: autenticado para dueño/administrador y restringido al restaurante del perfil.

Render instala scikit-learn desde `requirements.txt` y utiliza la misma configuración Redis existente. Vercel sólo compila los frontends; no ejecuta entrenamiento.

## 4. Pruebas y resultados

Pruebas específicas:

```bash
python manage.py test menu.test_machine_learning --keepdb
```

La suite crea datos **sintéticos y simulados exclusivamente para pruebas automatizadas**. Verifica:

- aprendizaje del complemento y holdout separado por pedido;
- fallback popular identificado como no-ML;
- ausencia de productos deshabilitados;
- rechazo de productos de otro tenant;
- segmentación RFM y métricas de clustering;
- respuesta sólo agregada y sin PII;
- autenticación del endpoint administrativo;
- funcionamiento con poco o ningún historial.
- recuperación de recomendaciones y segmentación desde dos procesos Python independientes mediante `FileBasedCache`.
- bloqueo de endpoints y servicios para Básico y Pro;
- acceso para la FK Full Pro activa y revocación al cambiar de plan;
- invalidación de artefactos después de un downgrade;
- filtrado de los comandos para entrenar sólo establecimientos autorizados.

También deben ejecutarse antes del despliegue:

```bash
python manage.py check --deploy
python manage.py test --keepdb
```

```bash
cd Frontend/restaurante-landings && npm run build
cd Frontend/restaurante-front && npm run build
```

No se documentan valores de exactitud, silueta, número de segmentos ni mejoras comerciales como si fueran resultados reales: deben obtenerse ejecutando los comandos contra los datos legítimos de cada establecimiento. Los resultados de la prueba automatizada no representan el comportamiento histórico de Menly.

## 5. Limitaciones

- El teléfono o correo puede cambiar, compartirse o contener errores; no equivale a una identidad maestra de cliente.
- `PedidoEspecial` no puede aportar productos a KNN mientras sus ítems no tengan un identificador estable.
- KNN no modela secuencia temporal, stock futuro ni preferencias explícitas.
- La exactitud top-1 puede ser inestable con catálogos o historiales pequeños.
- K-Means supone grupos aproximadamente separables en el espacio RFM y es sensible a valores atípicos, aunque la normalización reduce las diferencias de escala.
- Los artefactos expiran y, si Redis se reinicia, el sistema usa el fallback popular hasta el próximo entrenamiento.
- La interpretación de los segmentos es descriptiva y debe revisarse con el contexto comercial de cada restaurante.
