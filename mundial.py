import datetime
import os
import re
import sys
import time

import requests

sys.stdout.reconfigure(encoding='utf-8')

SITE_BASE = 'https://supermercadosmundial.com.br'
SITE_PAGE = '/departamentos/categoria/ofertas.json'
SITE_REFERER = f'{SITE_BASE}/mundial-total'
GRAPHQL_SOURCES = [
    ('https://mundial-api.supermercadosmundial.com.br/graphql', 'internal', 'Mundial-api'),
    ('https://mundial-api.supermercadosmundial.com.br/graphql', 'mercafacil', 'MundialTotal-app'),
    ('https://mundial-server-develop.mable.agency/graphql', 'internal', 'Mundial-dev'),
    ('https://mundial-server-develop.mable.agency/graphql', 'mercafacil', 'MundialTotal-app'),
]
STORE_NAME = 'Mundial'
FIELDS = ['cod', 'produto', 'preco', 'preco_original', 'unidade', 'loja', 'marca', 'ean', 'fonte']
HEADER = 'data;' + ';'.join(FIELDS)
HEADERS = {
    'User-Agent': 'OpenAI File Downloader, XaiImageApiFetch/1.0',
    'Accept': '*/*',
    'Accept-Language': 'pt-BR,pt;q=0.9',
    'x-nextjs-data': '1',
}
WHERE = {
    'status': ['active'],
    'store': [],
    'sku': [],
    'onlyWithIntersectionInWikimee': False,
    'offerCategoriesStatus': ['active', 'inactive'],
    'onlyWithWikimeeMetaVisibleOnSite': False,
    'productStatus': ['active'],
}
GRAPHQL_QUERY = '''
query($provider: OfferProviderEnum, $limit: Int, $offset: Int, $where: ProductOfferWhereInput!) {
  offers(provider: $provider, limit: $limit, offset: $offset, where: $where) {
    id
    price
    oldPrice
    measureUnit
    description
    store { id name }
    product { sku name customName ean brand { name } }
  }
}
'''


def clean_text(value):
    if value is None:
        return ''
    return re.sub(r'\s+', ' ', str(value)).strip().replace(';', ',')


def parse_price(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return round(float(value), 2)
    text = str(value).replace('\u00a0', '').replace('R$', '').replace(' ', '')
    text = text.replace('.', '').replace(',', '.')
    match = re.search(r'-?\d+(?:\.\d+)?', text)
    return round(float(match.group()), 2) if match else None


def normalize_site_offer(offer):
    product = offer.get('product') or {}
    return {
        'cod': clean_text(product.get('sku')),
        'produto': clean_text(product.get('customName') or product.get('description') or product.get('name')),
        'preco': parse_price(offer.get('price')),
        'preco_original': parse_price(offer.get('oldPrice')),
        'unidade': clean_text(offer.get('measureUnit') or product.get('customUnit') or product.get('customWeight')),
        'loja': 'Site',
        'marca': clean_text(product.get('customBrand')),
        'ean': clean_text(product.get('ean')),
        'fonte': 'Mundial-site',
    }


def normalize_graphql_offer(offer, fonte):
    product = offer.get('product') or {}
    store = offer.get('store') or {}
    brand = product.get('brand') or {}
    return {
        'cod': clean_text(product.get('sku')),
        'produto': clean_text(product.get('name') or product.get('customName') or offer.get('description')),
        'preco': parse_price(offer.get('price')),
        'preco_original': parse_price(offer.get('oldPrice')),
        'unidade': clean_text(offer.get('measureUnit')),
        'loja': clean_text(store.get('name')) or STORE_NAME,
        'marca': clean_text(brand.get('name') or product.get('customBrand')),
        'ean': clean_text(product.get('ean')),
        'fonte': fonte,
    }


def dedupe(rows):
    seen = set()
    unique = []
    for row in rows:
        key = tuple(row.get(field) for field in FIELDS)
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)
    return unique


def write_rows(path, rows):
    today = datetime.datetime.now().strftime('%Y-%m-%d')
    new_file = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, 'a+', encoding='utf-8') as handle:
        if new_file:
            handle.write(HEADER + '\n')
        for row in rows:
            values = [today] + [row.get(field) if row.get(field) is not None else '' for field in FIELDS]
            handle.write(';'.join(str(value) for value in values) + '\n')


def request_json(session, url, params=None, payload=None):
    last_error = None
    for attempt in range(3):
        try:
            if payload is None:
                response = session.get(url, params=params, timeout=30)
            else:
                response = session.post(url, json=payload, timeout=60)
            response.raise_for_status()
            return response.json()
        except Exception as error:
            last_error = error
            time.sleep(1 + attempt)
    raise last_error


def get_build_id(session):
    response = session.get(f'{SITE_BASE}/mundial-total', headers={'Referer': SITE_REFERER}, timeout=30)
    response.raise_for_status()
    match = re.search(r'"buildId":"([^"]+)"', response.text)
    if not match:
        raise RuntimeError('buildId do site nao encontrado')
    return match.group(1)


def fetch_site(session, build_id):
    rows = []
    url = f'{SITE_BASE}/_next/data/{build_id}{SITE_PAGE}'
    for page in range(1, 201):
        data = request_json(session, url, params={'slug': 'ofertas', 'page': page})['pageProps']
        offers = data.get('offers') or []
        if not offers:
            break
        rows.extend(normalize_site_offer(offer) for offer in offers)
        total = data.get('totalOfOffers') or 0
        print(f'  [Mundial-site] pagina {page}: {len(offers)} ofertas ({len(rows)}/{total})')
        if total and page * len(offers) >= total:
            break
        time.sleep(0.2)
    return rows


def fetch_graphql(session, url, provider, fonte):
    payload = {
        'query': GRAPHQL_QUERY,
        'variables': {'provider': provider, 'limit': 1000, 'offset': 0, 'where': WHERE},
    }
    data = request_json(session, url, payload=payload)
    if data.get('errors'):
        raise RuntimeError(data['errors'][0]['message'])
    offers = (data.get('data') or {}).get('offers') or []
    rows = [normalize_graphql_offer(offer, fonte) for offer in offers]
    print(f'  [{fonte}] provider={provider}: {len(rows)} ofertas')
    return rows


def main():
    session = requests.Session()
    session.headers.update(HEADERS)
    rows = []

    try:
        build_id = get_build_id(session)
        print(f'[Mundial-site] buildId={build_id}')
        rows.extend(fetch_site(session, build_id))
    except Exception as error:
        print(f'[Mundial-site] falha: {error}')

    for url, provider, fonte in GRAPHQL_SOURCES:
        try:
            rows.extend(fetch_graphql(session, url, provider, fonte))
        except Exception as error:
            print(f'[{fonte}] falha ({provider}): {error}')

    unique = dedupe(rows)
    if not unique:
        print('[Mundial] Nenhuma oferta coletada. Abortando.')
        return

    filename = f'mundial_{datetime.datetime.now().strftime("%Y%m")}.txt'
    write_rows(filename, unique)
    print(f'[Mundial] {len(unique)} ofertas gravadas em {filename}')


if __name__ == '__main__':
    main()
