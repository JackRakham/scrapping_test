import axios, { AxiosInstance } from 'axios';
import https from 'https';
import crypto from 'crypto';
import fs from 'fs';
import path from 'path';
import { parse } from 'csv-parse';
import Database from 'better-sqlite3';
import dotenv from 'dotenv';

dotenv.config();

// Configuración
const PROXY_URL = process.env.PROXY_URL;
if (!PROXY_URL) {
    console.error("ERROR: La variable de entorno PROXY_URL no está configurada.");
    process.exit(1);
}

const INPUT_CSV = path.join(__dirname, 'data', 'goofish_urls.csv');
const OUTPUT_TXT = path.join(__dirname, 'output', 'goofish_results.txt');
const CONCURRENCY_LIMIT = 50;

// Initializing SQLite Cache
const DB_DIR = path.join(__dirname, 'data');
if (!fs.existsSync(DB_DIR)) fs.mkdirSync(DB_DIR, { recursive: true });
const DB_PATH = path.join(DB_DIR, 'goofish_cache.db');
const db = new Database(DB_PATH);

db.exec(`
    CREATE TABLE IF NOT EXISTS items_cache (
        item_id TEXT PRIMARY KEY,
        json_data TEXT,
        scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
`);

const stmtGetItem = db.prepare('SELECT json_data FROM items_cache WHERE item_id = ?');
const stmtSaveItem = db.prepare('INSERT OR REPLACE INTO items_cache (item_id, json_data) VALUES (?, ?)');

interface ItemModel {
    URL: string;
    ITEM_ID: string;
    CATEGORY_ID: string | null;
    TITLE: string | null;
    IMAGES: string[] | null;
    SOLD_PRICE: number | null;
    BROWSE_COUNT: number | null;
    WANT_COUNT: number | null;
    COLLECT_COUNT: number | null;
    QUANTITY: number | null;
    GMT_CREATE: string | null;
    SELLER_ID: string | null;
}

// Generates the MD5 signature for the mtop API
function generateSign(token: string, t: string, appKey: string, data: string): string {
    const stringToHash = `${token}&${t}&${appKey}&${data}`;
    return crypto.createHash('md5').update(stringToHash, 'utf8').digest('hex');
}

function createClient(): AxiosInstance {
    const parsedProxy = new URL(PROXY_URL as string);
    return axios.create({
        proxy: {
            protocol: parsedProxy.protocol.replace(':', ''),
            host: parsedProxy.hostname,
            port: parseInt(parsedProxy.port || '80', 10),
            auth: {
                username: decodeURIComponent(parsedProxy.username),
                password: decodeURIComponent(parsedProxy.password)
            }
        },
        httpsAgent: new https.Agent({ rejectUnauthorized: false }),
        timeout: 20000
    });
}

function parseIntSafe(val: any): number | null {
    if (val === undefined || val === null) return null;
    const n = parseInt(val, 10);
    return isNaN(n) ? null : n;
}

function parseFloatSafe(val: any): number | null {
    if (val === undefined || val === null) return null;
    const n = parseFloat(val);
    return isNaN(n) ? null : n;
}

