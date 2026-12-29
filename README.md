# Fund Management System



A web-based fund management application built with **Django** and **PostgreSQL**, designed to manage multi-currency funds, financial transactions, exchange rates, employee compensation, profits, and operational reports.



The application provides tools to track fund balances, process transactions, perform direct and multi-step currency conversions, and maintain an operational history.



## Main Features



### 1. Multi-currency Fund Management

- Create and manage funds in different currencies.

- Support for cash, cards, mobile balances, wallets, and other fund types.

- Assign fund owners and configure monthly incoming and outgoing limits.

- Calculate balances based on recorded transactions.



### 2. Exchange Rate Management

- Configure exchange rates between different currencies.

- Associate exchange rate endpoints with specific funds, modalities, or general currency scopes.

- Apply a priority system for selecting applicable exchange rates:

&#x20; 1. Compatible fund-specific rates.

&#x20; 2. Compatible modality-specific rates.

&#x20; 3. General rates.

- Support inverse exchange rates.



### 3. Multi-step Currency Conversion

- Automatically search for compatible conversion paths.

- Configure and save explicit conversion routes.

- Support forward and reverse use of individual exchange rates.

- Validate currency continuity and intermediate scope compatibility.

- Calculate conversions across multiple currencies.



### 4. Transaction Management

The application supports several transaction types:



- Cash remittances.

- Bank transfer remittances.

- Domestic mobile top-ups.

- International top-ups.

- Payments and income.

- Internal fund transfers.

- Purchases.



Transactions have different statuses and corresponding accounting effects. Completed transactions generate fund movements, while cancellations and certain edits generate compensating movements to preserve the transaction history.



### 5. Customers and Beneficiaries

- Register and manage customers.

- Associate beneficiaries with customers.

- Store beneficiary information required by different transaction types.



### 6. Employee Compensation

- Manage employees according to their roles.

- Calculate compensation in USDT.

- Track accumulated compensation from completed services.

- Register payments against accumulated balances.

- Apply payments chronologically to outstanding compensation.



### 7. Profit Calculation and Reporting

- Recalculate profits when completed transactions change.

- Display fund balances and monthly capacity.

- Generate operational reports, including transaction summaries, incoming and outgoing movements, messaging activity, and profit information.



### 8. Dashboard and Quotation Calculator

- Dashboard with operational fund information.

- Independent quotation calculator for currency relationships and configurable margins.



## Technology Stack



| Technology | Purpose |

|---|---|

| Python | Main programming language |

| Django 5.2 | Web application framework |

| PostgreSQL | Production database |

| SQLite | Optional local database |

| Psycopg | PostgreSQL connectivity |

| Gunicorn | WSGI application server |

| WhiteNoise | Static file serving |

| django-htmx | Dynamic interface interactions |

| django-simple-history | Historical record tracking |



## Technical Highlights



- Server-side validation of exchange rate configurations.

- Automatic discovery of multi-step conversion paths.

- Compatibility checks for intermediate fund and modality scopes.

- Transaction history preservation through compensating movements.

- Authentication and protected application views.

- Environment-based configuration for sensitive settings.

- HTTPS-related security settings and secure session cookies.

- Database migrations for schema evolution.

- Automated tests for access control and exchange rate conversion.



## Project Documentation



The repository includes documentation in Spanish:



- `MANUAL_USUARIO.md` — User manual in Markdown.

- `Manual_de_usuario_Gestion_de_Fondos_actualizado.pdf` — PDF version of the user manual.

- `LEEME_PRUEBAS.md` — Testing and validation guide.

- `REGISTRO_CAMBIOS.md` — Technical change history.

- `DESPLIEGUE_UPPCODER.md` — Deployment configuration and instructions.



## Installation and Configuration



### Requirements



- Python 3.12.8

- PostgreSQL for the production configuration.

- pip



### 1. Clone the repository



```bash

git clone https://github.com/Patricialdv/gestion_fondos.git

cd gestion_fondos

```



### 2. Create and activate a virtual environment



```bash

python -m venv .venv

```



Windows:



```powershell

.\\.venv\\Scripts\\Activate.ps1

```



Linux / macOS:



```bash

source .venv/bin/activate

```



### 3. Install dependencies



```bash

pip install -r requirements.txt

```



### 4. Configure environment variables



Create a `.env` file based on `.env.example` and configure the required values for your environment.



