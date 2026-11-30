"""Pruebas del adaptador HTTP: traducción de peticiones y de errores de dominio.

Usan la app real con adaptadores en memoria y reloj fijo (sin base de datos).
"""

import pytest
from fastapi.testclient import TestClient

from compulab.api.app import crear_app
from compulab.api.composicion import construir_contenedor
from tests.dobles import Escenario, asistente, dia, en, tarifario


@pytest.fixture
def cliente(tmp_path) -> TestClient:
    esc = Escenario()
    esc.con_asistente(asistente("A1", tope=10))
    esc.con_asistente(asistente("E2", tope=10))
    esc.con_turno(en(dia(0), 8, 12), asistente_id="A1")
    esc.con_tarifario(tarifario())
    contenedor = construir_contenedor(esc.fabrica, esc.reloj, tmp_path, esc.directorio)
    return TestClient(crear_app(contenedor, liberar_en_segundo_plano=False))


def como(usuario: str) -> dict[str, str]:
    return {"X-Usuario-Id": usuario}


TURNO = {
    "laboratorio_id": "LAB-1",
    "asistente_id": "A1",
    "dia": dia(1).isoformat(),
    "hora_inicio": "08:00",
    "hora_fin": "10:00",
}


def test_sin_identificarse_responde_401(cliente):
    assert cliente.post("/api/turnos", json=TURNO).status_code == 401


def test_asignar_turno_responde_201_con_el_estado(cliente):
    respuesta = cliente.post("/api/turnos", json=TURNO, headers=como("CL1"))
    assert respuesta.status_code == 201
    assert respuesta.json()["estado"] == "CONFIRMADO"


def test_una_regla_violada_responde_409_con_su_codigo(cliente):
    datos = {**TURNO, "dia": dia(0).isoformat(), "hora_inicio": "11:00", "hora_fin": "13:00"}
    respuesta = cliente.post("/api/turnos", json=datos, headers=como("CL1"))
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "E-TRASLAPE"


def test_sin_permiso_responde_403(cliente):
    respuesta = cliente.post("/api/turnos", json=TURNO, headers=como("CL2"))
    assert respuesta.status_code == 403
    assert respuesta.json()["codigo"] == "E-NO-AUTORIZADO"


def test_dato_invalido_responde_422(cliente):
    datos = {**TURNO, "hora_inicio": "10:00", "hora_fin": "09:00"}
    respuesta = cliente.post("/api/turnos", json=datos, headers=como("CL1"))
    assert respuesta.status_code == 422
    assert respuesta.json()["codigo"] == "E-INTERVALO-INVALIDO"


def test_reservar_y_ver_la_ocupacion(cliente):
    reserva = {
        "maquina_id": "M-LAB-1-1",
        "inicio": f"{dia(0).isoformat()}T09:00",
        "fin": f"{dia(0).isoformat()}T11:00",
    }
    assert cliente.post("/api/reservas", json=reserva, headers=como("E1")).status_code == 201
    ocupacion = cliente.get(
        "/api/laboratorios/LAB-1/ocupacion",
        params={"fecha": dia(0).isoformat()},
        headers=como("E1"),
    ).json()
    maquina = next(m for m in ocupacion["maquinas"] if m["id"] == "M-LAB-1-1")
    assert maquina["reservas"][0]["propia"] is True
    assert len(ocupacion["franjas_abiertas"]) == 1


def test_registrar_llegada_deja_la_reserva_en_uso(tmp_path):
    esc = Escenario()
    esc.con_asistente(asistente("A1", tope=10))
    esc.con_turno(en(dia(0), 8, 12), asistente_id="A1")
    contenedor = construir_contenedor(esc.fabrica, esc.reloj, tmp_path, esc.directorio)
    cliente = TestClient(crear_app(contenedor, liberar_en_segundo_plano=False))
    reserva = {
        "maquina_id": "M-LAB-1-1",
        "inicio": f"{dia(0).isoformat()}T09:00",
        "fin": f"{dia(0).isoformat()}T10:00",
    }
    reserva_id = cliente.post("/api/reservas", json=reserva, headers=como("E1")).json()[
        "reserva_id"
    ]
    esc.reloj.momento = en(dia(0), 9, 10).inicio  # llega justo a la hora

    otro = cliente.post(f"/api/reservas/{reserva_id}/llegada", headers=como("E2"))
    assert otro.status_code == 403
    respuesta = cliente.post(f"/api/reservas/{reserva_id}/llegada", headers=como("E1"))
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "EN_USO"}


def test_cerrar_mes_y_descargar_el_csv(cliente):
    respuesta = cliente.post("/api/cierres", json={"anio": 2026, "mes": 10}, headers=como("SOP"))
    assert respuesta.status_code == 201
    archivo = cliente.get("/api/cierres/2026/10/archivo", headers=como("SOP"))
    assert archivo.status_code == 200
    assert archivo.headers["content-type"].startswith("text/csv")
    assert "becas-2026-10.csv" in archivo.headers["content-disposition"]
    assert archivo.text.startswith("anio,mes,asistente_id")


def test_un_coordinador_de_laboratorio_no_ve_el_horario_de_otro(cliente):
    respuesta = cliente.get(
        "/api/laboratorios/LAB-2/horario", params={"fecha": dia(0).isoformat()}, headers=como("CL1")
    )
    assert respuesta.status_code == 403


