from pipelines.municipal_services import normalize_school, normalize_serra_work, normalize_vitoria_work


def test_school_uses_the_selected_municipal_network_and_operating_status():
    serra = {"id": 4, "properties": {
        "esfera_administrativa": "Municipal", "cd_situacao": "Em funcionamento (alugada)",
        "tx_nome_equipamento": "Escola da Serra", "codinep": "32000001",
    }}
    result = normalize_school(serra, "3205002")
    assert result["network"] == "municipal"
    assert result["inep_id"] == "32000001"
    serra["properties"]["cd_situacao"] = "Em projeto"
    assert normalize_school(serra, "3205002") is None
    vitoria = {"id": 5, "properties": {
        "natureza": "ESTADUAL", "tipo": "ESCOLA DE ENSINO FUNDAMENTAL", "nomeUnidade": "Estadual em Vitória",
    }}
    assert normalize_school(vitoria, "3205309") is None


def test_municipal_works_classify_only_documented_statuses():
    work = {"id": 9, "nome": "Pavimentação", "obSituacaoObraDesc": "Execução", "valorContratado": 90}
    result = normalize_serra_work(work)
    assert result["stage"] == "in_progress"
    assert result["status"] == "Execução"
    assert result["contract_amount"] == 90
    assert normalize_serra_work({**work, "obSituacaoObraDesc": "Paralisada"}) is None
    vitoria = {"id": 5, "properties": {"nome": "Escola projetada", "situacao": 3, "ativa": 1}}
    assert normalize_vitoria_work(vitoria)["stage"] == "planning"
