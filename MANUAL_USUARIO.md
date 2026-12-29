# Manual de usuario — Gestión de Fondos

**Edición:** 18 de diciembre de 2026
**Aplicación:** Django · Gestión de fondos, operaciones, tasas, trabajadores y reportes

## 1. Propósito y alcance

Gestión de Fondos administra fondos en distintas monedas, registra operaciones que generan entradas y salidas, calcula conversiones y ganancias, mantiene clientes y beneficiarios, y controla remuneraciones acumuladas de gestores y operadores.

Este manual describe las reglas y pantallas implementadas en el código fuente de esta edición. Los ejemplos numéricos son ilustrativos: los resultados dependen de las monedas, fondos, tasas y datos configurados en la instalación. La documentación no sustituye las pruebas funcionales.

## 2. Conceptos esenciales

### 2.1. Monedas y fondos

Una moneda es un catálogo, por ejemplo USD, CUP o USDT. Un fondo es una cuenta operativa con nombre, tipo y moneda. Dos fondos pueden compartir moneda y seguir siendo distintos porque representan medios o saldos diferentes.

Tipos de fondo disponibles:
- Efectivo.
- Tarjeta.
- Bolsa.
- Saldo móvil.
- Wallet / USDT.

Un fondo puede tener dueño trabajador, límites mensuales de entrada y salida, número de tarjeta y estado activo/inactivo. El saldo se calcula a partir de los movimientos; no se edita directamente como un campo independiente.

### 2.2. Personas

El sistema distingue clientes y trabajadores. Los trabajadores pueden ser Gestor, Operador u Otros.
- Gestor: recibe remuneraciones en servicios compatibles y acumula su equivalente en USDT.
- Operador: recibe remuneración en recargas nacionales y acumula su equivalente en USDT.
- Otros: puede registrarse y aparecer como responsable de registro, pero no participa en el acumulado de gestor/operador.

Los beneficiarios se guardan asociados a un cliente. Sus datos pueden incluir teléfono, nombre, dirección, provincia, municipio, tarjeta, red y dirección de wallet, según el tipo de servicio.

### 2.3. Estados de operación

| Estado | Efecto |
|---|---|
| Pendiente | Guarda la operación; no genera movimientos de fondos. |
| En proceso | Continúa sin movimientos efectivos mientras no se complete. |
| Completada | Registra movimientos, recalcula ganancias y actualiza acumulados. |
| Cancelada | No queda como movimiento efectivo. Si estuvo completada, se registran movimientos inversos. |

El historial contable se conserva. Al revertir una operación completada, el sistema añade movimientos compensatorios en vez de borrar los movimientos anteriores.

## 3. Configuración inicial

Se recomienda configurar en este orden:

1. Monedas.
2. Fondos y sus monedas.
3. Tasas de cambio y ámbitos.
4. Clientes y trabajadores.
5. Beneficiarios, cuando sea necesario.
6. Montos predefinidos, promociones y catálogos territoriales, si se utilizan.

### 3.1. Monedas

En Configuración → Monedas, crea el código, nombre y estado activo. Utiliza códigos coherentes y únicos. Las monedas inactivas no deben estar disponibles normalmente para nuevas configuraciones, aunque los registros históricos pueden conservarlas.

### 3.2. Fondos

En Configuración → Fondos, registra nombre, tipo, moneda y dueño opcional. Configura topes mensuales de entrada y salida cuando corresponda. El dueño debe ser un trabajador.

Los topes mensuales condicionan la disponibilidad de fondos en formularios compatibles. El panel muestra la capacidad restante del período.

## 4. Tasas de cambio

Ruta: Configuración → Tasas de cambio.

Una tasa expresa cuántas unidades de moneda cotizada equivalen a una unidad de moneda base. Por ejemplo:

**1 USD = 300 CUP**

Para convertir 10 USD a CUP: 10 × 300 = 3.000 CUP. Para convertir 3.000 CUP a USD: 3.000 ÷ 300 = 10 USD.

La tasa debe ser positiva y las monedas base y cotizada deben ser distintas. Solo las tasas activas participan en conversiones.

### 4.1. Ámbitos independientes de cada extremo

El extremo base y el extremo cotizado se configuran por separado. Cada uno puede ser general, por modalidad o por fondo específico.

| Configuración del extremo | Fondo | Moneda | Modalidad |
|---|---|---|---|
| Fondo específico | Seleccionado | Deshabilitada y vacía en pantalla | Deshabilitada |
| Moneda general | Deshabilitado | Seleccionada | Vacía; opcional |
| Moneda + modalidad | Deshabilitado | Seleccionada | Seleccionada |
| Sin selección | Disponible | Disponible | Disponible |