At a minimum, configure:



- `DJANGO_SECRET_KEY`

- `DJANGO_DEBUG`

- `DJANGO_ALLOWED_HOSTS`

- Database connection settings.



**Never publish `.env` files, passwords, database credentials, or production secrets.**



### 5. Apply database migrations



```bash

python manage.py migrate

```



### 6. Create an administrator account



```bash

python manage.py createsuperuser

```



### 7. Run the development server



```bash

python manage.py runserver

```



Open `http://127.0.0.1:8000/` in your browser.



## Testing



Run the Django system checks:



```bash

python manage.py check

```



Run the exchange rate conversion tests:



```bash

python manage.py test core.test_rate_conversion

```



Run the access control tests:



```bash

python manage.py test core.test_access

```



See `LEEME_PRUEBAS.md` for additional testing scenarios and validation instructions.



## Deployment



The application includes a deployment configuration for web hosting using PostgreSQL, Gunicorn, and WhiteNoise.



Refer to `DESPLIEGUE_UPPCODER.md` for environment variables, deployment commands, and hosting configuration.



Production credentials and environment-specific settings must be configured privately on the hosting platform.



## Project Purpose



This project demonstrates the development of a business-oriented web application involving financial workflows, multi-currency accounting logic, exchange rate resolution, authentication, database management, automated testing, and production deployment.



---



# Sistema de Gestión de Fondos



Aplicación web desarrollada con **Django** y **PostgreSQL**, diseñada para gestionar fondos en múltiples monedas, operaciones financieras, tasas de cambio, remuneraciones de trabajadores, ganancias e informes operativos.



La aplicación permite controlar los saldos de los fondos, procesar operaciones, realizar conversiones monetarias directas y transitivas, y conservar el historial de los movimientos.



## Funcionalidades principales



### 1. Gestión de fondos multimoneda

- Crear y administrar fondos en diferentes monedas.

- Gestionar fondos de efectivo, tarjetas, saldos móviles, wallets y otros tipos.

- Asignar propietarios y configurar límites mensuales de entradas y salidas.

- Calcular los saldos a partir de los movimientos registrados.



### 2. Gestión de tasas de cambio

- Configurar tasas de cambio entre distintas monedas.

- Asociar los extremos de las tasas a fondos específicos, modalidades o ámbitos generales.

- Aplicar un sistema de prioridad para seleccionar las tasas correspondientes:

&#x20; 1. Tasas compatibles de fondos específicos.

&#x20; 2. Tasas compatibles por modalidad.

&#x20; 3. Tasas generales.

- Admitir conversiones mediante tasas inversas.



### 3. Conversión monetaria transitiva

- Buscar automáticamente rutas de conversión compatibles.

- Configurar y guardar rutas explícitas de conversión.

- Permitir el uso directo e inverso de cada tasa individual.

- Validar la continuidad de las monedas y la compatibilidad de los ámbitos intermedios.

- Calcular conversiones entre múltiples monedas.



### 4. Gestión de operaciones

La aplicación permite gestionar diferentes tipos de operaciones:



- Remesas en efectivo.

- Remesas por transferencia.

- Recargas nacionales.

- Recargas internacionales.

- Pagos e ingresos.

- Movimientos internos entre fondos.

- Compras.



Las operaciones tienen distintos estados y efectos contables. Las operaciones completadas generan movimientos en los fondos, mientras que las cancelaciones y determinadas modificaciones generan movimientos compensatorios para conservar el historial.



### 5. Clientes y beneficiarios

- Registrar y administrar clientes.

- Asociar beneficiarios a los clientes.

- Almacenar los datos necesarios de los beneficiarios según el tipo de operación.



### 6. Remuneraciones de trabajadores

- Administrar trabajadores según sus funciones.

- Calcular remuneraciones en USDT.

- Controlar las remuneraciones acumuladas por servicios completados.

- Registrar pagos contra los acumulados.

- Aplicar los pagos cronológicamente a las remuneraciones pendientes.



### 7. Cálculo de ganancias e informes

- Recalcular las ganancias cuando cambian las operaciones completadas.

- Mostrar saldos de fondos y capacidad mensual.

- Generar informes operativos, incluidos resúmenes de operaciones, entradas y salidas por fondo, actividad de mensajería e información sobre ganancias.



### 8. Dashboard y calculadora de cotizaciones

