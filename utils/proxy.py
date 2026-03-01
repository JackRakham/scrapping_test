import os

def get_proxies() -> dict:
    """
    Returns the proxy configuration for requests.
    Uses the Codalyx VIP proxy.
    """
    username = os.getenv("PROXY_USERNAME", "cust_mf4jvjg_p8Y7dsU")
    password = os.getenv("PROXY_PASSWORD", "PASSWORD") 
    host = "vip.codalyx.com"
    port = "3128"
    
    proxy_url = f"http://{username}:{password}@{host}:{port}"
    
    return {
        "http": proxy_url,
        "https": proxy_url,
    }

def get_httpx_proxies() -> dict:
    """
    Returns the proxy configuration formatted for httpx.
    """
    username = os.getenv("PROXY_USERNAME", "USERNAME")
    password = os.getenv("PROXY_PASSWORD", "PASSWORD") 
    host = "vip.codalyx.com"
    port = "3128"
    
    proxy_url = f"http://{username}:{password}@{host}:{port}"
    
    return {
        "http://": proxy_url,
        "https://": proxy_url,
    }

def get_playwright_proxy() -> dict:
    """
    Returns the proxy configuration formatted for Playwright.
    """
    username = os.getenv("PROXY_USERNAME", "cust_mf4jvjg_p8Y7dsU")
    password = os.getenv("PROXY_PASSWORD", "PASSWORD") 
    host = "vip.codalyx.com"
    port = "3128"
    
    return {
        "server": f"http://{host}:{port}",
        "username": username,
        "password": password
    }
