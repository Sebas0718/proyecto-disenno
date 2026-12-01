"""Tarifario: tarifas por categoría y porcentaje de recargo, con vigencia.

"Las tarifas de cada categoría y el porcentaje del recargo los fija la
Coordinación de Soporte y [...] se los cambian casi cada semestre y casi nunca
con tiempo." Por eso son *datos con fecha de vigencia* y no constantes del
código: cambiarlos es registrar un tarifario nuevo, sin desplegar (ADR-0006).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date, timedelta
from decimal import Decimal

from compulab.dominio.comun.dinero import Dinero
from compulab.dominio.comun.errores import DatoInvalido, SinTarifarioVigente
from compulab.dominio.comun.validacion import de_tipo, texto_requerido
from compulab.dominio.horario.asistente import Categoria

CIEN = Decimal(100)
CENTESIMAS = Decimal("0.01")
MAX_TARIFA = Decimal("9999999999.99")
MAX_RECARGO = Decimal("999.99")


class Tarifario:
    """Invariantes: tarifa positiva para cada categoría, recargo >= 0, vigencia coherente."""

    def __init__(
        self,
        id: str,
        vigente_desde: date,
        vigente_hasta: date | None,
        tarifas_por_hora: Mapping[Categoria, Dinero],
        porcentaje_recargo: Decimal,
    ) -> None:
        self._id = texto_requerido(id, "id")
        de_tipo(vigente_desde, date, "vigente_desde")
        if vigente_hasta is not None:
            de_tipo(vigente_hasta, date, "vigente_hasta")
        if vigente_hasta is not None and vigente_hasta < vigente_desde:
            raise DatoInvalido("La vigencia del tarifario termina antes de empezar.")
        self._desde = vigente_desde
        self._hasta = vigente_hasta
        if not all(isinstance(c, Categoria) for c in tarifas_por_hora):
            raise DatoInvalido("Solo hay tarifas para las categorías de asistente.")
        if not all(isinstance(t, Dinero) for t in tarifas_por_hora.values()):
            raise DatoInvalido("Cada tarifa por hora debe ser un monto de Dinero.")
        faltantes = set(Categoria) - set(tarifas_por_hora)
        if faltantes:
            raise DatoInvalido(f"Falta la tarifa de la categoría {sorted(faltantes)}.")
        if any(t.monto <= 0 or t.monto > MAX_TARIFA for t in tarifas_por_hora.values()):
            raise DatoInvalido(
                "Las tarifas por hora deben ser mayores que cero y menores a 10 000 000 000."
            )
        if any(t.monto != t.monto.quantize(CENTESIMAS) for t in tarifas_por_hora.values()):
            raise DatoInvalido("Las tarifas por hora admiten como máximo dos decimales.")
        self._tarifas = dict(tarifas_por_hora)
        if (
            not isinstance(porcentaje_recargo, Decimal)
            or not porcentaje_recargo.is_finite()
            or porcentaje_recargo < 0
            or porcentaje_recargo > MAX_RECARGO
        ):
            raise DatoInvalido("El porcentaje de recargo debe ser un Decimal entre 0 y 999,99.")
        if porcentaje_recargo != porcentaje_recargo.quantize(CENTESIMAS):
            raise DatoInvalido("El porcentaje de recargo admite como máximo dos decimales.")
        self._porcentaje_recargo = porcentaje_recargo.quantize(CENTESIMAS)

    @property
    def id(self) -> str:
        return self._id

    @property
    def vigente_desde(self) -> date:
        return self._desde

    @property
    def vigente_hasta(self) -> date | None:
        return self._hasta

    @property
    def porcentaje_recargo(self) -> Decimal:
        return self._porcentaje_recargo

    @property
    def factor_de_recargo(self) -> Decimal:
        """Un recargo del 50 % da un factor de 1,5."""
        return 1 + self._porcentaje_recargo / CIEN

    def tarifa_de(self, categoria: Categoria) -> Dinero:
        return self._tarifas[categoria]

    def aplica_en(self, fecha: date) -> bool:
        return self._desde <= fecha and (self._hasta is None or fecha <= self._hasta)

    def se_traslapa_con(self, otro: Tarifario) -> bool:
        fin_propio = self._hasta or date.max
        fin_otro = otro._hasta or date.max
        return self._desde <= fin_otro and otro._desde <= fin_propio

    def cerrar_vigencia(self, ultimo_dia: date) -> None:
        """Le pone fin a una vigencia abierta. Es lo único que cambia de un tarifario."""
        if self._hasta is not None:
            raise DatoInvalido(f"La vigencia del tarifario {self._id} ya tiene fin.")
        if ultimo_dia < self._desde:
            raise DatoInvalido("La vigencia del tarifario terminaría antes de empezar.")
        self._hasta = ultimo_dia


class CatalogoDeTarifas:
    """Todos los tarifarios. Invariante: sus vigencias no se traslapan.

    Así, para cualquier fecha hay como máximo un tarifario que aplica.
    """

    def __init__(self, tarifarios: Iterable[Tarifario]) -> None:
        lista = sorted(tarifarios, key=lambda t: t.vigente_desde)
        for anterior, siguiente in zip(lista, lista[1:], strict=False):
            if anterior.se_traslapa_con(siguiente):
                raise DatoInvalido(
                    f"Los tarifarios {anterior.id} y {siguiente.id} tienen vigencias traslapadas."
                )
        self._tarifarios = tuple(lista)

    def registrar(self, nuevo: Tarifario) -> Tarifario | None:
        """Agrega un tarifario nuevo (CU-20).

        Si el que está vigente no tiene fecha de fin y empezó antes, se cierra el día
        anterior al nuevo: así cambiar las tarifas no obliga a adivinar de antemano
        cuándo terminarán las actuales. Devuelve ese tarifario cerrado (para guardarlo)
        o None. Si el nuevo se traslapa con cualquier otro, no cambia nada.
        """
        abierto = next(
            (
                t
                for t in self._tarifarios
                if t.vigente_hasta is None and t.vigente_desde < nuevo.vigente_desde
            ),
            None,
        )
        for otro in self._tarifarios:
            if otro is not abierto and otro.se_traslapa_con(nuevo):
                raise DatoInvalido(
                    f"El tarifario nuevo se traslapa con {otro.id} "
                    f"(vigente desde el {otro.vigente_desde:%d/%m/%Y})."
                )
        if abierto is not None:
            abierto.cerrar_vigencia(nuevo.vigente_desde - timedelta(days=1))
        self._tarifarios = tuple(sorted([*self._tarifarios, nuevo], key=lambda t: t.vigente_desde))
        return abierto

    def vigente_en(self, fecha: date) -> Tarifario:
        for tarifario in self._tarifarios:
            if tarifario.aplica_en(fecha):
                return tarifario
        raise SinTarifarioVigente(
            f"No hay tarifas registradas para el {fecha:%d/%m/%Y}; la Coordinación de Soporte "
            "debe registrar el tarifario antes de cerrar el mes."
        )
