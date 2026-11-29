"""Publish municipal counts from the CGU's public monthly archive."""
import csv
import io
import re
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryFile
from zipfile import ZipFile

import httpx

from .connectors import utc_now
from .reported_problems import _key
from .sync import _atomic_json, _read_json

SOURCE = "https://www.gov.br/cgu/pt-br/acesso-a-informacao/dados-abertos/arquivos/ouvidoria"
ARCHIVE = "https://dadosabertos-download.cgu.gov.br/e-Ouv/manifestacoes-ouvidoria.zip"
SNAPSHOT = "falabr-public.json"
CSV_NAME = re.compile(r"Manifestacoes_Ouvidoria_(20\d{2})\.csv")
MAX_ARCHIVE_BYTES = 1024 ** 3


def aggregate(archive, catalog):
    codes = {
        (_key(row["name"]), row["state_abbreviation"]): row["code"]
        for row in catalog["municipalities"]
    }
    members = [
        (match[1], member) for member in archive.infolist()
        if (match := CSV_NAME.fullmatch(member.filename))
    ]
    annual = sorted(members, key=lambda item: item[0])[-2:]
    if not annual or len({year for year, _ in annual}) != len(annual):
        raise ValueError("Edições anuais da CGU ausentes ou duplicadas")

    counts = defaultdict(Counter)
    quality = {}
    for year, member in annual:
        if member.file_size > MAX_ARCHIVE_BYTES:
            raise ValueError("Arquivo anual da CGU acima do limite")
        accepted = unmapped = 0
        with archive.open(member) as raw:
            reader = csv.reader(io.TextIOWrapper(raw, encoding="cp1252", errors="replace", newline=""), delimiter=";")
            header = [_key(name) for name in next(reader)]
            city, uf, kind, sphere = (
                header.index(name) for name in (
                    "municipio manifestacao", "uf do municipio manifestacao", "tipo manifestacao", "esfera",
                )
            )
            for row in reader:
                if not row:
                    continue
                if len(row) != len(header):
                    raise ValueError("Linha incompatível com o dicionário da CGU")
                if row[sphere] != "Federal" or _key(row[kind]) != "reclamacao":
                    continue
                code = codes.get((_key(row[city]), row[uf].strip().upper()))
                if code:
                    counts[code][year] += 1
                    accepted += 1
                else:
                    unmapped += 1
        if accepted == 0:
            raise ValueError("Edição da CGU sem reclamações federais vinculadas a municípios")
        quality[year] = {"accepted": accepted, "unmapped": unmapped}
    return {"years": [year for year, _ in annual], "municipalities": dict(sorted(counts.items())), "quality": quality}


def sync_falabr_public(output):
    output = Path(output)
    previous = _read_json(output, SNAPSHOT, {})
    headers = {"If-None-Match": previous["source_etag"]} if previous.get("source_etag") else {}
    with httpx.Client(timeout=90, follow_redirects=False) as client, TemporaryFile() as download:
        with client.stream("GET", ARCHIVE, headers=headers) as response:
            if response.status_code == 304:
                return previous
            response.raise_for_status()
            size = int(response.headers.get("Content-Length", 0))
            if size > MAX_ARCHIVE_BYTES:
                raise ValueError("Arquivo CGU acima do limite de download")
            if headers and response.headers.get("ETag") == previous.get("source_etag"):
                return previous
            for chunk in response.iter_bytes(1024 * 1024):
                if download.tell() + len(chunk) > MAX_ARCHIVE_BYTES:
                    raise ValueError("Arquivo CGU acima do limite de download")
                download.write(chunk)
            metadata = {
                "source_etag": response.headers.get("ETag"),
                "source_modified_at": response.headers.get("Last-Modified"),
            }
        with ZipFile(download) as archive:
            result = aggregate(archive, _read_json(output, "catalog.json", {}))
    snapshot = {**result, **metadata, "source_url": SOURCE, "fetched_at": utc_now()}
    _atomic_json(output, SNAPSHOT, snapshot)
    return snapshot
