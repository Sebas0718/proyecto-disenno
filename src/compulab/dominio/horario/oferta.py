"""Oferta de turno: intercambio entre asistentes (CU-09 a CU-12).

Máquina de estados (docs/09-comportamiento.md):
    PUBLICADA --tomar()---> TOMADA --aprobar()--> APROBADA
                                   --rechazar()-> RECHAZADA
    PUBLICADA --retirar()-> RETIRADA
    PUBLICADA --vencer()--> VENCIDA  (24 h antes del turno)
"""

from __future__ import annotations

from datetime import datetime, timedelta
from enum import StrEnum

from compulab.dominio.comun.errores import (
    DatoInvalido,
    OfertaVencida,
    OfertaYaTomada,
    TransicionInvalida,
)
from compulab.dominio.comun.validacion import de_tipo, texto_requerido

ANTELACION_MINIMA = timedelta(hours=24)


class EstadoOferta(StrEnum):
    PUBLICADA = "PUBLICADA"
    TOMADA = "TOMADA"
    RETIRADA = "RETIRADA"
    VENCIDA = "VENCIDA"
    APROBADA = "APROBADA"
    RECHAZADA = "RECHAZADA"


class OfertaDeTurno:
    def __init__(
        self,
        id: str,
        turno_id: str,
        laboratorio_id: str,
        ofrecido_por: str,
        inicio_turno: datetime,
        estado: EstadoOferta = EstadoOferta.PUBLICADA,
        candidato_id: str | None = None,
    ) -> None:
        self._id = texto_requerido(id, "id")
        self._turno_id = texto_requerido(turno_id, "turno_id")
        self._laboratorio_id = texto_requerido(laboratorio_id, "laboratorio_id")
        self._ofrecido_por = texto_requerido(ofrecido_por, "ofrecido_por")
        if not isinstance(inicio_turno, datetime):
            raise DatoInvalido("inicio_turno debe ser un datetime.")
        self._inicio_turno = inicio_turno
        self._estado = de_tipo(estado, EstadoOferta, "estado")
        if estado in (EstadoOferta.TOMADA, EstadoOferta.APROBADA, EstadoOferta.RECHAZADA):
            cand = texto_requerido(candidato_id, "candidato_id")
            if cand == self._ofrecido_por:
                raise DatoInvalido("El candidato no puede ser quien ofreció el turno.")
            self._candidato_id: str | None = cand
        elif estado in (EstadoOferta.PUBLICADA, EstadoOferta.RETIRADA):
            if candidato_id is not None:
                raise DatoInvalido(f"Una oferta {estado.value} no puede tener candidato.")
            self._candidato_id = None
        else:  # VENCIDA: puede venir de PUBLICADA (sin candidato) o de TOMADA (con candidato)
            if candidato_id is not None:
                cand = texto_requerido(candidato_id, "candidato_id")
                if cand == self._ofrecido_por:
                    raise DatoInvalido("El candidato no puede ser quien ofreció el turno.")
                self._candidato_id = cand
            else:
                self._candidato_id = None

    @property
    def id(self) -> str:
        return self._id

    @property
    def turno_id(self) -> str:
        return self._turno_id

    @property
    def laboratorio_id(self) -> str:
        return self._laboratorio_id

    @property
    def ofrecido_por(self) -> str:
        return self._ofrecido_por

    @property
    def inicio_turno(self) -> datetime:
        return self._inicio_turno

    @property
    def estado(self) -> EstadoOferta:
        return self._estado

    @property
    def candidato_id(self) -> str | None:
        return self._candidato_id

    @property
    def limite_para_tomar(self) -> datetime:
        return self._inicio_turno - ANTELACION_MINIMA

    def tomar(self, candidato_id: str, ahora: datetime) -> None:
        candidato = texto_requerido(candidato_id, "candidato_id")
        if self._estado is EstadoOferta.TOMADA:
            raise OfertaYaTomada("Otro asistente ya tomó esta oferta.")
        if self._estado is not EstadoOferta.PUBLICADA:
            raise TransicionInvalida(f"La oferta no está disponible ({self._estado}).")
        if candidato == self._ofrecido_por:
            raise DatoInvalido("No puede tomar su propia oferta de turno.")
        if ahora >= self.limite_para_tomar:
            raise OfertaVencida("La oferta venció (debe tomarse al menos 24 h antes del turno).")
        self._candidato_id = candidato
        self._estado = EstadoOferta.TOMADA

    def retirar(self, solicitante_id: str) -> None:
        if solicitante_id != self._ofrecido_por:
            raise TransicionInvalida("Solo quien ofreció el turno puede retirar la oferta.")
        if self._estado is not EstadoOferta.PUBLICADA:
            raise TransicionInvalida(
                f"Solo se puede retirar una oferta publicada (está {self._estado})."
            )
        self._estado = EstadoOferta.RETIRADA

    def vencer(self, ahora: datetime) -> bool:
        """Vence PUBLICADA 24 h antes del turno, o TOMADA al iniciar el turno."""
        if self._estado is EstadoOferta.PUBLICADA and ahora >= self.limite_para_tomar:
            self._estado = EstadoOferta.VENCIDA
            return True
        if self._estado is EstadoOferta.TOMADA and ahora >= self._inicio_turno:
            self._estado = EstadoOferta.VENCIDA
            return True
        return False

    def cancelar_por_baja(self) -> None:
        """Retira la oferta cuando quien ofreció el turno renuncia o es dado de baja."""
        if self._estado not in (EstadoOferta.PUBLICADA, EstadoOferta.TOMADA):
            raise TransicionInvalida(f"La oferta ya no está activa ({self._estado}).")
        self._candidato_id = None
        self._estado = EstadoOferta.RETIRADA

    def liberar_candidato(self, ahora: datetime) -> None:
        """El candidato renunció o fue dado de baja antes de aprobarse el cambio."""
        if self._estado is not EstadoOferta.TOMADA:
            raise TransicionInvalida("La oferta no está tomada.")
        self._candidato_id = None
        if ahora < self.limite_para_tomar:
            self._estado = EstadoOferta.PUBLICADA
        else:
            self._estado = EstadoOferta.VENCIDA

    def aprobar(self) -> str:
        if self._estado is not EstadoOferta.TOMADA or self._candidato_id is None:
            raise TransicionInvalida("Solo se puede aprobar una oferta tomada.")
        self._estado = EstadoOferta.APROBADA
        return self._candidato_id

    def rechazar(self) -> None:
        if self._estado is not EstadoOferta.TOMADA:
            raise TransicionInvalida("Solo se puede rechazar una oferta tomada.")
        self._estado = EstadoOferta.RECHAZADA

    def __eq__(self, otro: object) -> bool:
        return isinstance(otro, OfertaDeTurno) and otro._id == self._id

    def __hash__(self) -> int:
        return hash(self._id)
