"""Verified, versioned public document downloads and bounded local text/OCR extraction."""
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import urljoin, urlsplit
import xml.etree.ElementTree as ET
import zipfile

from . import catalog, source_fetch
from .source_access import requires_human_verification

MAX_BYTES = 50 * 1024 * 1024
EXTENSIONS = {'.pdf', '.zip', '.docx', '.xlsx', '.doc', '.xls'}


def initialize(db):
    db.executescript('''
    CREATE TABLE IF NOT EXISTS stored_documents (
        id TEXT PRIMARY KEY, url TEXT NOT NULL, hash TEXT NOT NULL, extension TEXT NOT NULL,
        size INTEGER NOT NULL, storage TEXT NOT NULL, location TEXT NOT NULL,
        pages TEXT NOT NULL, text_state TEXT NOT NULL, checked_at TEXT NOT NULL,
        UNIQUE(url,hash));
    CREATE INDEX IF NOT EXISTS stored_document_url ON stored_documents(url,checked_at);
    CREATE TABLE IF NOT EXISTS document_failures (
        url TEXT PRIMARY KEY, detail TEXT NOT NULL, checked_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS document_http (url TEXT PRIMARY KEY, etag TEXT, modified TEXT);
    ''')


def fetch(url):
    import httpx
    hosts = source_fetch.document_hosts()
    if not source_fetch.allowed_url(url, hosts):
        raise ValueError('Document URL is outside registered public hosts')
    ext = source_fetch.document_extension(url)
    if ext not in EXTENSIONS:
        raise ValueError('Unsupported document extension')
    initial_host = urlsplit(url).hostname
    redirect_hosts = {initial_host, initial_host.removeprefix('www.'), 'www.' + initial_host.removeprefix('www.')} | source_fetch.DOC_HOSTS
    with catalog.connect() as db:
        cache = db.execute('SELECT etag,modified FROM document_http WHERE url=?', (url,)).fetchone()
    request_headers = {'User-Agent': source_fetch.AGENT}
    if cache:
        if cache[0]: request_headers['If-None-Match'] = cache[0]
        if cache[1]: request_headers['If-Modified-Since'] = cache[1]
    with httpx.Client(timeout=httpx.Timeout(30, connect=10), follow_redirects=False) as client:
        for _ in range(4):
            source_fetch.public_host(urlsplit(url).hostname)
            with client.stream('GET', url, headers=request_headers) as response:
                if response.status_code == 304:
                    return None, ext, {}
                if response.is_redirect:
                    target = urljoin(url, response.headers.get('location', ''))
                    if not source_fetch.allowed_url(target, redirect_hosts):
                        raise ValueError('Document redirect needs source validation')
                    url = target
                    continue
                response.raise_for_status()
                chunks, size = [], 0
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise ValueError('Document exceeds the 50 MB limit')
                    chunks.append(chunk)
                data = b''.join(chunks)
                if requires_human_verification(data[:65536], response.headers):
                    raise source_fetch.AccessError('human_verification', 'Document requires administrator verification')
                validate(data, ext)
                return data, ext, {'etag': response.headers.get('etag'), 'modified': response.headers.get('last-modified')}
    raise ValueError('Too many document redirects')


def validate(data, extension):
    if extension == '.pdf':
        if not data.startswith(b'%PDF-'):
            raise ValueError('The official link did not return a PDF')
        import pymupdf
        with pymupdf.open(stream=data, filetype='pdf') as document:
            if document.page_count == 0:
                raise ValueError('PDF has no pages')
    elif extension in {'.zip', '.docx', '.xlsx'}:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = archive.infolist()
            if len(members) > 2000 or sum(item.file_size for item in members) > 100 * 1024 * 1024:
                raise ValueError('Archive expansion exceeds limits')
            for item in members:
                if item.flag_bits & 1 or item.file_size / max(item.compress_size, 1) > 500:
                    raise ValueError('Encrypted or oversized compressed content is unsupported')
                if '..' in Path(item.filename).parts or item.filename.startswith(('/', '\\')):
                    raise ValueError('Unsafe archive member path')
            if extension == '.docx' and 'word/document.xml' not in archive.namelist():
                raise ValueError('Not a Word document')
            if extension == '.xlsx' and 'xl/workbook.xml' not in archive.namelist():
                raise ValueError('Not an Excel workbook')
            if archive.testzip() is not None:
                raise ValueError('Archive checksum failed')
    elif not data.startswith(bytes.fromhex('d0cf11e0a1b11ae1')):
        raise ValueError('The document does not match its Office binary extension')


def pdf_pages(data, *, ocr=False):
    import pymupdf
    pages, scanned = [], 0
    with pymupdf.open(stream=data, filetype='pdf') as document:
        for page in list(document)[:100]:
            text = page.get_text()
            if not text.strip() and ocr:
                scanned += 1
                if scanned > 10:
                    raise ValueError('Scanned PDF exceeds the ten-page OCR budget; manual processing required')
                with tempfile.TemporaryDirectory(prefix='tenderguru-ocr-') as folder:
                    image = Path(folder) / 'page.png'
                    area = max(1, page.rect.width * page.rect.height)
                    scale = min(150 / 72, math.sqrt(12_000_000 / area))
                    page.get_pixmap(matrix=pymupdf.Matrix(scale, scale)).save(str(image))
                    result = subprocess.run(['tesseract', str(image), 'stdout', '-l',
                                             os.environ.get('TENDERGURU_OCR_LANG', 'eng'), '--psm', '6'],
                                            capture_output=True, timeout=35, check=True)
                    text = result.stdout.decode('utf-8', errors='replace')
            pages.append(text[:100000])
    return pages