async function scrapePdp(url: string, client: AxiosInstance): Promise<{ status: string, item?: ItemModel, error?: string, raw?: string }> {
    const parsedUrl = new URL(url);
    const idParam = parsedUrl.searchParams.get('id');
    const productId = idParam ? idParam.split(',')[0] : '';

    if (!productId) {
        return { status: 'ERROR', error: 'No product ID found' };
    }

    // Check Catch First
    try {
        const cached = stmtGetItem.get(productId) as any;
        if (cached && cached.json_data) {
            return { status: 'SUCCESS', item: JSON.parse(cached.json_data) as ItemModel };
        }
    } catch (e: any) {
        console.error(`Cache read error for ${productId}:`, e.message);
    }

    const appKey = '34839810';
    const dataPayload = JSON.stringify({ itemId: productId });
    const requestData = `data=${encodeURIComponent(dataPayload)}`;

    const headers = {
        'accept': 'application/json',
        'accept-language': 'en-US,en;q=0.9',
        'content-type': 'application/x-www-form-urlencoded',
        'origin': 'https://www.goofish.com',
        'priority': 'u=1, i',
        'sec-fetch-dest': 'empty',
        'sec-fetch-mode': 'cors',
        'sec-fetch-site': 'same-site',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36',
        'cookie': 'cna=fdAnItRyPV0CAbqaJWmegPDt;'
    };

    try {
        const initialT = Date.now().toString();
        const apiBaseUrl = `https://h5api.m.goofish.com/h5/mtop.taobao.idle.pc.detail/1.0/?jsv=2.7.2&appKey=${appKey}&t=${initialT}&sign=dummy&v=1.0&type=originaljson&accountSite=xianyu&dataType=json&timeout=20000&api=mtop.taobao.idle.pc.detail&sessionOption=AutoLoginOnly&spm_cnt=a21ybx.item.0.0`;

        const resp1 = await client.post(apiBaseUrl, requestData, { headers });
        let mH5Tk = '';
        const setCookieHeaders = resp1.headers['set-cookie'] || [];

        for (const cookieStr of setCookieHeaders) {
            const match = cookieStr.match(/_m_h5_tk=([^;]+)/);
            if (match) {
                mH5Tk = match[1];
            }
        }

        if (!mH5Tk) return { status: 'ERROR', error: "Failed to retrieve _m_h5_tk cookie" };

        const token = mH5Tk.split('_')[0];
        const t = Date.now().toString();
        const sign = generateSign(token, t, appKey, dataPayload);

        const finalUrl = `https://h5api.m.goofish.com/h5/mtop.taobao.idle.pc.detail/1.0/?jsv=2.7.2&appKey=${appKey}&t=${t}&sign=${sign}&v=1.0&type=originaljson&accountSite=xianyu&dataType=json&timeout=20000&api=mtop.taobao.idle.pc.detail&sessionOption=AutoLoginOnly&spm_cnt=a21ybx.item.0.0`;

        const newCookies = setCookieHeaders.map(c => c.split(';')[0]).join('; ');
        const finalCookies = `${headers.cookie} ${newCookies}`;
        const finalHeaders = { ...headers, cookie: finalCookies };

        const resp2 = await client.post(finalUrl, requestData, { headers: finalHeaders });

        if (resp2.data && resp2.data.data && resp2.data.data.itemDO) {
            const itemDo = resp2.data.data.itemDO || {};
            const sellerDo = resp2.data.data.sellerDO || {};

            const item: ItemModel = {
                URL: url,
                ITEM_ID: String(itemDo.itemId || productId),
                CATEGORY_ID: itemDo.categoryId ? String(itemDo.categoryId) : null,
                TITLE: itemDo.title || null,
                IMAGES: Array.isArray(itemDo.imageInfos) ? itemDo.imageInfos.map((i: any) => i.url) : null,
                SOLD_PRICE: parseFloatSafe(itemDo.soldPrice),
                BROWSE_COUNT: parseIntSafe(itemDo.browseCnt),
                WANT_COUNT: parseIntSafe(itemDo.wantCnt),
                COLLECT_COUNT: parseIntSafe(itemDo.collectCnt),
                QUANTITY: parseIntSafe(itemDo.quantity),
                GMT_CREATE: itemDo.GMT_CREATE_DATE_KEY || null,
                SELLER_ID: sellerDo.sellerId ? String(sellerDo.sellerId) : null
            };

            // Save Cache
            try {
                stmtSaveItem.run(item.ITEM_ID, JSON.stringify(item));
            } catch (e: any) {
                console.error(`Cache save error for ${item.ITEM_ID}:`, e.message);
            }

            return { status: 'SUCCESS', item };
        }

        return { status: 'ERROR', error: 'Unknown response structure', raw: JSON.stringify(resp2.data).slice(0, 200) };
    } catch (error: any) {
        return { status: 'ERROR', error: error.message };
    }
}

