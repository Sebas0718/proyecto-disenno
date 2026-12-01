// CU-07 Asignar turno: horario semanal del laboratorio + formulario de asignación.
// El formulario anticipa las reglas (tope, disponibilidad) para prevenir errores,
// pero la decisión final siempre es del servidor (el dominio).
import { api } from "../api.js";
import { botonAccion, campo, conBotonOcupado, encabezado, lista, navegacionSemana, selectorLaboratorio, tarjeta } from "../componentes.js";
import { avisar, confirmar, el, insigniaEstado } from "../dom.js";
import { DIAS, aFecha, fechaCorta, hora, horas, isoFecha, minutosEntre, sumarDias } from "../formatos.js";

const estado = { laboratorio: null, fecha: null };

export async function mostrar(contenedor, { yo, refrescarAvisos }) {
  const hoy = aFecha(yo.ahora);
  estado.fecha ??= isoFecha(hoy);
  const laboratorios = await api.laboratorios();
  const propios = yo.rol === "COORDINADOR_SOPORTE" ? laboratorios : laboratorios.filter((l) => l.id === yo.laboratorio_id);
  if (!propios.some((l) => l.id === estado.laboratorio)) estado.laboratorio = propios[0].id;

  const [horario, asistentes, sinCubrir, ofertas, reporte] = await Promise.all([
    api.horario(estado.laboratorio, estado.fecha),
    api.asistentes(estado.fecha),
    api.sinCubrir(estado.laboratorio, estado.fecha),
    api.ofertas(estado.laboratorio),
    api.reporteUso(estado.laboratorio, estado.fecha),
  ]);
  const lunes = aFecha(horario.lunes);
  const laboratorio = propios.find((l) => l.id === estado.laboratorio);
  const recargar = () => mostrar(contenedor, { yo, refrescarAvisos });

  const selectorLab =
    propios.length > 1
      ? selectorLaboratorio({
          id: "lab", laboratorios: propios, actual: estado.laboratorio, compacto: true,
          alCambiar: (id) => { estado.laboratorio = id; recargar(); },
        })
      : null;

  const esSoporte = yo.rol === "COORDINADOR_SOPORTE";

  contenedor.replaceChildren(
    encabezado(`Horario · ${laboratorio.nombre}`, `${laboratorio.campus} · semana ${horario.semana}`,
      navegacionSemana({ lunes, hoy, alCambiar: (fecha) => { estado.fecha = fecha; recargar(); } }, selectorLab)),
    el("div", { clase: "columnas" },
      tarjeta({ etiqueta: "Turnos de la semana" }, vistaSemana(lunes, horario.turnos, hoy, yo.ahora, recargar, refrescarAvisos)),
      el("div", { clase: "formulario" },
        tarjeta({ etiquetadaPor: "titulo-asignar" },
          formularioAsignar(lunes, hoy, asistentes, async (datos) => {
            const r = await api.asignarTurno({ ...datos, laboratorio_id: estado.laboratorio });
            if (r.requiere_aceptacion) {
              avisar("Turno enviado al asistente", "Quedó pendiente hasta que lo acepte, porque está fuera de su disponibilidad.");
            } else {
              avisar("Turno asignado", "El turno quedó confirmado en el horario.");
            }
            await refrescarAvisos();
            await recargar();
          })),
        panelCambiosPendientes(ofertas, recargar, refrescarAvisos),
        panelSinCubrir(sinCubrir),
        panelReporteUso(reporte),
        esSoporte ? panelAsistentes(asistentes, recargar, refrescarAvisos) : null)),
  );
}

function vistaSemana(lunes, turnos, hoy, ahoraIso, recargar, refrescarAvisos) {
  return el("div", { clase: "semana" },
    DIAS.map((nombre, i) => {
      const fecha = sumarDias(lunes, i);
      const iso = isoFecha(fecha);
      const del_dia = turnos.filter((t) => t.inicio.startsWith(iso));
      return el("div", { clase: `dia ${iso === isoFecha(hoy) ? "dia--hoy" : ""}` },
        el("div", { clase: "dia__titulo" }, `${nombre} ${fecha.getDate()}`),
        del_dia.length
          ? del_dia.map((t) => {
              const cancelable =
                (t.estado === "CONFIRMADO" || t.estado === "PENDIENTE_ACEPTACION") &&
                !t.entrada_real &&
                t.inicio > ahoraIso;
              return el("div", { clase: `turno ${t.estado === "PENDIENTE_ACEPTACION" || t.estado === "SIN_ASIGNAR" ? "turno--pendiente" : ""} ${t.estado === "RECHAZADO" || t.estado === "CANCELADO" ? "turno--rechazado" : ""}` },
                el("strong", {}, `${hora(t.inicio)}–${hora(t.fin)}`),
                t.asistente_nombre, " ",
                t.estado !== "CONFIRMADO" ? insigniaEstado(t.estado) : null,
                cancelable
                  ? el("div", { style: "margin-top:0.25rem" },
                      botonAccion("Cancelar", async () => {
                        const ok = await confirmar(
                          "¿Cancelar este turno?",
                          `Se retirará el turno de ${t.asistente_nombre} (${hora(t.inicio)}–${hora(t.fin)}) y se cancelarán las reservas activas de esa franja.`,
                          "Cancelar turno",
                        );
                        if (!ok) return;
                        const r = await api.cancelarTurno(t.id);
                        avisar("Turno cancelado", `Se cancelaron ${r.reservas_canceladas} reservas asociadas.`);
                        await refrescarAvisos();
                        await recargar();
                      }, { clase: "boton boton--fantasma", style: "min-height:32px; padding:0.2rem 0.5rem; font-size:0.78rem" }))
                  : null);
            })
          : el("span", { clase: "ayuda" }, "Cerrado"));
    }));
}

