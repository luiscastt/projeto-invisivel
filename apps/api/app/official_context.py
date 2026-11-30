"""Public official records stay separate from citizen reports, with original scope."""
from fastapi import APIRouter, Request
from .territories import load_file, municipality

router = APIRouter(tags=["Contexto oficial"])


def snapshot(request, name, code):
    value = load_file(request, f"{name}-{code}.json")
    if value is None:
        return {"available": False, "items": [], "total": None, "notes": "Fonte ainda não sincronizada para este município."}
    filename = "municipal-services-manifest.json" if name.endswith("-municipais") else "services-manifest.json"
    manifest = load_file(request, filename, {})
    failed = any(e.get("source") == name and e.get("municipality_code") == code
                 for e in manifest.get("errors", []))
    unconfigured = name == "transparencia" and any(
        job.get("source") == name and job.get("municipality_code") == code
        and job.get("status") == "requires_configuration" for job in manifest.get("jobs", [])
    )
    notes = value.get("notes", "")
    if name == "cnes":
        items = [item for item in value["items"] if item.get("attends_sus") is True]
        value = {**value, "items": items, "total": len(items)}
        notes = "Estabelecimentos ativos que declaram atendimento ambulatorial pelo SUS no CNES. O cadastro indica o vínculo informado, sujeito à oferta de cada unidade."
    elif name == "obras-municipais":
        notes = "Obras publicadas pela prefeitura do município selecionado. A situação acompanha a classificação oficial."
        if code == "3205002":
            notes += " O recorte de planejamento vem dos projetos e licitações de escolas municipais no GeoSerra."
    if failed:
        notes += " Última tentativa falhou. Exibindo a última coleta válida."
    if unconfigured:
        notes += " A última coleta não tinha uma chave configurada. Exibindo a última coleta válida."
    return {**value, "available": True, "stale": failed or unconfigured, "notes": notes}


def school_items(request, code):
    data = load_file(request, "schools-es.json")
    municipal = snapshot(request, "escolas-municipais", code)
    state_available = data is not None and code.startswith("32")
    items = []
    for feature in data.get("features", []) if state_available else []:
        p = feature["properties"]
        if p["municipality_code"] != code:
            continue
        geometry = feature.get("geometry")
        xy = geometry["coordinates"] if geometry else [None, None]
        items.append({"id": str(feature.get("id") or p["inep_id"]), "name": p["name"], "category": "education", "network": "state", "municipality_code": code, "inep_id": p["inep_id"], "latitude": xy[1], "longitude": xy[0], "source_url": p.get("source_url", "https://dados.es.gov.br")})
    state_stale = state_available and any(e.get("source") == "sedu-schools"
        for e in load_file(request, "es-manifest.json", {}).get("errors", []))
    networks = {
        "state": {"total": len(items) if state_available else None,
                  "stale": state_stale, "fetched_at": data.get("fetched_at") if state_available else None},
        "municipal": {"total": municipal["total"], "stale": municipal.get("stale", False),
                      "fetched_at": municipal.get("fetched_at")},
    }
    items.extend(municipal["items"])
    items.sort(key=lambda item: item["name"].casefold())
    available = state_available or municipal["available"]
    return {
        "available": available, "items": items, "total": len(items) if available else None,
        "networks": networks, "stale": state_stale or municipal.get("stale", False),
        "notes": "Escolas da rede estadual e da prefeitura do município selecionado, conforme os cadastros disponíveis.",
    }


def falabr_context(request, code):
    public = load_file(request, "falabr-public.json")
    counts = None
    if public:
        local = public["municipalities"].get(code, {})
        counts = {
            "by_year": {year: local.get(year, 0) for year in public["years"]},
            "source_url": public["source_url"],
            "fetched_at": public["fetched_at"],
            "stale": load_file(request, "refresh-status.json", {}).get("sync_falabr_public") == "failed",
        }
    return {
        "available": False,
        "authentication_required": True,
        "documentation_url": "https://falabr.cgu.gov.br/help",
        "public_dashboard_url": "https://centralpaineis.cgu.gov.br/visualizar/resolveu",
        "public_counts": counts,
        "notes": "Reclamações dirigidas a órgãos da esfera federal, agrupadas pelo município onde os fatos foram declarados no Fala.BR. Fonte mensal da CGU. Registros sem município identificado ficam fora dos totais locais.",
    }


