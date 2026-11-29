from io import BytesIO
from zipfile import ZipFile

from pipelines.falabr_public import aggregate


def test_public_counts_use_place_of_event_and_keep_only_federal_complaints():
    data = BytesIO()
    header = "município manifestação;uf do município manifestação;tipo manifestação;esfera;município manifestante;outro serviço\n"
    rows = [
        "SERRA;ES;Reclamação;Federal;Vitória;texto que deve ser descartado",
        "SERRA;ES;Reclamação;Estadual;Vitória;",
        "VITÓRIA;ES;Solicitação;Federal;Serra;",
        "Não informado;NI;Reclamação;Federal;Serra;",
    ]
    with ZipFile(data, "w") as archive:
        archive.writestr("Manifestacoes_Ouvidoria_2026.csv", (header + "\n".join(rows)).encode("cp1252"))
    with ZipFile(data) as archive:
        result = aggregate(archive, {"municipalities": [
            {"name": "Serra", "state_abbreviation": "ES", "code": "3205002"},
            {"name": "Vitória", "state_abbreviation": "ES", "code": "3205309"},
        ]})
    assert result == {
        "years": ["2026"],
        "municipalities": {"3205002": {"2026": 1}},
        "quality": {"2026": {"accepted": 1, "unmapped": 1}},
    }
