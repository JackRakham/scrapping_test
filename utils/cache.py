import sqlite3
import json
import logging
import os
from models.item import ItemModel

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
os.makedirs(DB_DIR, exist_ok=True)
DB_PATH = os.path.join(DB_DIR, "goofish_cache.db")

def init_db():
    """Initializes the SQLite cache database and table if they don't exist."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS items_cache (
                item_id TEXT PRIMARY KEY,
                json_data TEXT,
                scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
    except Exception as e:
        logging.error(f"Error initializing cache DB: {e}")
    finally:
        if 'conn' in locals():
            conn.close()

def get_cached_item(item_id: str) -> ItemModel | None:
    """Retrieves an ItemModel from the cache if it exists."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT json_data FROM items_cache WHERE item_id = ?", (item_id,))
        result = cursor.fetchone()
        
        if result:
            json_str = result[0]
            data_dict = json.loads(json_str)
            return ItemModel(**data_dict)
            
        return None
    except Exception as e:
        logging.error(f"Error reading from cache DB by item ID {item_id}: {e}")
        return None
    finally:
        if 'conn' in locals():
            conn.close()

def save_cached_item(item: ItemModel):
    """Saves an ItemModel into the cache database."""
    if not item or not item.ITEM_ID:
        return
        
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Serialize the pydantic model to a JSON string
        json_data = json.dumps(item.model_dump(), ensure_ascii=False)
        
        cursor.execute('''
            INSERT OR REPLACE INTO items_cache (item_id, json_data)
            VALUES (?, ?)
        ''', (item.ITEM_ID, json_data))
        
        conn.commit()
    except Exception as e:
        logging.error(f"Error saving to cache DB item {item.ITEM_ID}: {e}")
    finally:
        if 'conn' in locals():
            conn.close()
