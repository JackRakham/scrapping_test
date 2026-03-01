import pandas as pd
import os
import logging
import asyncio
import csv
import random
import httpx
from typing import Optional
from scraping import scrape_pdp
from models.item import ItemModel
from utils.proxy import get_httpx_proxies
from dotenv import load_dotenv

load_dotenv()

# Configuración básica de logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Configuraciones de Archivos y Concurrencia
INPUT_CSV = os.path.join("data", "goofish_urls.csv")
OUTPUT_CSV = os.path.join("data", "goofish_dataset.csv")
CONCURRENCY_LIMIT = 40  # Mantenido alto gracias a rotación dinámica de conexiones

class ProxyManager:
    """Manages a pool of connections and automatically rotates them when 429s happen."""
    def __init__(self, pool_size=10):
        self.pool_size = pool_size
        self.clients = []
        self.lock = asyncio.Lock()
        self.proxy_url = get_httpx_proxies().get("http://")
        
    def _create_client(self):
        limits = httpx.Limits(max_connections=15, max_keepalive_connections=15)
        # Generar headers únicos en user-agent para simular clientes completamente aislados
        return httpx.AsyncClient(proxy=self.proxy_url, limits=limits, verify=False, timeout=20)
        
    async def initialize(self):
        for _ in range(self.pool_size):
            self.clients.append(self._create_client())
            
    async def get_client(self):
        async with self.lock:
            return random.choice(self.clients)
            
    async def rotate_client(self, bad_client):
        """Removes the burned client and inserts a fresh connection simulating a new user."""
        async with self.lock:
            if bad_client in self.clients:
                self.clients.remove(bad_client)
                await bad_client.aclose()
                new_client = self._create_client()
                self.clients.append(new_client)
                logger.info("♻️ ROTACIÓN ACTIVA: Se eliminó cliente bloqueado y se inyectó una conexión limpia.")
                return new_client
            return random.choice(self.clients)
            
    async def close_all(self):
        for c in self.clients:
            await c.aclose()

async def process_url(url: str, sem: asyncio.Semaphore, writer: csv.DictWriter, csv_file, lock: asyncio.Lock, proxy_manager: ProxyManager):
    """Procesa una única URL controlada por el semáforo y la guarda en el CSV en tiempo real.
    Implementa hasta 5 reintentos con 'Exponential Backoff' en caso de topar con un rate limit 429.
    """
    max_retries = 5
    base_backoff = 2.0
    
    for attempt in range(max_retries):
        async with sem:
            client = await proxy_manager.get_client()
            # Jitter aleatorio
            await asyncio.sleep(random.uniform(0.1, 0.8))
            
            try:
                item = await scrape_pdp(url, client=client)
                
                if isinstance(item, ItemModel):
                    item_dict = item.model_dump()
                    
                    if isinstance(item_dict.get('IMAGES'), list):
                        item_dict['IMAGES'] = ",".join(item_dict['IMAGES'])
                    
                    async with lock:
                        writer.writerow(item_dict)
                        csv_file.flush()
                        
                    return # ¡Éxito! Salimos de la función
                else:
                    error_string = str(item)
                    
                    if "FAIL_BIZ_ITEM_DEL_NOT_FOUND" in error_string:
                        logger.warning(f"Producto eliminado o inexistente: {url}. Omitido definitivamente.")
                        return
                    
                    logger.warning(f"Intento {attempt+1}/{max_retries} fallido para {url}. Razón: {error_string}")
                        
            except Exception as e:
                logger.error(f"Fallo grave en la URL {url}: {e}. Reintentando...")
        
        # Fuera del bloque de concurrencia 'sem' para no saturar los slots mientras esperamos el Rate Limit
        if attempt < max_retries - 1:
            backoff_time = (base_backoff ** attempt) + random.uniform(2.0, 5.0)
            logger.info(f"Backoff dinámico: Esperando {backoff_time:.1f}s antes de reintentar {url}...")
            await asyncio.sleep(backoff_time)
            
    logger.error(f"Se agotaron todos los {max_retries} reintentos para la URL {url}. Omitida.")
    # Rotar el cliente del pool al agotarse todos los intentos (IP virtual baneada)
    await proxy_manager.rotate_client(client)

def get_output_filename(base_name="goofish_dataset_full.csv", output_dir="data"):
    """
    Retorna el nombre del archivo donde se guardará el dataset.
    Ya NO crea copias versionadas con (1), (2), etc., sino que retorna el mismo archivo
    para continuar escribiendo sobre él en modo 'a' (append).
    """
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        
    return os.path.join(output_dir, base_name)

async def process_dataset():
    """Lee el CSV original, compara con el output para resumir progreso, e inicia el web scraping."""
    if not os.path.exists(INPUT_CSV):
        logger.error(f"El archivo de entrada no existe: {INPUT_CSV}")
        return

    logger.info(f"Cargando URLs desde {INPUT_CSV}")
    try:
        df = pd.read_csv(INPUT_CSV)
    except Exception as e:
        logger.error(f"Error cargando CSV principal: {e}")
        return

    urls = df['URL'].dropna().tolist()
    logger.info(f"Se encontraron {len(urls)} URLs en total.")
    
    # Determinar el nombre del archivo de salida que no esté usado
    OUTPUT_CSV = get_output_filename()
    logger.info(f"El archivo de salida será: {OUTPUT_CSV}")
    
    processed_urls = set()
    file_mode = 'w'
    write_header = True
        
    urls_to_process = [u for u in urls if u not in processed_urls]
    logger.info(f"URLs restantes por procesar: {len(urls_to_process)}")

    if not urls_to_process:
        logger.info("¡Todas las URLs ya han sido procesadas! Fin del script.")
        return

    # Preparativos de asyncio
    file_lock = asyncio.Lock()
    sem = asyncio.Semaphore(CONCURRENCY_LIMIT)
    
    # Manager de Proxies Rotativos
    proxy_manager = ProxyManager(pool_size=10)
    await proxy_manager.initialize()
    
    # Extraer los nombres de las columnas directamente del modelo de Pydantic
    fieldnames = list(ItemModel.schema()['properties'].keys())
    
    try:
        with open(OUTPUT_CSV, mode=file_mode, newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            if write_header:
                writer.writeheader()
                
            # Segmentado en pequeños lotes para no hacer explotar la memoria RAM
            chunk_size = 1000
            for i in range(0, len(urls_to_process), chunk_size):
                chunk = urls_to_process[i:i + chunk_size]
                logger.info(f"Procesando lote {i//chunk_size + 1}/{(len(urls_to_process) + chunk_size - 1)//chunk_size}...")
                
                tasks = [process_url(url, sem, writer, f, file_lock, proxy_manager) for url in chunk]
                await asyncio.gather(*tasks)
    finally:
        logger.info("Cerrando todas las conexiones del pool de proxies.")
        await proxy_manager.close_all()

async def main():
    logger.info("==========================================")
    logger.info("INICIANDO PROCESADOR MASIVO DE DATASET")
    logger.info("==========================================")
    await process_dataset()
    logger.info("Proceso terminado exitosamente.")

if __name__ == "__main__":
    asyncio.run(main())
