from datetime import datetime
from zoneinfo import ZoneInfo

from forti_report.services.consolidated import HarvestItemRef, _series_summary, _text, select_for_cycle
from forti_report.services.consolidated import ChartTable
from forti_report.services.cycle_schedule import closed_through, completed_week, cycles_due

TZ = ZoneInfo("America/Sao_Paulo")


def _item(prefix: str, period: str, path: str, cycle: str = "") -> HarvestItemRef:
    return HarvestItemRef(
        cycle=cycle or ("diario" if prefix.startswith("RELAT") else ""),
        prefix=prefix,
        device="FW_MATRIZ_01",
        period_end=datetime.strptime(period, "%Y-%m-%d").date(),
        path=path,
        name=path,
    )


def test_segunda_dia_primeiro_gera_os_tres():
    when = datetime(2026, 6, 1, 6, 0, tzinfo=TZ)
    assert when.weekday() == 0
    assert cycles_due(when) == ("diario", "semanal", "mensal")


def test_terca_gera_so_o_diario():
    when = datetime(2026, 10, 13, 6, 0, tzinfo=TZ)
    assert cycles_due(when) == ("diario",)


def test_dia_primeiro_numa_quarta_gera_diario_e_mensal():
    when = datetime(2026, 7, 1, 6, 5, tzinfo=TZ)
    assert when.weekday() == 2
    assert cycles_due(when) == ("diario", "mensal")


def test_antes_das_seis_nao_dispara():
    when = datetime(2026, 10, 12, 5, 59, tzinfo=TZ)
    assert cycles_due(when) == ()


def test_diario_das_seis_usa_o_arquivo_do_dia_anterior():
    when = datetime(2026, 10, 14, 6, 0, tzinfo=TZ)
    assert closed_through(when).isoformat() == "2026-10-13"
    items = [
        _item("RELATÓRIO DIÁRIO DE CONFIGURAÇÕES", "2026-10-12", "antigo.json", "diario"),
        _item("RELATÓRIO DIÁRIO DE CONFIGURAÇÕES", "2026-10-13", "ontem.json", "diario"),
        _item("RELATÓRIO DIÁRIO DE CONFIGURAÇÕES", "2026-10-14", "hoje.json", "diario"),
    ]
    chosen, _dailies = select_for_cycle(items, "diario", when)
    assert chosen[0][1].path == "ontem.json"


def test_colheita_baixa_so_o_periodo_atual():
    from datetime import datetime

    from forti_report.services.harvest import reports_for_generation

    when = datetime(2026, 12, 9, 17, 0, tzinfo=TZ)
    reports = [
        {"tid": "antigo", "name": "MENSAL-RELATÓRIO DE ENDPOINT-fw-a", "title": "MENSAL-RELATÓRIO DE ENDPOINT", "period-end": "2026/11/07 23:59"},
        {"tid": "cas", "name": "MENSAL-RELATÓRIO DE ENDPOINT-fw-cas", "title": "MENSAL-RELATÓRIO DE ENDPOINT", "period-end": "2026/12/07 23:59"},
        {"tid": "grs", "name": "MENSAL-RELATÓRIO DE ENDPOINT-fw-grs", "title": "MENSAL-RELATÓRIO DE ENDPOINT", "period-end": "2026/12/07 23:59"},
        {"tid": "diario", "name": "RELATÓRIO DIÁRIO DE CONFIGURAÇÕES-x", "title": "RELATÓRIO DIÁRIO DE CONFIGURAÇÕES", "period-end": "2026/12/08 23:59"},
    ]
    picked = reports_for_generation(reports, ("mensal",), when)
    assert {item["tid"] for item in picked} == {"cas", "grs"}