def extract(data, extension):
    if extension == '.pdf':
        pages = pdf_pages(data, ocr=os.environ.get('TENDERGURU_OCR') == '1')
        return pages, 'extracted' if any(p.strip() for p in pages) else 'ocr_required'
    if extension in {'.docx', '.xlsx'}:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = ['word/document.xml'] if extension == '.docx' else [
                name for name in archive.namelist() if name == 'xl/sharedStrings.xml' or name.startswith('xl/worksheets/sheet') and name.endswith('.xml')][:50]
            pages = []
            for name in names:
                raw = archive.read(name)
                if b'<!DOCTYPE' in raw or b'<!ENTITY' in raw:
                    raise ValueError('Office XML entity declarations are unsupported')
                tree = ET.fromstring(raw)
                pages.append(' '.join(text for text in tree.itertext())[:100000])
            return pages, 'extracted' if extension == '.docx' else 'extracted_raw_cells'
    return [], 'stored_binary'


def store(url, data, extension, *, s3=None):
    digest = hashlib.sha256(data).hexdigest()
    with catalog.connect() as db:
        existing = db.execute('SELECT id,size,text_state FROM stored_documents WHERE url=? AND hash=?', (url, digest)).fetchone()
        if existing:
            db.execute('UPDATE stored_documents SET checked_at=? WHERE id=?',
                       (datetime.now(timezone.utc).isoformat(timespec='seconds'), existing[0]))
            return {'id': existing[0], 'hash': digest, 'size': existing[1], 'text_state': existing[2], 'unchanged': True}
    key = 'tender-documents/' + digest[:2] + '/' + digest + extension
    bucket = os.environ.get('TENDERGURU_DOCUMENT_BUCKET')
    if bucket:
        if s3 is None:
            import boto3
            s3 = boto3.client('s3')
        s3.put_object(Bucket=bucket, Key=key, Body=data, ServerSideEncryption='AES256',
                      ContentType='application/pdf' if extension == '.pdf' else 'application/octet-stream')
        storage, location = 's3', json.dumps({'bucket': bucket, 'key': key})
    else:
        folder = Path(os.environ.get('TENDERGURU_DOCUMENT_DIR', str(Path(os.environ.get('TENDERGURU_DB', '/data/tenderguru.sqlite3')).parent / 'tender-documents')))
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        destination = folder / (digest + extension)
        if not destination.exists():
            with tempfile.NamedTemporaryFile(dir=folder, delete=False) as temporary:
                temporary.write(data)
                name = temporary.name
            os.replace(name, destination)
        storage, location = 'local', str(destination)
    text_state, pages = 'extraction_failed', []
    try:
        pages, text_state = extract(data, extension)
    except Exception as error:
        text_state = 'extraction_failed: ' + type(error).__name__
    identifier = hashlib.sha256((url + '\n' + digest).encode()).hexdigest()
    checked = datetime.now(timezone.utc).isoformat(timespec='seconds')
    with catalog.connect() as db:
        db.execute('INSERT OR REPLACE INTO stored_documents VALUES (?,?,?,?,?,?,?,?,?,?)',
                   (identifier, url, digest, extension, len(data), storage, location, json.dumps(pages), text_state, checked))
        if extension == '.pdf' and any(page.strip() for page in pages):
            db.execute('INSERT OR REPLACE INTO document_text VALUES (?,?,?,?)', (url, digest, json.dumps(pages), checked))
        db.execute('DELETE FROM document_failures WHERE url=?', (url,))
    metadata = {'state': 'text_required' if extension == '.pdf' else 'not_pdf'}
    if extension == '.pdf' and any(page.strip() for page in pages):
        from .pdf_metadata import import_notice
        metadata = import_notice(url, pages)
    return {'id': identifier, 'hash': digest, 'size': len(data), 'text_state': text_state, 'notice': metadata}


def synchronize(url):
    try:
        data, extension, cache = fetch(url)
        if data is None:
            previous = latest(url)
            if not previous:
                raise ValueError('Source returned unchanged but no local document exists')
            return {'id': previous[0], 'hash': previous[1], 'unchanged': True}
        result = store(url, data, extension)
        with catalog.connect() as db:
            db.execute('INSERT OR REPLACE INTO document_http VALUES (?,?,?)', (url, cache.get('etag'), cache.get('modified')))
        return result
    except Exception as error:
        with catalog.connect() as db:
            db.execute('INSERT OR REPLACE INTO document_failures VALUES (?,?,?)',
                       (url, (type(error).__name__ + ': ' + str(error))[:300], datetime.now(timezone.utc).isoformat()))
        raise


def latest(url):
    with catalog.connect() as db:
        return db.execute('SELECT id,hash,extension,size,text_state,checked_at FROM stored_documents WHERE url=? ORDER BY checked_at DESC LIMIT 1', (url,)).fetchone()


def download(identifier):
    with catalog.connect() as db:
        row = db.execute('SELECT storage,location,extension FROM stored_documents WHERE id=?', (identifier,)).fetchone()
    if not row:
        raise FileNotFoundError('Document not found')
    storage, location, extension = row
    if storage == 's3':
        import boto3
        where = json.loads(location)
        return 'redirect', boto3.client('s3').generate_presigned_url('get_object',
            Params={'Bucket': where['bucket'], 'Key': where['key'], 'ResponseContentDisposition': 'attachment; filename="tender' + extension + '"'}, ExpiresIn=300)
    path = Path(location)
    if not path.is_file():
        raise FileNotFoundError('Stored document is unavailable')
    return 'local', path
