# Despliegue de Gestión de Fondos en Uppcoder

Esta edición está preparada para ejecutarse como una única aplicación web privada, con PostgreSQL y un máximo de dos cuentas de usuario. No incluye la base SQLite ni datos de operación. Las provincias y municipios se cargan mediante las migraciones existentes.

## 1. Recursos y variables

Crea una aplicación web y una base de datos PostgreSQL en el hosting. Configura las variables de entorno del servicio:

- `DJANGO_SECRET_KEY`: secreto largo y aleatorio, distinto de cualquier valor de ejemplo.
- `DJANGO_DEBUG`: `false`.
- `DJANGO_ALLOWED_HOSTS`: host asignado por Uppcoder, sin `https://`.
- `DJANGO_CSRF_TRUSTED_ORIGINS`: origen completo, por ejemplo `https://mi-app.ejemplo.com`.
- `DJANGO_SECURE_SSL_REDIRECT`: `true`.
- `DATABASE_URL`: URL PostgreSQL privada proporcionada por el servicio, con `sslmode=require` si el proveedor lo exige.

No subas `.env` ni secretos al repositorio. `.env.example` es solo una plantilla.

## 2. Comandos de despliegue

Comando de compilación/instalación:

```bash
pip install -r requirements.txt
```

Comando de inicio (también incluido en `Procfile`):

```bash
python manage.py collectstatic --noinput && python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 120
```

Si la plataforma usa el `Procfile`, este contiene el comando Gunicorn. Ejecuta las migraciones como tarea de release si Uppcoder ofrece esa opción; si no, el comando anterior las ejecuta antes de iniciar el servidor.

## 3. Crear exactamente las dos cuentas

Después del primer despliegue, abre la consola/shell del servicio y ejecuta:

```bash
python manage.py createsuperuser
```

Crea la primera cuenta con un nombre de usuario y contraseña seguros. Luego inicia sesión en `/admin/` y crea la segunda cuenta desde **Users**. La administración impide crear una tercera cuenta. No habilites registro público ni compartas la cuenta administradora.

La primera cuenta debe ser superusuario para administrar la segunda. La segunda debe ser un usuario normal, sin permisos de administración, salvo que decidas expresamente lo contrario.

## 4. Acceso

La portada redirige al inicio de sesión. Todas las vistas de la aplicación requieren autenticación. El panel `/admin/` conserva además los controles de permisos propios de Django. No existe formulario de registro público.

## 5. Verificaciones tras publicar

1. Abrir la URL en una ventana privada: debe aparecer el inicio de sesión.
2. Intentar abrir directamente `/operaciones/` sin sesión: debe redirigir al login.
3. Entrar con cada una de las dos cuentas.
4. Confirmar que el segundo usuario no puede entrar al panel administrativo.
5. Comprobar que desde administración no se puede crear una tercera cuenta.
6. Revisar que CSS e imágenes cargan correctamente.
7. Ejecutar `python manage.py check --deploy` desde el entorno de producción.

## 6. Datos existentes

El ZIP original contenía una SQLite con únicamente los catálogos geográficos de provincias y municipios entre sus registros de negocio; estos catálogos se crean mediante las migraciones de Django. No se incluye esa SQLite en el despliegue para evitar que producción use accidentalmente una base local. No se han trasladado registros operativos porque no había registros de ese tipo en la SQLite inspeccionada.

La migración `0029_remove_trialstate` elimina el modelo antiguo del control de prueba. No se borra ninguna tabla de operaciones ni de fondos.
