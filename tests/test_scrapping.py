import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import scraping
import asyncio
import json
from dotenv import load_dotenv

load_dotenv()

async def main():
    print("Iniciando prueba de scraping final...")
    url = "https://www.goofish.com/item?id=995598771021"
    result = await scraping.scrape_pdp(url)
    
    print("\nResultados:")
    # Convert Pydantic model to dictionary for JSON serialization
    print(json.dumps(result.dict(), indent=4, ensure_ascii=False))

if __name__ == "__main__":
    asyncio.run(main()) 