import json
import time
import hashlib
import httpx
import urllib.parse
from urllib.parse import urlparse, parse_qs
from utils.proxy import get_httpx_proxies
from models.item import ItemModel

def generate_sign(token: str, t: str, appKey: str, data: str) -> str:
    """Generates the MD5 signature for the mtop API."""
    string_to_hash = f"{token}&{t}&{appKey}&{data}"
    return hashlib.md5(string_to_hash.encode('utf-8')).hexdigest()

async def scrape_pdp(url: str, client: httpx.AsyncClient = None):
    """
    Extracts the product info from a Goofish item URL using httpx.
    Fetches the mtop token, generates the dynamic signature, and 
    extracts the required fields.
    
    Args:
        url (str): The Goofish item URL
        
    Returns:
        list: A list containing a dictionary with the extracted product data or an error.
    """
    parsed_url = urlparse(url)
    query_params = parse_qs(parsed_url.query)
    product_id = query_params.get('id', [None])[0]
    
    if not product_id:
        return [{"error": "No product ID found in URL"}]

    app_key = '34839810'
    data_payload = json.dumps({"itemId": product_id}, separators=(',', ':'))
    request_data = {'data': data_payload}
    
    # Check cache first
    from utils.cache import init_db, get_cached_item, save_cached_item
    init_db()  # Ensure DB is created
    
    cached_item = get_cached_item(str(product_id))
    if cached_item:
        print(f"Skipping network proxy request; item {product_id} retrieved from SQLite cache.")
        return cached_item
    
    headers = {
        'accept': 'application/json',
        'accept-language': 'en-US,en;q=0.9,es;q=0.8,es-ES;q=0.7,en-GB;q=0.6,es-CO;q=0.5',
        'content-type': 'application/x-www-form-urlencoded',
        'origin': 'https://www.goofish.com',
        'referer': 'https://www.goofish.com/',
        'priority': 'u=1, i',
        'sec-ch-ua': '"Not:A-Brand";v="99", "Microsoft Edge";v="145", "Chromium";v="145"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
        'sec-fetch-dest': 'empty',
        'sec-fetch-mode': 'cors',
        'sec-fetch-site': 'same-site',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36 Edg/145.0.0.0',
    }

    # Seeded cookie to help bypass the initial WAF
    seeded_cookies = {
        'cna': 'fdAnItRyPV0CAbqaJWmegPDt' 
    }

    proxies = get_httpx_proxies()
    proxy_url = proxies.get("http://")
    
    own_client = False
    if client is None:
        client = httpx.AsyncClient(proxy=proxy_url, verify=False, timeout=15)
        own_client = True
        
    try:
        # Step 1: Initial request to get the _m_h5_tk cookie
            initial_t = str(int(time.time() * 1000))
            
            api_base_url = (
                f"https://h5api.m.goofish.com/h5/mtop.taobao.idle.pc.detail/1.0/"
                f"?jsv=2.7.2&appKey={app_key}&t={initial_t}&sign=dummy"
                f"&v=1.0&type=originaljson&accountSite=xianyu&dataType=json"
                f"&timeout=20000&api=mtop.taobao.idle.pc.detail"
                f"&sessionOption=AutoLoginOnly&spm_cnt=a21ybx.item.0.0"
            )
            
            resp1 = await client.post(api_base_url, headers=headers, data=request_data, cookies=seeded_cookies)
            
            cookies = dict(client.cookies)
            m_h5_tk = cookies.get('_m_h5_tk')
            
            if not m_h5_tk:
                return [{"error": "Failed to retrieve _m_h5_tk cookie from Goofish", "resp_status": resp1.status_code, "resp_text": resp1.text, "headers": dict(resp1.headers)}]
                
            # Step 2: Extract token and generate final signature
            token = m_h5_tk.split('_')[0]
            t = str(int(time.time() * 1000))
            sign = generate_sign(token, t, app_key, data_payload)
            
            # Step 3: Final request with the correct signature and cookies
            final_url = (
                 f"https://h5api.m.goofish.com/h5/mtop.taobao.idle.pc.detail/1.0/"
                 f"?jsv=2.7.2&appKey={app_key}&t={t}&sign={sign}"
                 f"&v=1.0&type=originaljson&accountSite=xianyu&dataType=json"
                 f"&timeout=20000&api=mtop.taobao.idle.pc.detail"
                 f"&sessionOption=AutoLoginOnly&spm_cnt=a21ybx.item.0.0"
            )
            
            resp2 = await client.post(final_url, headers=headers, data=request_data)
            resp2.raise_for_status()
            
            json_data = resp2.json()
            ret_msg = json_data.get('ret', [''])[0]
            
            if "SUCCESS" not in ret_msg:
                 return [{"error": f"API Error: {ret_msg}", "raw": json_data}]
            
            # Step 4: Extraction logic
            item_data = json_data.get('data', {})
            item_do = item_data.get('itemDO', {})
            seller_do = item_data.get('sellerDO', {})
            
            images = [img.get('url') for img in item_do.get('imageInfos', [])]
            
            sold_price_str = item_do.get('soldPrice')
            sold_price = float(sold_price_str) if sold_price_str is not None else None
            
            browse_cnt = item_do.get('browseCnt')
            browse_cnt = int(browse_cnt) if browse_cnt is not None else None
            
            want_cnt = item_do.get('wantCnt')
            want_cnt = int(want_cnt) if want_cnt is not None else None
            
            collect_cnt = item_do.get('collectCnt')
            collect_cnt = int(collect_cnt) if collect_cnt is not None else None
            
            quantity = item_do.get('quantity')
            quantity = int(quantity) if quantity is not None else None
            
            category_id = item_do.get('categoryId')
            category_id = str(category_id) if category_id else None
            
            seller_id = seller_do.get('sellerId')
            seller_id = str(seller_id) if seller_id else None

            item = ItemModel(
                URL=url,
                ITEM_ID=str(item_do.get('itemId', product_id)),
                CATEGORY_ID=category_id,
                TITLE=item_do.get('title'),
                IMAGES=images,
                SOLD_PRICE=sold_price,
                BROWSE_COUNT=browse_cnt,
                WANT_COUNT=want_cnt,
                COLLECT_COUNT=collect_cnt,
                QUANTITY=quantity,
                GMT_CREATE=item_do.get('GMT_CREATE_DATE_KEY'),
                SELLER_ID=seller_id
            )
            
            # Save the successful result to SQLite
            save_cached_item(item)
            
            return item
            
    except httpx.HTTPError as e:
        return [{"error": f"HTTP error occurred: {str(e)}", "status_code": getattr(e.response, "status_code", None) if hasattr(e, "response") else None}]
    except Exception as e:
        return [{"error": f"Failed to extract data: {str(e)}"}]
    finally:
        if own_client:
            await client.aclose()