- Panel principal con información operativa de los fondos.

- Calculadora independiente de cotizaciones entre monedas y márgenes configurables.



## Tecnologías utilizadas



| Tecnología | Utilización |

|---|---|

| Python | Lenguaje principal |

| Django 5.2 | Framework de desarrollo web |

| PostgreSQL | Base de datos de producción |

| SQLite | Base de datos local opcional |

| Psycopg | Conexión con PostgreSQL |

| Gunicorn | Servidor de aplicaciones WSGI |

| WhiteNoise | Servicio de archivos estáticos |

| django-htmx | Interacciones dinámicas de la interfaz |

| django-simple-history | Registro histórico de cambios |



## Aspectos técnicos destacados



- Validación en el servidor de las configuraciones de tasas de cambio.

- Búsqueda automática de rutas de conversión con múltiples tasas.

- Comprobación de compatibilidad de fondos y modalidades en los ámbitos intermedios.

- Conservación del historial de operaciones mediante movimientos compensatorios.

- Autenticación y protección de las vistas de la aplicación.

- Configuración mediante variables de entorno para proteger los datos sensibles.

- Configuración de seguridad relacionada con HTTPS y cookies de sesión.

- Migraciones de base de datos para la evolución del esquema.

- Pruebas automatizadas de control de acceso y conversión de tasas.



## Documentación del proyecto



El repositorio incluye los siguientes documentos en español:



- `MANUAL_USUARIO.md` — Manual de usuario en Markdown.

- `Manual_de_usuario_Gestion_de_Fondos_actualizado.pdf` — Versión PDF del manual.

- `LEEME_PRUEBAS.md` — Guía de pruebas y validación.

- `REGISTRO_CAMBIOS.md` — Historial técnico de cambios.

- `DESPLIEGUE_UPPCODER.md` — Configuración e instrucciones de despliegue.



## Instalación y configuración



### Requisitos



- Python 3.12.8

- PostgreSQL para la configuración de producción.

- pip



### 1. Clonar el repositorio



```bash

git clone https://github.com/Patricialdv/gestion_fondos.git

cd gestion_fondos

```



### 2. Crear y activar un entorno virtual



```bash

python -m venv .venv

```



Windows:



```powershell

.\\.venv\\Scripts\\Activate.ps1

```



Linux / macOS:



```bash

source .venv/bin/activate

```



### 3. Instalar las dependencias



```bash

pip install -r requirements.txt

```



### 4. Configurar las variables de entorno



Crea un archivo `.env` tomando como referencia `.env.example` y configura los valores necesarios para tu entorno.



Como mínimo, configura:



- `DJANGO_SECRET_KEY`

- `DJANGO_DEBUG`

- `DJANGO_ALLOWED_HOSTS`

- Los parámetros de conexión a la base de datos.



**Nunca publiques archivos `.env`, contraseñas, credenciales de bases de datos ni secretos de producción.**



### 5. Aplicar las migraciones



```bash

python manage.py migrate

```



### 6. Crear una cuenta administradora



```bash

python manage.py createsuperuser

```



### 7. Ejecutar el servidor de desarrollo



```bash

python manage.py runserver

```



Abre `http://127.0.0.1:8000/` en tu navegador.



## Pruebas



Ejecutar las comprobaciones del sistema Django:



```bash

python manage.py check

```



Ejecutar las pruebas de conversión de tasas:



```bash

python manage.py test core.test_rate_conversion

```



Ejecutar las pruebas de control de acceso:



```bash

python manage.py test core.test_access

```



Consulta `LEEME_PRUEBAS.md` para conocer otros escenarios de prueba e instrucciones de validación.



## Despliegue



La aplicación incluye una configuración de despliegue web mediante PostgreSQL, Gunicorn y WhiteNoise.



Consulta `DESPLIEGUE_UPPCODER.md` para conocer las variables de entorno, los comandos de despliegue y la configuración del hosting.



Las credenciales de producción y los parámetros específicos del entorno deben configurarse de forma privada en la plataforma de alojamiento.



## Objetivo del proyecto



Este proyecto demuestra el desarrollo de una aplicación web orientada a la gestión empresarial, que integra flujos financieros, lógica contable multimoneda, resolución de tasas de cambio, autenticación, gestión de bases de datos, pruebas automatizadas y despliegue en un entorno de producción.