Reglas importantes:
- Si seleccionas un fondo, la moneda y la modalidad de ese extremo se deshabilitan y quedan visualmente vacías. La moneda se obtiene internamente del fondo al guardar.
- Si seleccionas una moneda o una modalidad, el fondo de ese extremo se deshabilita.
- Una moneda sin modalidad es válida. La modalidad es opcional.
- Una modalidad sin moneda no es válida.
- No se permite seleccionar fondo y modalidad en el mismo extremo.
- Los extremos base y cotizado son independientes. Seleccionar un fondo en uno no altera el otro.
- Estas reglas se aplican tanto al crear como al editar una tasa.

La validación del servidor deriva la moneda del fondo; el comportamiento visual del navegador no sustituye la validación del formulario.

### 4.2. Prioridad y conversión inversa

Para una conversión con fondos reales, el sistema compara el ámbito del extremo de origen y el de destino. La prioridad de las tasas directas es:
1. Fondo específico compatible.
2. Modalidad compatible.
3. General.

Si no existe una tasa directa aplicable, el resolvedor puede utilizar una ruta guardada o buscar automáticamente una cadena de tasas activas. La tasa inversa utiliza el recíproco matemático.

Una tasa entre Fondo A y Fondo B no se aplica indiscriminadamente a todos los fondos de sus monedas. Deben coincidir los ámbitos configurados con los fondos reales de la conversión.

## 5. Transitividad entre tasas

La transitividad conecta tasas cuya moneda de llegada coincide con la moneda de salida del siguiente paso. Cada tasa puede recorrerse en sentido base → cotizada o inverso.

La aplicación contempla dos mecanismos:
- **Búsqueda automática:** el resolvedor explora tasas activas y busca una cadena compatible sin exigir que el usuario guarde previamente una ruta.
- **Ruta guardada:** permite seleccionar las tasas que se desean conectar y conservar la cadena resultante como configuración explícita. No es necesario seleccionarlas en el orden de recorrido: el formulario busca una secuencia que utilice todas las tasas seleccionadas exactamente una vez y prueba cada tasa en sentido original e inverso. Al guardar, conserva el orden conectado que encontró.

La conexión de monedas no es suficiente por sí sola: los ámbitos intermedios también deben ser compatibles. El formulario de rutas guardadas busca automáticamente el orden correcto entre las tasas seleccionadas; no exige que el usuario las introduzca consecutivamente en ese orden. Cada tasa puede invertirse de manera independiente. Si no existe una cadena que utilice todas las tasas exactamente una vez, o si los ámbitos intermedios son incompatibles, el formulario rechaza la ruta. La misma tasa no puede seleccionarse más de una vez en una ruta.

### 5.1. Compatibilidad de ámbitos intermedios

- General es compatible con cualquier ámbito.
- Fondo específico es compatible con el mismo fondo específico.
- Fondo específico es compatible con la modalidad del mismo tipo.
- Modalidad es compatible con la misma modalidad.
- Dos fondos específicos distintos no son compatibles como un mismo punto intermedio, aunque compartan moneda.
- Dos modalidades diferentes no son compatibles.

### 5.2. Ejemplo: SM → CUP-T → USDT

Supongamos dos tasas:
- Tasa 1: 1 SM del fondo Saldo Móvil origen = 4,5 CUP-T del fondo CUP en Transferencia (Tarjeta).
- Tasa 2: 1 USDT general = 1160 CUP-T del mismo fondo CUP en Transferencia (Tarjeta).

Para convertir SM a USDT:
1. La primera tasa se recorre hacia delante: SM → CUP-T, factor 4,5.
2. La segunda se recorre al revés: CUP-T → USDT, factor 1/1160.
3. El punto intermedio es el mismo fondo CUP-T en ambos pasos; por tanto, los ámbitos coinciden.
4. El factor total es 4,5 / 1160 = aproximadamente 0,003879310344827586 USDT por SM.

La segunda tasa no debe leerse como USDT → CUP-T en esta cadena: se recorre en sentido inverso. El fondo CUP-T es intermedio, no el destino final.

Si la primera tasa tiene un fondo específico en ambos extremos, la cadena comienza por su extremo base. Si solo el extremo cotizado tiene un ámbito específico, la primera tasa puede recorrerse al revés.

### 5.3. Cuando una cadena se considera inválida

Comprueba:
- Que la moneda final de un paso sea uno de los extremos de la siguiente tasa.
- Que ambas tasas estén activas y tengan valor positivo.
- Que los ámbitos intermedios sean compatibles.
- Que el orden seleccionado corresponda al recorrido deseado.
- Que la ruta no confunda un fondo intermedio con el fondo de destino.

