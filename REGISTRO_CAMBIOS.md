# Registro de cambios — revisión 18/12/2026

## Objetivo

Corregir el comportamiento de los extremos de las tasas de cambio y la orientación/validación de rutas transitivas, conservando las mejoras de seguridad y la documentación que ya estaban presentes en el ZIP recibido.

## Cambios de código

### `core/forms.py`

- `TransferRateForm`: al elegir un fondo, la moneda ya no se completa visualmente en el navegador. El formulario permite que el campo de moneda llegue vacío y deriva la moneda correcta desde el fondo durante `clean()`.
- Se actualizan etiquetas y textos de ayuda para expresar las reglas: fondo excluye moneda y modalidad; moneda o modalidad excluyen fondo; la modalidad es opcional, pero la moneda es necesaria cuando no hay fondo.
- `TransferRateRouteForm`: la dirección inicial de la cadena se deduce del extremo que realmente está configurado. Si la primera tasa tiene un ámbito en el extremo base, se comienza por base; si solo lo tiene en el cotizado, se comienza por cotizado y se recorre la tasa al revés.
- `TransferRateRouteForm`: valida tanto la continuidad de monedas como la compatibilidad de los ámbitos intermedios.
- `TransferRateRouteForm`: ya no exige que las tasas se seleccionen en el orden de recorrido. Busca una permutación que utilice todas las tasas seleccionadas exactamente una vez y prueba cada tasa en ambos sentidos. Persiste las tasas en el orden conectado descubierto.
- `TransferRateRouteForm`: rechaza tasas repetidas y muestra errores cuando no existe una cadena que conecte todas las tasas respetando fondos y modalidades.
- Los metadatos heredados de fondo de origen y destino se derivan de los extremos reales de la cadena orientada. Un fondo intermedio no se guarda como destino final.

### `core/templates/core/catalog_form.html`

- Se elimina el mapa JavaScript que rellenaba automáticamente la moneda del fondo.
- Al elegir un fondo, el campo de moneda se limpia y se deshabilita; también se limpia y deshabilita la modalidad.
- Al elegir una moneda o modalidad, se deshabilita el fondo.
- La configuración se aplica independientemente al extremo base y al cotizado y funciona al crear y editar.

### `core/views_catalogs.py`

- `_route_oriented_steps()` utiliza el mismo criterio de orientación inicial que el formulario.
- Una tasa inactiva o con valor no positivo invalida la cadena mostrada.
- Se comprueba la compatibilidad de los ámbitos intermedios al construir el detalle. Si no hay continuidad de moneda o de ámbito, la cadena no se presenta como válida.

### `core/test_rate_conversion.py`

Se incorporan cinco pruebas de regresión relevantes para rutas:
1. La cadena SM → CUP-T → USDT se orienta correctamente cuando la segunda tasa debe recorrerse al revés.
2. La búsqueda transitiva automática acepta la misma cadena.
3. El formulario reordena tres tasas seleccionadas fuera de orden y orienta individualmente la tasa inversa.
4. El formulario rechaza la selección duplicada de una misma tasa.
5. El formulario rechaza dos tasas cuyas monedas conectan, pero cuyos ámbitos intermedios son incompatibles.

## Documentación actualizada

- `LEEME_PRUEBAS.md`: reglas del formulario, prioridad, transitividad automática, ámbitos intermedios, selección de tasas fuera de orden, inversión individual, caso SM/CUP-T/USDT y plan de pruebas.
- `MANUAL_USUARIO.md`: fuente editable del manual.
- `Manual_de_usuario_Gestion_de_Fondos_actualizado.pdf`: manual actualizado.
- `Manual_usuario_Gestion_de_Fondos_actualizado.pdf`: copia actualizada con el mismo contenido para conservar el nombre de archivo existente.

## Seguridad conservada

Se conservan sin cambios `config/settings.py`, `.gitignore` y `.env.example` del ZIP recibido. El archivo local `.env` no se incluye en el paquete de entrega para evitar distribuir secretos; debe mantenerse en el equipo del usuario y no publicarse. La plantilla `.env.example` sí permanece.

## Validación realizada en esta revisión

- Compilación sintáctica de los archivos Python del proyecto: correcta (`compileall`).
- Se incorporan dos pruebas de regresión para selección fuera de orden e intento de seleccionar una misma tasa más de una vez.
- Las pruebas Django no se ejecutaron en el entorno de inspección porque Django no está instalado allí. No se afirma que hayan pasado.
- Para validación funcional en el entorno del proyecto, ejecutar:

```powershell
python manage.py check
python manage.py test core.test_rate_conversion
```

Después, probar desde la interfaz el caso SM → CUP-T → USDT y las combinaciones del formulario descritas en `LEEME_PRUEBAS.md`.

## Eliminación del límite de prueba de siete días

- Se eliminó el control temporal de siete días, su pantalla de desbloqueo, la contraseña de desbloqueo y su middleware.
- Se añadió la migración `0029_remove_trialstate.py` para retirar el modelo de estado de prueba de la base de datos.
- La aplicación ya no requiere ni lee variables `TRIAL_*`.


## Preparación para despliegue web privado

- Se configuró PostgreSQL como motor predeterminado para producción, con soporte para `DATABASE_URL` y variables separadas. SQLite solo se usa si se selecciona explícitamente `DB_ENGINE=sqlite`.
- Se desactivó DEBUG por defecto y se añadieron hosts/orígenes CSRF configurables, cookies seguras, HTTPS detrás de proxy y HSTS.
- Se incorporaron Gunicorn, Psycopg y WhiteNoise para ejecutar Django y servir estáticos en producción.
- Se añadió inicio/cierre de sesión y protección de todas las vistas de la aplicación para usuarios autenticados.
- Se restringió el alta de usuarios desde el administrador a un máximo de dos cuentas. No existe registro público.
- Se retiraron variables residuales `TRIAL_*`. La migración `0029_remove_trialstate.py` permanece para eliminar el modelo histórico.
- Se añadió `DESPLIEGUE_UPPCODER.md` con variables, comandos y creación de las dos cuentas.
- Se excluyeron del paquete de producción el lanzador local, la configuración Docker local, los registros de error y la base SQLite. Las migraciones existentes conservan los catálogos geográficos.

La validación funcional completa debe ejecutarse en el entorno PostgreSQL del hosting; no se declara realizada en este paquete.