def test_soporte_corrige_tope_y_da_de_baja_asistente(cliente):
    tope = cliente.patch("/api/asistentes/A1/tope", json={"nuevo_tope": 14}, headers=como("SOP"))
    assert tope.status_code == 200
    assert tope.json()["tope_horas"] == 14.0

    baja = cliente.post("/api/asistentes/A1/baja", headers=como("SOP"))
    assert baja.status_code == 200
    assert baja.json()["estado"] == "DADO_DE_BAJA"


def test_asistente_renuncia_via_api(cliente):
    respuesta = cliente.post("/api/asistentes/A1/renuncia", headers=como("A1"))
    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "RENUNCIO"


def test_soporte_configura_y_consulta_tarifarios(cliente):
    creado = cliente.post(
        "/api/tarifarios",
        json={
            "vigente_desde": "2025-01-01",
            "vigente_hasta": "2025-12-31",
            "tarifa_a": "3000.00",
            "tarifa_b": "2500.00",
            "porcentaje_recargo": "50.00",
        },
        headers=como("SOP"),
    )
    assert creado.status_code == 201
    lista = cliente.get("/api/tarifarios", headers=como("SOP"))
    assert lista.status_code == 200
    assert any(t["vigente_desde"] == "2025-01-01" for t in lista.json())


def test_flujo_reclutamiento_via_api(cliente):
    conv = cliente.post(
        "/api/convocatorias",
        json={"semestre": "2027-I", "fecha_cierre": "2027-02-01"},
        headers=como("SOP"),
    )
    assert conv.status_code == 201
    conv_id = conv.json()["id"]

    post = cliente.post(
        f"/api/convocatorias/{conv_id}/postulaciones",
        json={
            "laboratorios_ids": ["LAB-1"],
            "bloques": [{"dia": 0, "hora_inicio": "08:00", "hora_fin": "12:00"}],
        },
        headers=como("E1"),
    )
    assert post.status_code == 201
    post_id = post.json()["id"]

    ent = cliente.post(
        f"/api/postulaciones/{post_id}/entrevista",
        json={"resultado": "Aprobada"},
        headers=como("SOP"),
    )
    assert ent.status_code == 200
    assert ent.json()["estado"] == "ENTREVISTADA"

    res = cliente.post(
        f"/api/postulaciones/{post_id}/resolucion",
        json={"admitir": True, "categoria": "A", "tope_horas_semanales": 12},
        headers=como("SOP"),
    )
    assert res.status_code == 200
    assert res.json()["estado"] == "ADMITIDA"


def test_oferta_y_cambio_de_turno_via_api(cliente):
    turno = cliente.post(
        "/api/turnos",
        json={
            "laboratorio_id": "LAB-1",
            "asistente_id": "A1",
            "dia": dia(0).isoformat(),
            "hora_inicio": "15:00",
            "hora_fin": "17:00",
        },
        headers=como("CL1"),
    )
    assert turno.status_code == 201
    turno_id = turno.json()["turno_id"]

    # E2 tiene que trabajar en LAB-1 para tomar la oferta (I-19).
    otro = {**TURNO, "asistente_id": "E2", "dia": dia(2).isoformat()}
    assert cliente.post("/api/turnos", json=otro, headers=como("CL1")).status_code == 201

    oferta = cliente.post(f"/api/turnos/{turno_id}/oferta", headers=como("A1"))
    assert oferta.status_code == 201
    oferta_id = oferta.json()["id"]

    tomada = cliente.post(f"/api/ofertas/{oferta_id}/tomar", headers=como("E2"))
    assert tomada.status_code == 200
    assert tomada.json()["estado"] == "TOMADA"

    aprobada = cliente.post(
        f"/api/ofertas/{oferta_id}/resolucion",
        json={"aprobar": True},
        headers=como("CL1"),
    )
    assert aprobada.status_code == 200
    assert aprobada.json()["estado"] == "APROBADA"

    sin_cubrir = cliente.get(
        "/api/laboratorios/LAB-1/sin-cubrir",
        params={"fecha": dia(0).isoformat()},
        headers=como("CL1"),
    )
    assert sin_cubrir.status_code == 200


def test_maquina_fuera_de_servicio_y_reporte_uso_via_api(cliente):
    estado = cliente.patch(
        "/api/maquinas/M-LAB-1-1/estado",
        json={"en_servicio": False},
        headers=como("CL1"),  # el asistente solo puede mientras está de turno (RF-21)
    )
    assert estado.status_code == 200
    assert estado.json()["estado"] == "FUERA_DE_SERVICIO"

    reporte = cliente.get(
        "/api/laboratorios/LAB-1/reporte-uso",
        params={"fecha": dia(0).isoformat()},
        headers=como("SOP"),
    )
    assert reporte.status_code == 200
    assert reporte.json()["fuera_de_servicio"] >= 1


def test_asistente_fuera_de_turno_recibe_403_al_marcar_maquina(cliente):
    respuesta = cliente.patch(
        "/api/maquinas/M-LAB-1-1/estado", json={"en_servicio": False}, headers=como("A1")
    )
    assert respuesta.status_code == 403
    assert respuesta.json()["codigo"] == "E-NO-AUTORIZADO"
