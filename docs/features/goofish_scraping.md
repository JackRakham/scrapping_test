# Goofish Scraping Feature

## Overview
This feature handles the extraction of product information from Goofish (Idle Fish) URLs using asynchronous `httpx` requests to the `mtop.taobao.idle.pc.detail` internal API. This architecture is designed for high-throughput batch processing.

## Features
- **Product ID Extraction**: Extracts the `id` parameter from the Goofish PDP URL.
- **Dynamic Signature Generation**: Solves the Taobao/Goofish `mtop` signature by requesting an `_m_h5_tk` cookie and hashing the token, timestamp, and payload with MD5.
- **Data Scraping**: Fetches the PDP data efficiently without a browser. Extracts the following fields: `ITEM_ID`, `CATEGORY_ID`, `TITLE`, `IMAGES`, `SOLD_PRICE`, `BROWSE_COUNT`, `WANT_COUNT`, `COLLECT_COUNT`, `QUANTITY`, `GMT_CREATE`, `SELLER_ID`.
- **Proxy Support**: Proxies all HTTP traffic through a configured Codalyx proxy.

## Implementation Details
The core logic resides in `scraping.py` and `proxy.py`.

### `proxy.py`
Contains the `get_httpx_proxies()` helper which constructs the proxy dictionary formatted for `httpx` using Codalyx VIP credentials from environment variables (`PROXY_USERNAME`, `PROXY_PASSWORD`).

### `scraping.py`
Given a URL, it extracts the `id`. It sends an initial request to grab the unencrypted `_m_h5_tk` cookie. Then, using `hashlib.md5`, it generates the specific `sign` parameter expected by Goofish based on the token part of the cookie, the current timestamp, the app key, and the JSON payload. Finally, it sends the authenticated payload.

## Scalability
- The extraction logic leverages the raw JSON payload provided by the app's internal API (`mtop`).
- The native `httpx` + MD5 hashing approach means memory and CPU overhead is minimal compared to headless browsers, making it suitable to scrape 10,000+ items rapidly.
