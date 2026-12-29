# Gestión de Fondos — guía de pruebas y validación

## Versión de referencia

Este documento corresponde al código incluido en este paquete. Describe el comportamiento de `TransferRate`, `TransferRateRoute`, `TransferRateForm`, `TransferRateRouteForm` y el resolvedor de conversiones de `core/services.py`.

La aplicación utiliza Django. Antes de probar en una instalación existente, realiza una copia de seguridad de `db.sqlite3` y de cualquier base de datos externa configurada. Las pruebas automatizadas utilizan una base de datos temporal de Django; no deben borrar los datos de la base de datos de uso diario.

## 1. Preparación

Desde la carpeta que contiene `manage.py`:

```powershell
# Activar el entorno virtual si todavía no está activo
.\venv\Scripts\Activate.ps1

# Instalar dependencias si es una instalación nueva
pip install -r requirements.txt

# Aplicar migraciones pendientes
python manage.py migrate

# Comprobar la configuración
python manage.py check
```

El proyecto utiliza variables de entorno. `.env.example` es una plantilla; crea tu `.env` local a partir de ella y no publiques ese archivo. `.gitignore` excluye `.env`, bases de datos locales, entornos virtuales, cachés y archivos generados.

## 2. Reglas del formulario de tasas

Cada tasa tiene dos extremos independientes: base y cotizado. En cada extremo se puede elegir una de estas configuraciones:

| Configuración | Fondo | Moneda | Modalidad |
|---|---|---|---|
| Fondo específico | Habilitado y seleccionado | Deshabilitada y visualmente vacía | Deshabilitada |
| Moneda general | Deshabilitado | Habilitada y seleccionada | Habilitada y opcional |
| Moneda + modalidad | Deshabilitado | Habilitada y seleccionada | Habilitada y seleccionada |
| Sin selección | Habilitado | Habilitada | Habilitada |

Reglas:
- Si se selecciona un fondo, se limpian y deshabilitan los campos de moneda y modalidad de ese extremo. La moneda no se muestra en el formulario; el servidor la obtiene del fondo al validar y guardar.
- Si se selecciona una moneda o una modalidad, se deshabilita el fondo de ese extremo.
- Una moneda sin modalidad es válida. La modalidad es opcional.
- Una modalidad sin moneda no es válida.
- No se permite seleccionar fondo y modalidad simultáneamente en el mismo extremo.
- El extremo base y el cotizado funcionan de forma independiente.
- La misma regla se aplica al crear y editar tasas.

La validación del servidor es la autoridad: aunque el navegador deshabilite campos, `TransferRateForm.clean()` deriva la moneda del fondo y rechaza combinaciones contradictorias.

## 3. Prioridad de tasas y conversiones

Para una conversión con fondos de origen y destino, el resolvedor compara los ámbitos de ambos extremos de cada tasa:
1. Tasa específica de los fondos correspondientes.
2. Tasa por modalidad compatible.
3. Tasa general.
4. Si no hay tasa directa aplicable, ruta explícita guardada y búsqueda transitiva automática.

Una tasa puede recorrerse en sentido base → cotizada o en sentido inverso. En el sentido inverso, el multiplicador es `1 / rate_value`.

Los ámbitos de dos pasos consecutivos deben ser compatibles:
- General con cualquier ámbito.
- Fondo específico con el mismo fondo específico.
- Fondo específico con modalidad del mismo tipo de fondo.
- Modalidad con modalidad del mismo tipo.

Dos fondos específicos distintos no se consideran el mismo punto intermedio aunque tengan la misma moneda. Dos modalidades distintas tampoco son compatibles.

La búsqueda transitiva automática está implementada en `resolve_conversion_rate()` mediante `_transitive_rate_path()`. No depende de que el usuario haya creado una `TransferRateRoute`. Las rutas guardadas son una configuración adicional y una forma de revisar una secuencia concreta. En el formulario de rutas guardadas, el usuario puede seleccionar las tasas en cualquier orden: `TransferRateRouteForm` busca una secuencia que utilice todas las tasas seleccionadas exactamente una vez, probando ambos sentidos de cada tasa. Al guardar, persiste el orden conectado que encontró, no el orden de los campos.

La calculadora de cotizaciones (`RateQuote`) es independiente de las tasas operativas y no participa en esta prioridad.

## 4. Caso de regresión: dos tasas con un fondo intermedio compartido

