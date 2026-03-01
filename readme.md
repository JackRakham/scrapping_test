# Instalación

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

# Microservicio

El microservicio está implementado en `main.py` utilizando FastAPI.
Expone un endpoint principal `/scrapePDP` que recibe una URL por query param y retorna la información extraída de Goofish.
Por debajo utiliza httpx con proxies y cuenta con un caché simple integrado para evitar solicitudes repetidas a la misma URL.

Para ejecutar el servidor localmente:
```bash
python main.py
```

# Llenado dataset

El archivo `fill_dataset.py` es un script asíncrono diseñado para procesar de forma masiva un listado de URLs guardado en `data/goofish_urls.csv`.
Itera sobre las filas del CSV, llama internamente a la función de scraping y guarda los datos procesados estructurados según el `ItemModel` en un nuevo archivo de salida (`goofish_dataset.csv`).
Utiliza un semáforo de concurrencia para evitar bloqueos del servidor objetivo.