async function processUrls() {
    // Preparar directorio de salida
    const OUTPUT_CSV = path.join(__dirname, 'output', 'goofish_results.csv');
    const outputDir = path.dirname(OUTPUT_CSV);
    if (!fs.existsSync(outputDir)) {
        fs.mkdirSync(outputDir, { recursive: true });
    }

    const isNewFile = !fs.existsSync(OUTPUT_CSV) || fs.statSync(OUTPUT_CSV).size === 0;
    const outputStream = fs.createWriteStream(OUTPUT_CSV, { flags: 'a' });

    if (isNewFile) {
        outputStream.write("URL,ITEM_ID,CATEGORY_ID,TITLE,IMAGES,SOLD_PRICE,BROWSE_COUNT,WANT_COUNT,COLLECT_COUNT,QUANTITY,GMT_CREATE,SELLER_ID\n");
    }

    const urls: string[] = [];

    // Leer CSV
    console.log(`Leyendo CSV desde: ${INPUT_CSV}`);
    const parser = fs.createReadStream(INPUT_CSV).pipe(parse({ columns: true, skip_empty_lines: true }));

    for await (const record of parser) {
        if (record.URL) urls.push(record.URL);
    }

    console.log(`Encontradas ${urls.length} URLs. Iniciando scraping con concurrencia de ${CONCURRENCY_LIMIT}...`);

    let index = 0;
    let processedCount = 0;
    const client = createClient();
    const startTime = Date.now();

    // Función de trabajador asíncrono
    const worker = async (workerId: number) => {
        while (index < urls.length) {
            const currentIdx = index++;
            if (currentIdx >= urls.length) break;
            const url = urls[currentIdx];

            // Jitter para evitar bloqueos
            await new Promise(res => setTimeout(res, Math.random() * 1000 + 500));

            const result = await scrapePdp(url, client);
            processedCount++;

            // Calculate velocity
            const elapsedSeconds = (Date.now() - startTime) / 1000;
            const velocity = (processedCount / elapsedSeconds).toFixed(2);

            if (result.status === 'SUCCESS' && result.item) {
                const item = result.item;
                const escapeCsv = (val: any) => {
                    if (val === null || val === undefined) return '';
                    const str = String(val);
                    if (str.includes(',') || str.includes('"') || str.includes('\n')) {
                        return `"${str.replace(/"/g, '""')}"`;
                    }
                    return str;
                };

                const imagesStr = item.IMAGES ? item.IMAGES.join(',') : '';
                const row = [
                    escapeCsv(item.URL),
                    escapeCsv(item.ITEM_ID),
                    escapeCsv(item.CATEGORY_ID),
                    escapeCsv(item.TITLE),
                    escapeCsv(imagesStr),
                    escapeCsv(item.SOLD_PRICE),
                    escapeCsv(item.BROWSE_COUNT),
                    escapeCsv(item.WANT_COUNT),
                    escapeCsv(item.COLLECT_COUNT),
                    escapeCsv(item.QUANTITY),
                    escapeCsv(item.GMT_CREATE),
                    escapeCsv(item.SELLER_ID)
                ].join(',');

                outputStream.write(row + '\n');
                console.log(`[EXITO] [${velocity} req/s] ${processedCount}/${urls.length}: ${item.ITEM_ID} - ${item.TITLE}`);
            } else {
                console.error(`[FALLO] [${velocity} req/s] ${processedCount}/${urls.length}: ${url} -> ${result.error}`);
            }
        }
    };

    // Lanzar N workers simultáneos
    const workers = Array.from({ length: CONCURRENCY_LIMIT }, (_, i) => worker(i + 1));
    await Promise.all(workers);

    outputStream.end();
    db.close();
    console.log("¡Proceso por lotes finalizado exitosamente!");
}

processUrls().catch(err => {
    console.error(err);
    db.close();
});