Este caso reproduce una cadena que debe ser válida.

### Datos

Crea estas monedas:
- `SM`: Saldo móvil.
- `CUP-T`: CUP transferencia.
- `USDT`: Tether.

Crea estos fondos:
- `Saldo Móvil origen`: tipo Saldo móvil, moneda SM.
- `CUP en Transferencia (Tarjeta)`: tipo Tarjeta, moneda CUP-T.

Crea las tasas:

| Tasa | Extremo base | Extremo cotizado | Valor |
|---|---|---|---:|
| 1 | Fondo `Saldo Móvil origen`, moneda SM | Fondo `CUP en Transferencia (Tarjeta)`, moneda CUP-T | 4.5 |
| 2 | General, moneda USDT | Fondo `CUP en Transferencia (Tarjeta)`, moneda CUP-T | 1160 |

### Cadena esperada: SM → USDT

1. La primera tasa se recorre hacia delante: SM → CUP-T, multiplicador `4.5`.
2. La segunda se recorre al revés: CUP-T → USDT, multiplicador `1 / 1160`.
3. Los dos extremos intermedios corresponden al mismo fondo CUP-T, por lo que sus ámbitos son compatibles.
4. El multiplicador total es `4.5 / 1160 = 0.003879310344827586...`.

La conversión inversa USDT → SM debe utilizar el inverso de ese multiplicador.

### Qué verificar en la pantalla de transitividad

- Selecciona primero la tasa SM → CUP-T.
- Selecciona después la tasa USDT → CUP-T.
- La segunda tasa debe orientarse automáticamente como CUP-T → USDT.
- La secuencia debe mostrarse como `SM → CUP-T → USDT`, no como una cadena inválida.
- El fondo CUP-T es un punto intermedio, no el fondo de destino de la ruta.
- En el detalle deben aparecer ambos pasos y sus factores, incluido el inverso de la segunda tasa.

Si los ámbitos intermedios no coinciden, el formulario debe rechazar la secuencia aunque las monedas coincidan. Por ejemplo, un extremo intermedio asociado a un fondo de tipo Tarjeta no puede enlazarse con una modalidad Efectivo.

## 5. Semilla de datos de demostración

El comando `seed_pruebas_tasas` crea/actualiza monedas, personas, beneficiario, fondos, tasas y rutas de demostración. No crea operaciones ni movimientos de fondos.

```powershell
python manage.py seed_pruebas_tasas
```

El comando es idempotente para los registros principales que administra: usa `update_or_create()` y `get_or_create()`. Aun así, ejecútalo en una base de datos de prueba o después de revisar los nombres de los registros existentes.

Datos creados:
- Monedas: USDT, USD, EUR, CUP y CAD.
- Personas: cliente, beneficiario, gestor, operador y trabajador Otros de prueba.
- Fondos: dos wallets USDT, una tarjeta USD, efectivo CUP y tarjeta CUP.
- Tasas generales: USDT → USD = 1; USD → EUR = 0.92; EUR → CUP = 350; USD → CUP = 322; CAD → USD = 0.74.
- Tasas asociadas a fondos: USD → USDT en Wallet USDT = 1.01; CUP → USD en Tarjeta USD = 0.0028.
- Rutas: Wallet USDT larga, Wallet USDT corta y Tarjeta USD hacia CUP.

La semilla no incorpora el caso SM/CUP-T/USDT de la sección anterior; ese escenario debe crearse aparte si se quiere reproducir exactamente el fallo corregido.

## 6. Pruebas automatizadas

Ejecuta el conjunto específico de tasas:

```powershell
python manage.py test core.test_rate_conversion
```

El módulo incluye pruebas de:
- Transitividad entre fondos diferentes y sentido inverso.
- Compatibilidad de ámbitos generales, modalidades y fondos específicos.
- Prioridad de tasa específica, modalidad y general.
- Nueve combinaciones de ámbitos al generar tasas desde compras.
- Ciclo de vida de compras, movimientos y reversión.
- Orientación de la cadena SM → CUP-T → USDT.
- Rechazo de ámbitos intermedios incompatibles.

Para una comprobación general:

```powershell
python manage.py check
```

No se debe afirmar que una prueba ha pasado hasta ejecutar el comando y revisar su salida.

## 7. Pruebas funcionales desde la interfaz