def test_diario_e_semanal_guardam_todos_os_dispositivos_do_periodo():
    from forti_report.services.consolidated import _dailies_in_window

    when = datetime(2026, 12, 10, 10, 0, tzinfo=TZ)
    diario = [
        HarvestItemRef("diario", "RELATÓRIO DIÁRIO DE CONFIGURAÇÕES", "fw-cas-cruz-azul-colegio", datetime.strptime("2026-12-09", "%Y-%m-%d").date(), "cas.json", "cas.json"),
        HarvestItemRef("diario", "RELATÓRIO DIÁRIO DE CONFIGURAÇÕES", "fw-grs-cruz-azul-guarulhos", datetime.strptime("2026-12-09", "%Y-%m-%d").date(), "grs.json", "grs.json"),
        HarvestItemRef("diario", "RELATÓRIO DIÁRIO DE CONFIGURAÇÕES", "hafw-spo-cruz-azul-matriz", datetime.strptime("2026-12-08", "%Y-%m-%d").date(), "ontem.json", "ontem.json"),
    ]
    semanal = [
        HarvestItemRef("semanal", "SEMANAL-RELATÓRIO DE ENDPOINT", "fw-cas-cruz-azul-colegio", datetime.strptime("2026-12-03", "%Y-%m-%d").date(), "e1.json", "e1.json"),
        HarvestItemRef("semanal", "SEMANAL-RELATÓRIO DE ENDPOINT", "fw-grs-cruz-azul-guarulhos", datetime.strptime("2026-12-03", "%Y-%m-%d").date(), "e2.json", "e2.json"),
        HarvestItemRef("semanal", "SEMANAL-RELATÓRIO DE ENDPOINT", "fw-cas-cruz-azul-colegio", datetime.strptime("2026-11-26", "%Y-%m-%d").date(), "velho.json", "velho.json"),
    ]
    chosen, _dailies = select_for_cycle(diario + semanal, "diario", when)
    daily_files = [item for _layout, item in chosen if item]
    assert [item.device for item in daily_files] == [
        "fw-cas-cruz-azul-colegio",
        "fw-grs-cruz-azul-guarulhos",
    ]
    chosen, _dailies = select_for_cycle(diario + semanal, "semanal", when)
    endpoint = [item.device for layout, item in chosen if item and "ENDPOINT" in layout.prefix]
    assert endpoint == ["fw-cas-cruz-azul-colegio", "fw-grs-cruz-azul-guarulhos"]
    kept = _dailies_in_window(diario, None, None)
    assert [item.path for item in kept] == ["ontem.json", "cas.json", "grs.json"]


def test_mesmo_periodo_entra_com_todos_os_dispositivos():
    when = datetime(2026, 12, 9, 10, 0, tzinfo=TZ)
    antigo = HarvestItemRef(
        cycle="mensal",
        prefix="MENSAL-RELATÓRIO DE ENDPOINT",
        device="fw-cas-cruz-azul-colegio",
        period_end=datetime.strptime("2026-11-07", "%Y-%m-%d").date(),
        path="antigo.json",
        name="antigo.json",
    )
    campinas = HarvestItemRef(
        cycle="mensal",
        prefix="MENSAL-RELATÓRIO DE ENDPOINT",
        device="fw-cas-cruz-azul-colegio",
        period_end=datetime.strptime("2026-12-07", "%Y-%m-%d").date(),
        path="campinas.json",
        name="campinas.json",
    )
    guarulhos = HarvestItemRef(
        cycle="mensal",
        prefix="MENSAL-RELATÓRIO DE ENDPOINT",
        device="fw-grs-cruz-azul-guarulhos",
        period_end=datetime.strptime("2026-12-07", "%Y-%m-%d").date(),
        path="guarulhos.json",
        name="guarulhos.json",
    )
    chosen, _dailies = select_for_cycle([campinas, guarulhos, antigo], "mensal", when)
    endpoint = [item for layout, item in chosen if item and layout.prefix == "MENSAL-RELATÓRIO DE ENDPOINT"]
    assert [item.device for item in endpoint] == [
        "fw-cas-cruz-azul-colegio",
        "fw-grs-cruz-azul-guarulhos",
    ]


def test_semana_encerra_no_domingo_anterior():
    monday = datetime(2026, 10, 12, 6, 0, tzinfo=TZ)
    assert completed_week(monday) == (
        datetime(2026, 10, 5).date(),
        datetime(2026, 10, 11).date(),
    )
    items = [
        _item("SEMANAL- RELATÓRIO TRÁFEGO WAN", "2026-10-08", "wan.json", "semanal"),
        _item("RELATÓRIO DIÁRIO DE CONFIGURAÇÕES", "2026-10-08", "d1.json", "diario"),
        _item("RELATÓRIO DIÁRIO DE CONFIGURAÇÕES", "2026-10-12", "fora.json", "diario"),
    ]
    chosen, dailies = select_for_cycle(items, "semanal", monday)
    wan = next(item for layout, item in chosen if "WAN" in layout.prefix)
    assert wan.path == "wan.json"
    assert [item.path for item in dailies] == ["d1.json"]


def test_pizza_e_linha_seguem_o_tipo_do_fortianalyzer():
    from forti_report.charts.faz_layout import figure_for_chart

    pie = figure_for_chart(
        ChartTable(
            title="Top usuários",
            kind="pie",
            headers=["Usuário", "Requisições", "% do total"],
            rows=[["ana", "10", "40"], ["bia", "15", "60"]],
            total_rows=2,
        )
    )
    line = figure_for_chart(
        ChartTable(
            title="CPU",
            kind="line",
            headers=["", "Equipamento"],
            rows=[["1790910000", "1"], ["1791000000", "9"], ["1791543600", "3"]],
            total_rows=3,
        )
    )
    assert pie is not None and pie.data[0].type == "pie"
    assert line is not None and line.data[0].type == "scatter"
    assert list(line.data[0].y) == [1.0, 9.0, 3.0]


