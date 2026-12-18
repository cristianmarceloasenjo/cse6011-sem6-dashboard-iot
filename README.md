# Estación meteorológica IoT · CSE6011 SEM6

Copia de trabajo independiente. No modifica el firmware de SEM4, las reglas de Firebase ni Arduino Cloud.
La consigna exige **React → consultas públicas FastAPI → MySQL** y **dispositivo → escritura con JWT**.
No se necesita sesión de usuario para visualizar. La aplicación no recibe ni almacena el JWT.

## Plantilla y estructura

Adaptación de [CoreUI Free React Admin Template](https://github.com/coreui/coreui-free-react-admin-template), commit `54ab678eda5fea84d442b887c28e05c97e9ebe40`, licencia MIT incluida en `frontend/LICENSE`. Se reemplazó el inicio de sesión y la navegación de ejemplo por un panel de lectura con tarjetas, cuatro gráficos y tabla. Las tarjetas y controles utilizan componentes CoreUI; las gráficas usan Chart.js vía `@coreui/react-chartjs`.

- `frontend/src/App.jsx`: pantalla, componentes, filtros, paginación y consultas. Intervalo de refresco: 15 segundos.
- `backend/main.py`: API con CORS limitado, validación, consultas públicas y mutaciones con JWT.
- `backend/db.py`: conexión a MySQL y definición de la tabla indexada por dispositivo y fecha.
- `backend/inicializar.py`: crea tabla e importa 578 lecturas reales exportadas de Firebase; no son lecturas actuales.
- `backend/puente_serial.py`: permite enviar nuevas mediciones físicas del ESP32 por USB sin regrabarlo.
- `evidencias/`: pruebas obtenidas en el entorno de trabajo; no son capturas de Postman ni de una nueva lectura física.

## Ejecutar en Windows

Requiere Node 24 (probado; Node 20.14 no es compatible con el Vite de esta plantilla), Python 3.12+ y Docker Desktop iniciado, o MySQL 8 con una base de datos y un usuario de aplicación ya configurados. No abrir puertos de router. Los servicios de este ejercicio quedan en localhost.

1. Copia `.env.example` a `.env` y `backend/.env.example` a `backend/.env`. Define dos contraseñas distintas para MySQL, usando la de aplicación en ambos archivos. Genera un secreto JWT independiente de 32 bytes o más (por ejemplo `python -c "import secrets; print(secrets.token_hex(32))"`) y pégalo solo en `backend/.env`. No publiques estos archivos ni envíes ese valor por chat.
2. Desde el directorio raíz: `docker compose up -d mysql`. Espera la inicialización. Si usas una instancia MySQL existente, configura host/puerto, base y usuario específicos para la práctica; no reutilices una cuenta administradora en el backend.
3. En una terminal PowerShell:

   ```powershell
   cd backend
   py -3 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe inicializar.py
   .\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
   ```

4. En otra terminal, copia `frontend/.env.example` a `frontend/.env` si quieres cambiar URL o estación; el valor predeterminado es `http://127.0.0.1:8000`. Ejecuta:

   ```powershell
   cd frontend
   npm.cmd ci --include=optional
   npm.cmd run start -- --host 127.0.0.1
   ```

Si Vite no encuentra el componente nativo de Rolldown en Windows, vuelve a instalar las dependencias ejecutando npm con Node 24, no con un Node anterior.

5. Abre `http://127.0.0.1:5173` o el puerto que muestre Vite. Si el puerto cambia, añade su origen exacto a `SEM6_ORIGINS` y reinicia FastAPI. No uses `*` ni agregues credenciales al frontend.

## Contrato HTTP

| Método y ruta | Autenticación | Resultado |
|---|---|---|
| GET /api/lecturas/ultima?sensor_id=… | Ninguna | Objeto de última lectura o null |
| GET /api/lecturas?sensor_id=… | Ninguna | items, total, pagina, limite |
| GET /api/lecturas/promedios?sensor_id=… | Ninguna | Fecha local, promedios de temperatura/humedad y n |
| POST /api/lecturas | JWT | 201 e identificador generado por la API |
| PUT /api/lecturas/{id} | JWT | 200; solo el dispositivo dueño de la lectura |

`fecha_inicio` y `fecha_fin` (YYYY-MM-DD) son opcionales, inclusivas en America/Santiago, y se admiten en historial y promedios. `pagina` comienza en 1; `limite` es de 1 a 200 (por defecto 25). Historial descendente por `fecha_ms` e ID; gráficos ascendentes. Las tarjetas no se filtran por fecha: muestran el último dato guardado para la estación. El sello histórico viene de Firebase y el nuevo de FastAPI; ambos reflejan registro en el servidor, no un reloj del DHT11.

## Validar con Postman y el equipo conectado

- Prueba los tres GET con **No Auth**. Antes de recibir una nueva lectura, espera ver **26 °C / 40 %**, ID `883195-807e1134`, **12/12/2026 00:41:43 (Chile)**, si solo se cargó el archivo histórico. Verifica la misma fila con `backend/evidencia_sql.sql`.
- En Postman prueba POST con un JSON válido, sin JWT, y PUT sin JWT: deben responder 401. El JWT es solo para el emisor. Luego prueba un intervalo vacío y detén/reanuda el backend para verificar el aviso de conexión.
- Cuando la API esté activa en el mismo Windows que el ESP32: confirma el puerto en Arduino IDE y **cierra solo el Monitor Serie**, sin apagar la placa. En `backend`, ejecuta `.\.venv\Scripts\python.exe token_local.py` y copia temporalmente el JWT (caduca en una hora). Ejecuta `.\.venv\Scripts\python.exe puente_serial.py COM6 --limite 3`, ajusta COM6 al puerto real y pega el JWT cuando lo solicite. No grabes el paso donde aparece el token. El puente imprime el ID y el HTTP 201, no credenciales.
- Captura el ID del puente, la misma fila en la consulta SQL, la respuesta GET de Postman sin credencial y el tablero actualizado. El camino es **ESP32/DHT11 → USB/serie en Windows → POST JWT de FastAPI → MySQL → GET público de React**. La prueba automatizada usa un envío sintético identificado por separado; no sustituye esta evidencia.
- Para repetir el ensayo automatizado con una base de prueba limpia: `python verificar.py` desde backend. Requiere API en ejecución y la carga original de 578 lecturas; inserta y elimina solo su propia fila sintética.

No subas `.env`, JWT, historial privado no solicitado, claves del ESP32, trazas con cabecera Authorization ni configuraciones de Firebase. Para publicar código, revisa lo que vas a incluir; los datos aplicados contienen telemetría de temperatura/humedad e identificador, pero el historial exportado se puede excluir de GitHub y usar localmente para evidencias.

## Datos de prueba privados

El repositorio no incluye la exportación de Firebase. Para arrancar sin ella, ejecuta `python inicializar.py --solo-esquema`. Para repetir las pruebas históricas, coloca tu copia autorizada de `lecturas.csv` en la carpeta `datos/`. Verifica que las variables de entorno reales, las credenciales y el historial no aparezcan en los archivos a publicar.