Realiza las pruebas con registros de prueba y evita completar operaciones reales.

### A. Formulario de tasas
1. Crea una tasa con un fondo en el extremo base.
2. Comprueba que moneda y modalidad quedan deshabilitadas y que la moneda aparece vacía.
3. Comprueba que no puedes elegir moneda ni modalidad mientras exista el fondo.
4. Limpia el fondo y comprueba que los tres campos vuelven a habilitarse.
5. Selecciona una moneda: el fondo debe deshabilitarse, pero modalidad debe seguir disponible.
6. Deja modalidad vacía: la tasa debe poder guardarse.
7. Selecciona modalidad: el fondo debe permanecer deshabilitado y la moneda debe seguir seleccionable.
8. Repite las comprobaciones en el extremo cotizado.
9. Edita una tasa existente y confirma que se conserva su ámbito.

### B. Tasas y rutas
1. Prueba una tasa directa en sentido base → cotizada.
2. Prueba la misma tasa en sentido inverso.
3. Prueba la cadena de la sección 4.
4. Selecciona tres tasas deliberadamente fuera de orden (por ejemplo, la tercera, la primera y la segunda) y comprueba que el sistema descubre la cadena correcta.
5. Comprueba que una tasa que necesita recorrerse al revés se orienta automáticamente.
6. Prueba una cadena con ámbitos intermedios incompatibles; debe rechazarse aunque las monedas coincidan.
7. Intenta seleccionar dos veces la misma tasa; debe rechazarse.
8. Desactiva una tasa intermedia y confirma que deja de ser utilizable.
9. Abre el detalle de una ruta guardada y comprueba el orden descubierto, el sentido y los factores.

### C. Operaciones
La semilla no crea operaciones. Registra una operación de prueba en estado Pendiente, revisa sus datos y solo después complétala. Comprueba que los movimientos de fondos aparecen al completar y que, al pasar una operación completada a Cancelada, se generan movimientos inversos en lugar de borrar el historial.

### D. Compras y tasa generada
1. Crea una compra pendiente y confirma que no genera tasa ni movimientos.
2. Completa una compra con ámbitos conocidos y comprueba la tasa generada.
3. Si el cálculo exige una decisión, selecciona la opción correspondiente en la pantalla de decisión.
4. Cancela una compra completada y comprueba que se revierten los movimientos, pero la tasa generada permanece.
5. Completa de nuevo solo cuando corresponda y comprueba que no se duplican movimientos.

## 8. Interpretación de resultados y límites

- Una tasa directa aplicable tiene prioridad sobre una ruta transitiva.
- La búsqueda transitiva automática recorre tasas activas y respeta los ámbitos de cada extremo.
- Las rutas guardadas almacenan la secuencia conectada que descubre el formulario; no crean tasas originales ni modifican sus valores. El orden de selección puede ser distinto del orden final de recorrido.
- Una ruta guardada no convierte en compatible una cadena cuyos ámbitos intermedios no coinciden.
- Si una conversión no aparece, comprueba primero monedas, dirección, estado activo y ámbitos de origen, destino e intermedios.
- La Calculadora de cotizaciones no configura tasas operativas.
- Los movimientos de fondos se generan al completar operaciones. Las operaciones pendientes o en proceso no deben producir movimientos.
- Mantén una copia de seguridad antes de aplicar migraciones o cambios sobre una base de datos de uso real.

## 9. Documentación del cambio incluido en esta revisión

Esta revisión:
- Corrige el formulario para que la moneda no se rellene ni se muestre cuando se selecciona un fondo; el servidor deriva la moneda desde el fondo.
- Mantiene la independencia de los extremos base y cotizado.
- Corrige la orientación de rutas cuando la primera tasa tiene fondos específicos en ambos extremos.
- Deriva el fondo de destino desde el extremo final realmente recorrido, sin confundir un fondo intermedio con el destino.
- Valida la compatibilidad de los ámbitos intermedios al guardar una ruta.
- El formulario busca automáticamente una permutación de todas las tasas seleccionadas y prueba cada una en sentido original e inverso. Rechaza selecciones repetidas y cadenas que no puedan conectar todas las tasas.
- Añade pruebas de regresión para la cadena SM → CUP-T → USDT y para ámbitos incompatibles.

La validación estática de sintaxis no sustituye la ejecución de pruebas Django ni la prueba práctica en la instalación del usuario.