function cubre(bloques, inicio, fin) {
  // Misma idea que `cubren()` del dominio: bloques seguidos se suman.
  let cursor = inicio;
  for (const b of [...bloques].sort((a, c) => a.hora_inicio.localeCompare(c.hora_inicio))) {
    if (b.hora_fin <= cursor) continue;
    if (b.hora_inicio > cursor) return false;
    cursor = b.hora_fin;
    if (cursor >= fin) return true;
  }
  return cursor >= fin;
}

function formularioAsignar(lunes, hoy, asistentes, alEnviar) {
  const selAsistente = el("select", { id: "asistente", clase: "campo", required: true },
    el("option", { value: "" }, "Elija un asistente…"),
    asistentes.map((a) =>
      el("option", { value: a.id, disabled: !a.activo },
        a.activo ? `${a.nombre} · cat. ${a.categoria} · ${horas(a.horas_asignadas)} de ${horas(a.tope_horas)}` : `${a.nombre} (no activo)`)));
  // Por defecto, el primer día de la semana que todavía no pasó.
  const primerDiaFuturo = DIAS.map((_, i) => isoFecha(sumarDias(lunes, i))).find((iso) => iso >= isoFecha(hoy));
  const selDia = el("select", { id: "dia", clase: "campo", required: true },
    DIAS.map((nombre, i) => {
      const iso = isoFecha(sumarDias(lunes, i));
      return el("option", { value: iso, selected: iso === primerDiaFuturo }, `${nombre} · ${fechaCorta(iso)}`);
    }));
  const inicio = el("input", { id: "inicio", type: "time", clase: "campo", step: "900", value: "08:00", required: true });
  const fin = el("input", { id: "fin", type: "time", clase: "campo", step: "900", value: "12:00", required: true });
  const pistas = el("div", { clase: "formulario", "aria-live": "polite" });
  const boton = el("button", { clase: "boton boton--primario", type: "submit" }, "Asignar turno");

  function actualizarPistas() {
    pistas.replaceChildren();
    const a = asistentes.find((x) => x.id === selAsistente.value);
    if (!a) return;
    const minutos = minutosEntre(inicio.value, fin.value);
    if (minutos <= 0) {
      pistas.append(el("p", { clase: "nota nota--peligro" }, "La hora de fin debe ser posterior a la de inicio."));
      return;
    }
    const total = a.horas_asignadas + minutos / 60;
    const porcentaje = Math.min(100, (total / a.tope_horas) * 100);
    pistas.append(
      el("div", {},
        el("p", { clase: "ayuda" }, `Con este turno: ${horas(total)} de ${horas(a.tope_horas)} esta semana (todos los laboratorios).`),
        el("div", { clase: `medidor ${total > a.tope_horas ? "medidor--lleno" : ""}`, role: "img", "aria-label": `${Math.round(porcentaje)} % del tope` },
          el("span", { style: `width:${porcentaje}%` }))),
    );
    if (total > a.tope_horas) {
      pistas.append(el("p", { clase: "nota nota--peligro" }, "Superaría su tope semanal: el sistema no lo va a permitir."));
    }
    const diaSemana = (aFecha(selDia.value).getDay() + 6) % 7;
    const bloques = a.disponibilidad.filter((b) => b.dia === diaSemana);
    const declarados = bloques.length ? bloques.map((b) => `${b.hora_inicio}–${b.hora_fin}`).join(", ") : "ninguna";
    pistas.append(el("p", { clase: "ayuda" }, `Disponibilidad declarada ese día: ${declarados}.`));
    if (!cubre(bloques, inicio.value, fin.value)) {
      pistas.append(el("p", { clase: "nota nota--aviso" },
        "Fuera de la disponibilidad que declaró: el turno quedará pendiente hasta que el asistente lo acepte."));
    }
  }

  for (const campo of [selAsistente, selDia, inicio, fin]) campo.addEventListener("input", actualizarPistas);

  return el("form", {
      clase: "formulario",
      onsubmit: (evento) => {
        evento.preventDefault();
        conBotonOcupado(boton, () =>
          alEnviar({ asistente_id: selAsistente.value, dia: selDia.value, hora_inicio: inicio.value, hora_fin: fin.value }));
      },
    },
    el("h2", { id: "titulo-asignar" }, "Asignar turno"),
    campo("Asistente", selAsistente),
    campo("Día", selDia),
    el("div", { clase: "fila" }, campo("Inicio", inicio), campo("Fin", fin)),
    pistas,
    el("div", { clase: "acciones" }, boton),
    el("p", { clase: "ayuda" }, "El sistema revisa traslapes en todos los laboratorios y campus, el tope semanal y que el laboratorio no tenga ya un responsable a esa hora."),
  );
}