El detalle de una ruta debe mostrar la secuencia orientada y sus factores. Guardar una ruta no crea tasas nuevas ni modifica los valores de las tasas originales.

## 6. Clientes, beneficiarios y trabajadores

### 6.1. Clientes y beneficiarios

Los clientes pueden crearse y consultarse desde Clientes. En formularios compatibles, los datos del cliente pueden introducirse durante la operación y reutilizarse si ya existe.

Los beneficiarios se asocian a un cliente. Selecciona un beneficiario existente o introduce uno nuevo. Comprueba que el teléfono, dirección, provincia, municipio, tarjeta o wallet correspondan al destino correcto.

### 6.2. Trabajadores y acumulados

Los gestores pueden recibir remuneración por recargas nacionales e internacionales y remesas en efectivo o transferencia. Los operadores reciben remuneración en recargas nacionales. Los trabajadores Otros no participan en estos acumulados.

Las remuneraciones se convierten a USDT y se acumulan cuando el servicio se completa. Las operaciones pendientes o en proceso no deben incrementar el acumulado.

## 7. Registro de operaciones

Ruta: Operaciones → Nueva operación. Selecciona el tipo de operación y completa los campos que muestra el formulario. El fondo de origen representa de dónde sale el dinero; el fondo de destino representa dónde entra el pago, según el tipo de operación.

### 7.1. Remesa en efectivo

Registra el fondo desde el que sale el dinero para el beneficiario, el importe recibido, el fondo que recibe el pago del cliente, la moneda y el importe pagado. Completa cliente, beneficiario y gestor si corresponde.

Si se utiliza mensajería, indica el fondo, moneda y cargo cobrado, además del fondo del costo de entrega y su costo real. Al completar, el cargo entra en el fondo de mensajería y el costo real sale del fondo de entrega.

### 7.2. Remesa por transferencia

Registra fondos, importes, cliente, beneficiario y gestor. Selecciona el destino Tarjeta o Wallet. Para tarjeta, completa el número; para wallet, la red y dirección. Verifica esos datos antes de completar.

### 7.3. Recarga nacional

El fondo de origen debe corresponder a Saldo móvil. Registra el monto que recibe el beneficiario, el fondo que recibe el pago, la moneda y el monto pagado. Puedes indicar gestor y remuneración. En el detalle se introduce el teléfono del beneficiario y, si aplica, operador y pago al operador.

El pago al operador se acumula en USDT al completar la recarga. No debe confundirse con un movimiento de salida inmediato del fondo.

### 7.4. Recarga internacional

Registra beneficiario, teléfono, fondo de origen, importe de recarga, fondo que recibe el pago, moneda e importe pagado. El gestor y su remuneración son opcionales según el formulario. Completa promociones y observaciones si corresponden.

### 7.5. Pago

Registra fondo de salida e importe. El detalle define el concepto. Para el concepto Pago a gestor/operador, selecciona un trabajador elegible e indica el importe en moneda del fondo y su equivalente en USDT. Al completar, el pago descuenta del acumulado del trabajador.

Los demás conceptos —por ejemplo proveedor, servicio, comisión, deuda u otro— utilizan sus campos específicos y no deben modificar acumulados de gestores u operadores.

### 7.6. Ingreso

Selecciona el fondo al que entra el dinero, importe, fecha/hora, responsable de registro y descripción. Al completar, se registra una entrada en el fondo.

### 7.7. Movimiento interno

Selecciona fondo de salida y fondo de entrada, e introduce los importes correspondientes a cada lado. Comprueba ambos importes y monedas antes de completar.

### 7.8. Compra

Selecciona fondo origen, importe pagado, fondo destino e importe recibido. Los fondos deben ser distintos y los importes positivos. Al completar, se registran los movimientos y se calcula la tasa de compra según el ámbito elegido para cada extremo.

Si el cálculo de la tasa requiere una decisión, la aplicación conduce a la pantalla de decisión. La compra no debe completarse ni aplicar movimientos hasta que se resuelva esa decisión.

## 8. Ciclo de vida de compras y movimientos

- Una compra pendiente no crea tasa ni movimientos.
- Al completar, se calcula/aplica la tasa y se registran los movimientos.
- Si una compra completada cambia a otro estado, se registran movimientos inversos. La tasa generada permanece como registro independiente.
- Completar dos veces una compra ya completada no debe duplicar movimientos ni tasas.
- Al editar una compra completada, el sistema revierte los movimientos anteriores y vuelve a aplicar los datos guardados si el estado final sigue siendo Completada.
- Si la tasa necesita una decisión manual, la operación conserva los datos editados y espera la decisión antes de completar.

