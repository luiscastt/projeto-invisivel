"""Public municipal registers for the two pilot cities."""

from pathlib import Path
import re

from .connectors import utc_now
from .espirito_santo import _key
from .public_services import PublicAPI, coordinates, number
from .sync import _atomic_json

SERRA = "3205002"
VITORIA = "3205309"
SERRA_SCHOOLS = "https://mapas.serra.es.gov.br/server/rest/services/Hosted/Geobairros/FeatureServer/19"
VITORIA_SCHOOLS = "https://gis.vitoria.es.gov.br/arcgis/rest/services/Opendata/HubGeoweb/MapServer/21"
SERRA_WORKS = "https://portalobras.serra.es.gov.br"
VITORIA_WORKS = "https://gis.vitoria.es.gov.br/arcgis/rest/services/Opendata/ObrasPublicas/MapServer/0"
SERRA_PLANNING = {"em projeto", "obra em licitacao"}


def arcgis(layer, fields, id_field, fetch, where="1=1"):
    url = f"{layer}/query"
    total = fetch(url, params={"where": where, "returnCountOnly": "true", "f": "json"}).get("count")
    if type(total) is not int or total < 0:
        raise ValueError("ArcGIS não confirmou a contagem")
    rows, ids = [], set()
    while len(rows) < total:
        data = fetch(url, params={
            "where": where, "f": "geojson", "outSR": 4326, "outFields": fields,
            "orderByFields": id_field, "resultRecordCount": 1000, "resultOffset": len(rows),
        })
        batch = data.get("features")
        if not batch:
            raise ValueError("Paginação municipal incompleta")
        batch_ids = {item["properties"][id_field] for item in batch}
        if len(batch_ids) != len(batch) or ids.intersection(batch_ids):
            raise ValueError("Identificadores duplicados na paginação")
        ids.update(batch_ids)
        rows.extend(batch)
    if len(rows) != total:
        raise ValueError("A fonte municipal mudou durante a coleta")
    return rows


def _point(feature):
    geometry = feature.get("geometry") or {}
    if geometry.get("type") == "Point":
        lng, lat = geometry["coordinates"][:2]
        return coordinates(lat, lng)
    return None, None


def normalize_school(feature, code):
    fields = feature["properties"]
    if code == SERRA:
        if _key(fields["esfera_administrativa"]) != "municipal" or not _key(fields["cd_situacao"]).startswith("em funcionamento"):
            return None
        name, source, inep = fields["tx_nome_equipamento"], SERRA_SCHOOLS, fields.get("codinep")
    else:
        if _key(fields["natureza"]) != "municipal" or _key(fields["tipo"]) not in {
            "escola de ensino fundamental", "centro de educacao infantil",
        }:
            return None
        name, source, inep = fields["nomeUnidade"], VITORIA_SCHOOLS, None
    if not name:
        raise ValueError("Escola municipal sem nome")
    lat, lng = _point(feature)
    return {
        "id": f"municipal-{feature['id']}", "name": name.strip(), "network": "municipal",
        "municipality_code": code, "category": "education", "latitude": lat, "longitude": lng,
        "inep_id": inep if re.fullmatch(r"\d{8}", str(inep)) else None, "source_url": source,
    }


def normalize_serra_work(row):
    status = row["obSituacaoObraDesc"]
    stage = {"execucao": "in_progress", "concluida": "completed", "em planejamento": "planning"}.get(_key(status))
    if not stage:
        return None
    points = [coordinates(point.get("lat"), point.get("lng")) for point in row.get("localizacao") or []]
    lat, lng = next((point for point in points if point[0] is not None), (None, None))
    return {
        "id": str(row["id"]), "name": row["nome"].strip(), "status": status, "stage": stage,
        "category": "infrastructure", "municipality_code": SERRA, "organization": row.get("secretariaDesc"),
        "latitude": lat, "longitude": lng, "contract_amount": number(row.get("valorContratado")),
        "source_url": f"{SERRA_WORKS}/obObraServico/Detalhes/{row['id']}",
    }


def normalize_vitoria_work(feature):
    row = feature["properties"]
    classification = {1: ("completed", "Concluída"), 2: ("in_progress", "Em execução"), 3: ("planning", "Projetada")}
    if row.get("ativa") != 1 or row.get("situacao") not in classification:
        return None
    stage, status = classification[row["situacao"]]
    lat, lng = _point(feature)
    return {
        "id": str(feature["id"]), "name": row["nome"].strip(), "status": status, "stage": stage,
        "category": "infrastructure", "municipality_code": VITORIA, "organization": row.get("orgaoResponsavel"),
        "latitude": lat, "longitude": lng, "contract_amount": number(row.get("valorTotal")),
        "source_url": f"{VITORIA_WORKS}/query?where=OBJECTID%3D{feature['id']}&outFields=OBJECTID,nome,situacao&f=pjson",
    }