function panelAsistentes(asistentes, recargar, refrescarAvisos) {
  const activos = asistentes.filter((a) => a.activo);
  return tarjeta({ titulo: "Administrar asistentes" },
    lista(activos, (a) => {
      const tope = el("input", {
        type: "number", clase: "campo", min: "1", max: "168", step: "0.5",
        value: String(a.tope_horas), style: "width:5.5rem", "aria-label": `Tope de ${a.nombre}`,
      });
      return el("li", { clase: "lista__item" },
        el("span", {}, el("strong", {}, a.nombre), el("br"), `Cat. ${a.categoria} · Tope ${horas(a.tope_horas)}`),
        el("span", { clase: "acciones" },
          tope,
          botonAccion("Guardar tope", async () => {
            await api.corregirTope(a.id, tope.value);
            avisar("Tope actualizado", `${a.nombre}: ${horas(tope.value)} por semana.`);
            await recargar();
          }),
          botonAccion("Dar de baja", async () => {
            const ok = await confirmar(
              `¿Dar de baja a ${a.nombre}?`,
              "Sus turnos futuros quedarán sin asignar y se avisará a los coordinadores.",
              "Dar de baja",
            );
            if (!ok) return;
            const r = await api.darDeBaja(a.id);
            avisar("Asistente dado de baja", `Quedaron ${r.turnos_liberados} turnos futuros sin asignar y se cancelaron ${r.reservas_canceladas} reservas de esas franjas.`);
            await refrescarAvisos();
            await recargar();
          }, { clase: "boton boton--peligro" })));
    }, "No hay asistentes activos."));
}

function panelCambiosPendientes(ofertas, recargar, refrescarAvisos) {
  const tomadas = ofertas.filter((o) => o.estado === "TOMADA");
  return tarjeta({ titulo: `Cambios por aprobar (${tomadas.length})` },
    lista(tomadas, (o) =>
      el("li", { clase: "lista__item" },
        el("span", {},
          el("strong", {}, `${fechaCorta(o.inicio_turno)} · ${hora(o.inicio_turno)}`), el("br"),
          `${o.ofrecido_por_nombre} → ${o.candidato_nombre}`),
        el("span", { clase: "acciones" },
          botonAccion("Aprobar", async () => {
            await api.resolverCambio(o.id, true);
            avisar("Cambio aprobado", `Nuevo responsable: ${o.candidato_nombre}.`);
            await refrescarAvisos();
            await recargar();
          }, { clase: "boton boton--primario" }),
          botonAccion("Rechazar", async () => {
            await api.resolverCambio(o.id, false);
            avisar("Cambio rechazado", "El turno permanece con su titular.");
            await refrescarAvisos();
            await recargar();
          }, { clase: "boton boton--peligro" }))),
    "No hay cambios pendientes."));
}

function panelSinCubrir(turnos) {
  return tarjeta({ titulo: `Turnos sin cubrir (${turnos.length})` },
    lista(turnos, (t) =>
      el("li", { clase: "lista__item" },
        el("span", {},
          el("strong", {}, `${fechaCorta(t.inicio)} · ${hora(t.inicio)}–${hora(t.fin)}`), el("br"),
          t.asistente_nombre),
        insigniaEstado(t.estado)),
    "Todos los turnos de esta semana están cubiertos."));
}

function panelReporteUso(reporte) {
  return tarjeta({ titulo: "Uso de máquinas (semana)" },
    el("p", { clase: "ayuda" },
      `Sin fallos: ${reporte.en_servicio} · Estuvieron fuera de servicio: ${reporte.fuera_de_servicio}.`),
    lista(reporte.maquinas, (m) =>
      el("li", { clase: "lista__item" },
        el("span", {}, el("strong", {}, m.codigo), " · ", m.estuvo_fuera_de_servicio ? `Fuera (${horas(m.horas_fuera_de_servicio)})` : "En servicio"),
        el("span", { clase: "ayuda" }, `Res: ${horas(m.horas_reservadas)} · Uso: ${horas(m.horas_usadas)}`)),
    "Sin máquinas."));
}