def context(request, code):
    municipality(request, code)
    ombudsman = load_file(request, "ombudsman-es.json")
    omb = {"available": False, "total": None, "by_type": {}, "by_status": {}, "notes": "Sem base estadual sincronizada para este município."}
    if ombudsman and code.startswith("32"):
        omb = {"available": True, "year": ombudsman["year"], "quality": ombudsman.get("quality"), "source_url": ombudsman.get("source_url"), "fetched_at": ombudsman.get("fetched_at"), "notes": ombudsman.get("notes", "Município informado no registro da ouvidoria estadual; não é o local georreferenciado de uma ocorrência."), **ombudsman["municipalities"].get(code, {"total": 0, "by_type": {}, "by_status": {}})}
    sinisa = load_file(request, "sinisa-municipalities.json", {})
    record = sinisa.get(code)
    return {"municipality_code": code, "health": snapshot(request, "cnes", code), "works": snapshot(request, "obras-municipais", code), "funding": snapshot(request, "transparencia", code), "education": school_items(request, code), "sanitation_management": {"available": record is not None, "record": record, "manifest": load_file(request, "sinisa-manifest.json", {}), "notes": "SINISA Gestão Municipal, edição 2024, referência 2023. Declarações municipais de gestão; não representam cobertura por bairro."}, "ombudsman": omb, "falabr": falabr_context(request, code)}


def context_indicators(request, code):
    sinisa = load_file(request, "sinisa-municipalities.json", {}).get(code)
    return sinisa.get("indicators", []) if sinisa else []


@router.get("/territories/{code}/context")
def public_context(code: str, request: Request):
    return context(request, code)


@router.get("/territories/{code}/facilities")
def facilities(code: str, request: Request):
    data = context(request, code)
    features = []
    from .territories import geometry
    from shapely.geometry import shape,Point
    from shapely.ops import unary_union
    from shapely.prepared import prep
    boundary=geometry(request,code)
    prepared=None
    if boundary:
        polygon=unary_union([shape(f['geometry']) for f in boundary['features']]) if boundary.get('type')=='FeatureCollection' else shape(boundary.get('geometry',boundary))
        prepared=prep(polygon.buffer(.002))
    quality={'outside_boundary':0,'missing_coordinates':0,'boundary_check':'official' if prepared else 'not_available'}
    for section, kind in [("health", "health"), ("education", "education"), ("works", "work")]:
        for item in data[section]["items"]:
            lat, lng = item.get("latitude"), item.get("longitude")
            if lat is None or lng is None:
                quality['missing_coordinates']+=1
                continue
            if prepared and not prepared.covers(Point(lng,lat)):
                quality['outside_boundary']+=1
                continue
            features.append({"type": "Feature", "id": kind + "-" + item["id"], "geometry": {"type": "Point", "coordinates": [lng, lat]}, "properties": {"id": item["id"], "name": item["name"], "category": item["category"], "kind": kind, "source_url": item.get("source_url"), "attends_sus": item.get("attends_sus"), "status": item.get("status"), "stage": item.get("stage"), "network": item.get("network")}})
    return {"type": "FeatureCollection", "features": features,"quality":quality}


