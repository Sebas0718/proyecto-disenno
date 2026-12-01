"""Aviso persistente dirigido a una persona del sistema."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from compulab.dominio.comun.errores import DatoInvalido
from compulab.dominio.comun.validacion import texto_requerido


@dataclass(frozen=True, slots=True)
class Aviso:
    destinatario_id: str
    asunto: str
    mensaje: str
    creado_en: datetime

    def __post_init__(self) -> None:
        texto_requerido(self.destinatario_id, "destinatario_id")
        texto_requerido(self.asunto, "asunto")
        texto_requerido(self.mensaje, "mensaje")
        if not isinstance(self.creado_en, datetime):
            raise DatoInvalido("creado_en debe ser un datetime.")