def test_colunas_sem_nome_conservam_o_rotulo_da_fatia():
    from forti_report.charts.faz_layout import figure_for_chart
    from forti_report.services.consolidated import _rows_of

    headers, rows = _rows_of(
        [
            {
                "cols": [
                    {"value": "Unidentified"},
                    {"value": "128 "},
                    {"name": "% do Total", "value": "94.81 "},
                ]
            },
            {
                "cols": [
                    {"value": "Identified"},
                    {"value": "7 "},
                    {"name": "% do Total", "value": "5.19 "},
                ]
            },
        ]
    )
    assert headers[0] == ""
    assert rows[0][0] == "Unidentified"
    pie = figure_for_chart(ChartTable("Ativo por Identificação", "pie", headers, rows, len(rows)))
    assert list(pie.data[0].labels)[0].startswith("Unidentified")
    assert list(pie.data[0].labels)[1].startswith("Identified")


def test_tempo_de_navegacao_nao_some_e_coluna_faltando_nao_desloca():
    from forti_report.services.consolidated import _rows_of

    headers, rows = _rows_of(
        [
            {
                "cols": [
                    {"name": "Sites", "value": "outlook.office.com"},
                    {"name": "Category", "value": "Information Technology"},
                    {
                        "name": "Browsing Time (hh:mm:ss)",
                        "merged-cols": [
                            {"name": "Browsing Time (hh:mm:ss)", "value": "59:06:06"},
                            {"name": "Browsing Time (hh:mm:ss)", "value": "212766.000000"},
                        ],
                    },
                    {"name": "Browsing Time (hh:mm:ss)", "value": "59:06:06"},
                ]
            }
        ]
    )
    assert rows[0] == ["outlook.office.com", "Information Technology", "59:06:06"]
    assert headers == ["Site", "Categoria", "Tempo de navegação"]
    headers2, rows2 = _rows_of(
        [
            {
                "cols": [
                    {"name": "Usuário", "value": "ana"},
                    {"name": "Site Phishing", "value": "https://a"},
                    {"name": "Total", "value": "28"},
                ]
            },
            {
                "cols": [
                    {"name": "Site Phishing", "value": "https://b"},
                    {"name": "Total", "value": "9"},
                ]
            },
        ]
    )
    assert rows2[1] == ["", "https://b", "9"]
    assert headers2[0] == "Usuário"


def test_anel_agrupa_categoria_e_gigabyte_entra_na_medida():
    from forti_report.charts.faz_layout import _measure, figure_for_chart

    assert _measure("52.14 GB") == 52.14 * 1_000_000_000
    assert _measure("1,438,861") == 1438861
    ring = figure_for_chart(
        ChartTable(
            title="Categorias",
            kind="bubble-ring",
            headers=["Categoria", "Usuário", "% do subtotal"],
            rows=[
                ["ALLOW_ALL", "ana", "0.35%"],
                ["ALLOW_ALL", "bia", "0.26%"],
                ["Business", "ana", "0.10%"],
            ],
            total_rows=3,
        )
    )
    assert ring.data[0].labels[0].startswith("ALLOW_ALL — ana")
    assert any(label.startswith("Business") for label in ring.data[0].labels)


def test_cabecalho_curto_em_base64_vira_usuario():
    assert _text("VXN1w6FyaW8=") == "Usuário"


def test_serie_longa_resume_minimo_maximo_e_ultimo():
    table = ChartTable(
        title="CPU",
        kind="line",
        headers=["", "MATRIZ"],
        rows=[["1790910000", "1"], ["1791000000", "9"], ["1791543600", "3"]],
        total_rows=3,
    )
    summary = _series_summary(table)
    assert summary == [["MATRIZ", "1", "9", "3"]]


def test_pdf_consolidado_abre_com_capa_e_fecha_com_rodape(tmp_path):
    import pypdfium2 as pdfium

    from forti_report.config import get_settings
    from forti_report.data.harvest_catalog import layouts_for
    from forti_report.services.consolidated import _write_pdf

    settings = get_settings().model_copy(
        update={
            "output_dir": tmp_path,
            "client_display_name": "Cliente Exemplo",
            "faz_adom": "root",
        }
    )
    path = tmp_path / "diario.pdf"
    when = datetime(2026, 10, 13, 16, 30, tzinfo=TZ)
    _write_pdf(path, settings, "semanal", when, [(layout, None) for layout in layouts_for("semanal")], [])
    doc = pdfium.PdfDocument(str(path))
    cover = doc[0].get_textpage().get_text_bounded()
    body = doc[1].get_textpage().get_text_bounded()
    assert "RELATÓRIO SEMANAL" in cover
    assert "Cliente Exemplo" in cover
    assert "05/10/2026 a 11/10/2026" in cover
    assert "Sumário" in body
    assert "RELATORIO SEMANAL" in body
    assert "SEMANAL-RELATÓRIO DE ENDPOINT" in body
    assert f"Página 2 de {len(doc)}" in body
    assert len(doc) > 2