def augment_sources(request, original):
    result = {s["id"]: dict(s) for s in original}
    result.pop("obrasgov", None)
    root = request.app.state.settings.official_dir
    for prefix, id_, name, org, url, granularity, notes in [
        ("cnes", "cnes", "CNES · atendimento ambulatorial pelo SUS", "Ministério da Saúde", "https://apidadosabertos.saude.gov.br/v1/#/CNES/get_cnes_estabelecimentos", "establishment", "Estabelecimentos ativos que declaram atendimento ambulatorial pelo SUS nos municípios piloto."),
        ("transparencia", "portal-transparencia", "Portal da Transparência · repasses federais", "CGU", "https://api.portaldatransparencia.gov.br/swagger-ui/index.html", "municipality", "Convênios federais com beneficiários nos municípios piloto e filtro de vigência de 2020 a 2030.")]:
        values = [snapshot(request, prefix, p.stem.rsplit("-", 1)[1]) for p in root.glob(f"{prefix}-*.json")]
        if values:
            result[id_] = {"id": id_, "name": name, "organization": org, "url": url, "description": notes, "status": "active", "last_synced": max(v["fetched_at"] for v in values), "reference": "Cadastro consultado na data da coleta", "granularity": granularity, "records": sum(v["total"] for v in values), "notes": notes}
    for code, city in (("3205002", "Serra"), ("3205309", "Vitória")):
        for prefix, title, granularity in (
            ("escolas-municipais", "Escolas municipais", "school"),
            ("obras-municipais", "Obras municipais", "project"),
        ):
            value = snapshot(request, prefix, code)
            if value["available"]:
                id_ = f"{prefix}-{code}"
                result[id_] = {
                    "id": id_, "name": f"{title} · {city}", "organization": f"Prefeitura de {city}",
                    "url": value["source_url"], "description": "Cadastro público municipal.",
                    "status": "active", "last_synced": value["fetched_at"], "stale": value["stale"],
                    "reference": "Cadastro consultado na data da coleta", "granularity": granularity,
                    "records": value["total"], "notes": value["notes"],
                }
    manifest = load_file(request, "sinisa-manifest.json")
    if manifest:
        result["sinisa"] = {"id": "sinisa", "name": "SINISA · Gestão Municipal", "organization": "Ministério das Cidades", "url": manifest["source_url"], "description": "Informações e indicadores de gestão municipal importados da planilha oficial.", "status": "active", "last_synced": manifest.get("imported_at"), "reference": "Edição 2024 · referência 2023", "granularity": "municipality", "records": manifest["record_count"], "notes": "Fonte enviada pelo usuário, validada por código IBGE, cabeçalhos e SHA-256. Células ausentes não são zero."}
    schools = load_file(request, "schools-es.json")
    if schools:
        result["sedu-es"] = {"id": "sedu-es", "name": "Escolas da rede estadual do ES", "organization": "SEDU · Governo do Espírito Santo", "url": "https://dados.es.gov.br/dataset/informacoes-referentes-as-unidades-escolares-da-rede-estadual", "description": "Cadastro oficial compacto com nomes, códigos INEP e coordenadas.", "status": "active", "last_synced": schools.get("fetched_at"), "reference": "Cadastro estadual na data da consulta", "granularity": "establishment", "records": len(schools["features"]), "notes": "Somente rede estadual; não representa todas as escolas nem todos os microdados do Censo Escolar. Coordenadas inválidas são mantidas ausentes."}
    omb = load_file(request, "ombudsman-es.json")
    if omb:
        result["ouvidoria-es"] = {"id": "ouvidoria-es", "name": "Ouvidoria estadual · dados agregados", "organization": "Governo do Espírito Santo", "url": omb["source_url"], "description": "Manifestações de 2025 agregadas por município informado, tipo e situação.", "status": "active", "last_synced": omb.get("fetched_at"), "reference": omb["year"], "granularity": "municipality", "records": omb["quality"]["accepted_rows"], "notes": f"{omb['quality']['unmapped_rows']} registros sem vínculo territorial não foram redistribuídos. Não é a base federal do Fala.BR e não publica protocolos ou textos individuais."}
    complaints = load_file(request, "reported-problems-manifest.json")
    if complaints:
        years = sorted({resource["year"] for resource in complaints["resources"]})
        result["official-complaints-es"] = {
            "id": "official-complaints-es",
            "name": "Reclamações nos dossiês",
            "organization": "SECONT · Governo do Espírito Santo",
            "url": "https://dados.es.gov.br/dataset/manifestacoes-da-ouvidoria",
            "description": "Metadados públicos de reclamações selecionadas sobre serviços coletivos.",
            "status": "active",
            "last_synced": complaints["fetched_at"],
            "stale": load_file(request, "refresh-status.json", {}).get("complaints") == "failed",
            "reference": ", ".join(str(year) for year in years) or None,
            "granularity": "municipality",
            "records": complaints["quality"]["accepted_rows"],
            "notes": "Agrupadas em dossiês por órgão, tema, município informado e ano.",
        }
    if "fala-br" in result:
        result["fala-br"]["notes"] = "Os endpoints operacionais exigem conta webservice autorizada."
    public_falabr = load_file(request, "falabr-public.json")
    if public_falabr:
        result["fala-br-public"] = {
            "id": "fala-br-public",
            "name": "Fala.BR · dados abertos da CGU",
            "organization": "CGU",
            "url": public_falabr["source_url"],
            "description": "Reclamações federais por município onde os fatos foram declarados e por ano.",
            "status": "active",
            "last_synced": public_falabr["fetched_at"],
            "reference": ", ".join(public_falabr["years"]),
            "granularity": "municipality",
            "records": sum(year["accepted"] for year in public_falabr["quality"].values()),
            "notes": "Publicação mensal da CGU. O INVISIVEL preserva somente contagens anuais por município.",
            "stale": load_file(request, "refresh-status.json", {}).get("sync_falabr_public") == "failed",
        }
    mappings=[('services-manifest.json',{'cnes':'cnes','transparencia':'portal-transparencia'}),('es-manifest.json',{'sedu-schools':'sedu-es','ouvidoria-es':'ouvidoria-es'})]
    for manifest_name,ids in mappings:
        for error in load_file(request,manifest_name,{}).get('errors',[]):
            id_=ids.get(error.get('source'))
            if id_ in result:
                result[id_]['stale']=True
                result[id_]['notes']+=' Última tentativa de sincronização falhou; este é o último cache válido.'
    jobs = load_file(request, "services-manifest.json", {}).get("jobs", [])
    if "portal-transparencia" in result and any(
        job.get("source") == "transparencia" and job.get("status") == "requires_configuration" for job in jobs
    ):
        result["portal-transparencia"]["status"] = "requires_configuration"
        result["portal-transparencia"]["stale"] = True
        result["portal-transparencia"]["notes"] += " A última coleta não tinha uma chave configurada."
    return list(result.values())
