# Live Function Names Miner

Este proyecto es una herramienta que extrae en tiempo real los nombres de funciones y métodos más utilizados en proyectos populares de **Python** y **Java** en GitHub, permitiendo visualizar su frecuencia (Ranking) dinámicamente.

El sistema está dividido en dos microservicios altamente desacoplados, implementando el patrón de arquitectura **Productor-Consumidor**:

1. **Miner (Productor)**: Componente que sondea periódicamente la API de GitHub en busca de archivos de código en los lenguajes objetivos, y usa analizadores sintácticos (`ast` en Python) y expresiones regulares avanzadas en Java para extraer y limpiar los nombres de los métodos. Luego despacha cada palabra hacia el sistema de mensajería (Redis).
2. **Visualizer (Consumidor)**: Aplicación implementada con FastAPI WebSockets. Se suscribe a Redis para consolidar la frecuencia de palabras de manera asíncrona, y envía a los clientes conectados (Browsers) el top-N actualizado en "vivo", para que la interfaz gráfica (HTML + Chart.js) lo dibuje de forma interactiva.

## Requisitos Previos
- Instalar **Docker** y **Docker Compose**.

## Instrucciones de Ejecución

1. Configura un Token de Acceso Personal (PAT) de GitHub en el archivo `.env` para evitar bloqueos drásticos por volumen de peticiones API (si no quieres usarlo, igual correrá tolerando el delay):
   ```
   GITHUB_TOKEN=tu_token_aqui_ghp_...
   ```
2. Inicia todo el ecosistema con Docker Compose en la raíz del proyecto:
   ```bash
   docker compose up --build
   ```
3. Dirígete a tu explorador web en:
   [http://localhost:8000](http://localhost:8000)
    
   Podrás ver la tabla gráfica (barras dinámicas) llenándose y reordenádose interactivamente a medida que el Miner procesa los repositorios. Tienes también disponible un input para personalizar cuántas palabras componen el _top-N_ a visualizar.

## Decisiones de Diseño Principal
- **Redis Pub/Sub**: Se utiliza un hilo asíncrono desde el WebFramework (FastAPI) para recibir millones de palabras sin bloquear la carga o la recarga de clientes TCP (WebSocket).
- **Tráfico Controlado JS**: El visualizador no envía el diccionario completo tras cada token extraído para no saturar la red (lo cual resultaba en cuellos de botella); en cambio, realiza un broadcast periódico asíncrono y delega la partición del Top-N a la capa cliente.