Revisa el detalle de la operación y los movimientos relacionados después de cualquier edición o cambio de estado.

## 9. Pagos y acumulados de trabajadores

El acumulado de gestores y operadores comienza en cero. Se incrementa por remuneraciones de operaciones de servicio completadas y disminuye por pagos completados.

Los pagos se aplican cronológicamente a remuneraciones pendientes (FIFO). Si un pago supera el acumulado disponible, el saldo puede quedar negativo; el déficit representa un anticipo y se compensa con remuneraciones futuras.

Ejemplo: un gestor tiene 3 USDT acumulados y recibe un pago de 5 USDT. El saldo queda en -2 USDT. Si posteriormente genera 4 USDT de remuneración, los primeros 2 compensan el anticipo y quedan 2 USDT disponibles.

Al editar operaciones o cambiar sus estados, el sistema recalcula los acumulados a partir de los eventos completados.

## 10. Ganancias, dashboard y reportes

La ganancia se recalcula cuando cambian operaciones completadas. Los informes utilizan conversiones a USDT cuando hay una tasa aplicable para el fondo. No se deben sumar importes de monedas diferentes como si fueran una misma unidad.

El dashboard muestra fondos activos, saldos calculados y capacidad mensual restante. Los reportes presentan conteos por tipo/mes, mensajería, provincias con remesas, entradas y salidas por fondo y ganancias. Un dato no convertido por falta de tasa no debe interpretarse como un saldo cero.

## 11. Calculadora de cotizaciones

La Calculadora permite guardar cotizaciones manuales entre monedas X, Y y, opcionalmente, Z. Puede calcular relaciones faltantes y aplicar márgenes separados para gestores y clientes.

La calculadora es independiente de Configuración → Tasas de cambio. Guardar una cotización en la calculadora no crea una tasa operativa ni habilita conversiones de fondos.

## 12. Solución de problemas

| Situación | Qué revisar |
|---|---|
| No existe tasa aplicable | Monedas, dirección, tasa activa, ámbito de origen y destino y ruta intermedia. |
| La tasa debe ser mayor que cero | Introduce un valor positivo. |
| Moneda base y cotizada iguales | Selecciona monedas distintas. |
| No se habilita el fondo | Limpia la moneda y la modalidad del mismo extremo. |
| La moneda no aparece al elegir fondo | Es el comportamiento esperado; se obtiene internamente del fondo. |
| Modalidad sin moneda | Selecciona una moneda; la modalidad es opcional, no la moneda. |
| Cadena transitiva no conecta | Revisa el orden y el sentido de cada tasa. |
| Las monedas conectan pero la cadena es inválida | Revisa compatibilidad de los ámbitos intermedios. |
| No aparece gestor u operador | Comprueba el tipo de trabajador y su estado. |
| No se convierte un pago a USDT | Comprueba la moneda USDT y una tasa aplicable. |
| No cambia un acumulado | Verifica que la operación y el pago estén completados. |
| El reporte no muestra conversión | Puede faltar una tasa aplicable a la moneda del fondo. |

## 13. Buenas prácticas

- Configura monedas, fondos y tasas antes de registrar operaciones que requieran conversión.
- Utiliza nombres claros para distinguir fondos de la misma moneda.
- Revisa ámbitos y sentido de cada tasa antes de activarla.
- Mantén una copia de seguridad antes de aplicar migraciones o cambios sobre una base de datos real.
- No publiques `.env` ni credenciales. Utiliza `.env.example` como plantilla y configura los valores locales de forma privada.
- Comprueba el detalle y los movimientos después de completar, editar o cancelar una operación.
- Ejecuta `python manage.py check` y las pruebas automatizadas después de cambios técnicos.

## 14. Alcance de validación

Esta edición documenta la lógica y las correcciones de orientación de rutas incluidas en el código. La compilación sintáctica de Python y la revisión estática no demuestran por sí solas que las pruebas Django o los escenarios de interfaz hayan pasado. Para confirmar el comportamiento en una instalación concreta, ejecuta los comandos indicados en `LEEME_PRUEBAS.md` y realiza las pruebas funcionales con datos de prueba.


## Acceso a la aplicación web

En la instalación web, cada persona debe iniciar sesión con su propio usuario y contraseña. Todas las pantallas de trabajo requieren autenticación y la sesión puede cerrarse desde **Cerrar sesión** en el menú lateral. No existe registro público. La instalación está configurada para admitir como máximo dos cuentas; la cuenta administradora puede crear la segunda desde la administración de Django.