def test_capa_usa_o_intervalo_real_dos_arquivos():
    from datetime import date

    from forti_report.services.consolidated import _period_label

    when = datetime(2026, 10, 13, 16, 30, tzinfo=TZ)
    assert _period_label("semanal", when, (date(2026, 10, 2), date(2026, 10, 9))) == "02/10/2026 a 09/10/2026"
    assert _period_label("diario", when, (date(2026, 10, 13), date(2026, 10, 13))) == "13/10/2026"


def test_linha_corta_dias_zerados_e_pizza_guarda_dez_fatias():
    from forti_report.charts.faz_layout import _top_slices, figure_for_chart

    labels, values = _top_slices([f"n{i}" for i in range(12)], [float(i + 1) for i in range(12)])
    assert labels[-1] == "Outros"
    assert len(labels) == 11
    line = figure_for_chart(
        ChartTable(
            title="Banda",
            kind="line",
            headers=["", "Bytes"],
            rows=[
                ["1790910000", "0"],
                ["1791000000", "0"],
                ["1791100000", "2000000000"],
                ["1791200000", "4000000000"],
            ],
            total_rows=4,
        )
    )
    assert list(line.data[0].y) == [2.0, 4.0]
    assert line.layout.yaxis.title.text == "GB"


def test_cada_relatorio_respeita_o_proprio_horario():
    from forti_report.services.cycle_schedule import CycleClock, next_slot

    clocks = {
        "diario": CycleClock(hour=6, minute=0),
        "semanal": CycleClock(hour=7, minute=30, weekday=0),
        "mensal": CycleClock(hour=8, minute=0, day=1),
    }
    monday = datetime(2026, 6, 1, 6, 0, tzinfo=TZ)
    assert monday.weekday() == 0
    assert cycles_due(monday, clocks) == ("diario",)
    assert cycles_due(monday.replace(hour=7, minute=30), clocks) == ("diario", "semanal")
    assert cycles_due(monday.replace(hour=8), clocks) == ("diario", "semanal", "mensal")
    tuesday = datetime(2026, 10, 13, 8, 0, tzinfo=TZ)
    assert cycles_due(tuesday, clocks) == ("diario",)
    assert next_slot(datetime(2026, 10, 13, 10, 0, tzinfo=TZ), clocks) == datetime(2026, 10, 14, 6, 0, tzinfo=TZ)


def test_relatorio_desligado_nao_entra_na_leva():
    from forti_report.services.cycle_schedule import CycleClock

    clocks = {
        "diario": CycleClock(hour=6, minute=0),
        "semanal": CycleClock(enabled=False, hour=6, minute=0, weekday=0),
        "mensal": CycleClock(hour=6, minute=0, day=1),
    }
    when = datetime(2026, 6, 1, 6, 0, tzinfo=TZ)
    assert cycles_due(when, clocks) == ("diario", "mensal")


def test_cliente_antigo_ganha_um_horario_por_pdf():
    from forti_report.clients.models import ClientConfig, ScheduleClientConfig
    from forti_report.services.automation_settings import update_client_automation

    schedule = ScheduleClientConfig.model_validate({"enabled": False, "day": 5, "hour": 8, "minute": 15})
    assert schedule.diario.hour == 8
    assert schedule.diario.minute == 15
    assert schedule.semanal.weekday == 0
    assert schedule.mensal.day == 1
    assert schedule.mensal.hour == 8

    client = ClientConfig(slug="ol", display_name="Ol", schedule=schedule)
    updated = update_client_automation(
        client,
        {
            "mensal_schedule_enabled": True,
            "schedules": {
                "diario": {"enabled": True, "hour": 6, "minute": 0},
                "semanal": {"enabled": True, "weekday": 2, "hour": 7, "minute": 10},
                "mensal": {"enabled": False, "day": 3, "hour": 9, "minute": 0},
            },
            "smtp_to": "cliente@empresa.com",
        },
    )
    assert updated.schedule.enabled is True
    assert updated.schedule.semanal.weekday == 2
    assert updated.schedule.semanal.hour == 7
    assert updated.schedule.mensal.enabled is False
    assert updated.schedule.mensal.day == 3
    assert updated.schedule.hour == 6
    assert updated.email.smtp_to == "cliente@empresa.com"