def _serra_school_features(fetch):
    return arcgis(SERRA_SCHOOLS, "objectid,tx_nome_equipamento,esfera_administrativa,cd_situacao,codinep",
                  "objectid", fetch, "esfera_administrativa = 'Municipal'")


def _serra_works(fetch):
    rows, known = [], set()
    total = None
    for page in range(1, 101):
        data = fetch(f"{SERRA_WORKS}/api/obObraServico/ListaResumidaObra", params={
            "pagina": page, "quantidade": 100, "ano": 0, "idobSituacaoObra": 0,
            "idobTipoObraServico": 0, "idobBairro": 0, "idSecretaria": 0,
        })
        if total is not None and total != data["total"]:
            raise ValueError("O Portal de Obras mudou durante a coleta")
        total = data["total"]
        batch = data["itens"]
        batch_ids = {row["id"] for row in batch}
        if len(batch_ids) != len(batch) or known.intersection(batch_ids):
            raise ValueError("Paginação de obras repetida")
        rows.extend(batch)
        known.update(batch_ids)
        if len(rows) == total:
            return rows
        if not batch or len(rows) > total:
            break
    raise ValueError("Paginação de obras da Serra incompleta")


def _serra_school_plans(features):
    for feature in features:
        row = feature["properties"]
        if _key(row["esfera_administrativa"]) == "municipal" and _key(row["cd_situacao"]) in SERRA_PLANNING:
            lat, lng = _point(feature)
            yield {
                "id": f"geoserra-{feature['id']}", "name": row["tx_nome_equipamento"].strip(),
                "status": row["cd_situacao"], "stage": "planning", "category": "education",
                "municipality_code": SERRA, "organization": "Secretaria Municipal de Educação",
                "latitude": lat, "longitude": lng, "source_url": SERRA_SCHOOLS,
            }


def sync_municipal(output, fetch=None):
    output = Path(output)
    live = PublicAPI() if fetch is None else None
    fetch = fetch or live
    manifest = {"errors": [], "jobs": []}
    try:
        for code in (SERRA, VITORIA):
            def schools():
                rows = (_serra_school_features(fetch) if code == SERRA else
                        arcgis(VITORIA_SCHOOLS, "OBJECTID,nomeUnidade,natureza,tipo", "OBJECTID", fetch,
                               "natureza = 'MUNICIPAL' AND tipo IN ('ESCOLA DE ENSINO FUNDAMENTAL','CENTRO DE EDUCAÇÃO INFANTIL')"))
                return [item for row in rows if (item := normalize_school(row, code))]

            def works():
                if code == SERRA:
                    return [item for row in _serra_works(fetch) if (item := normalize_serra_work(row))] + list(
                        _serra_school_plans(_serra_school_features(fetch)),
                    )
                rows = arcgis(VITORIA_WORKS, "OBJECTID,nome,situacao,ativa,orgaoResponsavel,valorTotal",
                              "OBJECTID", fetch, "ativa = 1 AND situacao IN (1, 2, 3)")
                return [item for row in rows if (item := normalize_vitoria_work(row))]

            for kind, collect, source in [
                ("escolas-municipais", schools, SERRA_SCHOOLS if code == SERRA else VITORIA_SCHOOLS),
                ("obras-municipais", works, SERRA_WORKS if code == SERRA else VITORIA_WORKS),
            ]:
                path = output / f"{kind}-{code}.json"
                job = {"source": kind, "municipality_code": code}
                try:
                    items = sorted(collect(), key=lambda item: (_key(item["name"]), item["id"]))
                    if not items:
                        raise ValueError("A fonte municipal não retornou itens válidos")
                    _atomic_json(output, path.name, {
                        "municipality_code": code, "items": items, "total": len(items),
                        "fetched_at": utc_now(), "source_url": source,
                    })
                    manifest["jobs"].append(job)
                except Exception as exc:
                    manifest["errors"].append({**job, "error_type": type(exc).__name__, "cache_preserved": path.exists()})
    finally:
        if live:
            live.client.close()
    _atomic_json(output, "municipal-services-manifest.json", manifest)
    return manifest
