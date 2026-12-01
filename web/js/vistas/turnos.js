// CU-08 Responder turno pendiente: pensado para el celular (botones grandes, una columna).
import { api } from "../api.js";
import { botonAccion, encabezado, lista } from "../componentes.js";
import { avisar, confirmar, el, insigniaEstado } from "../dom.js";
import { fechaCorta, hora } from "../formatos.js";

export async function mostrar(contenedor, contexto) {
  const [turnos, labs] = await Promise.all([api.misTurnos(), api.laboratorios()]);
  const ofertasPorLab = await Promise.all(labs.map((l) => api.ofertas(l.id)));
  const ofertas = ofertasPorLab.flat();
  const pendientes = turnos.filter((t) => t.estado === "PENDIENTE_ACEPTACION");
  const proximos = turnos.filter((t) => t.estado === "CONFIRMADO");
  // Hora del servidor (ADR-0009). La entrada y la salida solo se marcan el día del turno,
  // y un turno que ya empezó no se puede ofrecer: no se muestran botones que fallarían.
  const ahora = contexto.yo.ahora;
  const esHoy = (t) => t.inicio.slice(0, 10) === ahora.slice(0, 10);
  const recargar = () => mostrar(contenedor, contexto);

  async function responder(turno, acepta) {
    if (!acepta) {
      const ok = await confirmar(
        "¿Rechazar el turno?",
        `Se avisará a quien lo asignó para que busque a otra persona (${fechaCorta(turno.inicio)}, ${hora(turno.inicio)}–${hora(turno.fin)}).`,
        "Rechazar turno",
      );
      if (!ok) return;
    }
    await api.responderTurno(turno.id, acepta);
    avisar(acepta ? "Turno aceptado" : "Turno rechazado", acepta ? "Ya aparece en sus próximos turnos." : "Se avisó al coordinador.");
    await recargar();
  }

  const fila = (t, acciones) =>
    el("li", { clase: "tarjeta lista__item" },
      el("div", {},
        el("strong", {}, `${fechaCorta(t.inicio)} · ${hora(t.inicio)}–${hora(t.fin)}`), el("br"),
        `${t.laboratorio_id} · ${t.horas} h `, insigniaEstado(t.estado)),
      acciones);

  async function renunciar() {
    const ok = await confirmar(
      "¿Renunciar como asistente?",
      "Sus turnos futuros quedarán sin asignar y se avisará a los coordinadores. Esta acción no se puede deshacer.",
      "Renunciar",
    );
    if (!ok) return;
    const r = await api.renunciar(contexto.yo.id);
    avisar("Renuncia registrada", `Quedaron ${r.turnos_liberados} turnos futuros sin asignar y se cancelaron ${r.reservas_canceladas} reservas de esas franjas.`);
    await contexto.refrescarAvisos();
    await recargar();
  }

  contenedor.replaceChildren(
    encabezado("Mis turnos", "Próximas cuatro semanas"),
    el("section", { "aria-labelledby": "t-pendientes" },
      el("h2", { id: "t-pendientes" }, `Esperan su respuesta (${pendientes.length})`),
      lista(pendientes, (t) =>
        fila(t, el("div", { clase: "acciones" },
          botonAccion("Aceptar", () => responder(t, true), { clase: "boton boton--primario" }),
          botonAccion("Rechazar", () => responder(t, false), { clase: "boton boton--peligro" }))),
      "No tiene turnos pendientes."),
      el("p", { clase: "ayuda" }, "Un turno queda pendiente cuando se le asigna fuera de la disponibilidad que declaró al postularse.")),
    el("section", { "aria-labelledby": "t-proximos", style: "margin-top:1.5rem" },
      el("h2", { id: "t-proximos" }, "Próximos turnos confirmados"),
      lista(proximos, (t) =>
        fila(t, el("div", { clase: "acciones" },
          !esHoy(t) ? null
          : !t.entrada_real
            ? botonAccion("Marcar entrada", async () => {
                await api.marcarEntrada(t.id);
                avisar("Entrada marcada", `${t.laboratorio_id} · ${hora(t.inicio)}–${hora(t.fin)}`);
                await recargar();
              }, { clase: "boton boton--primario" })
            : botonAccion("Marcar salida", async () => {
                const r = await api.marcarSalida(t.id);
                avisar("Salida marcada", `Asistencia registrada (${r.minutos_trabajados} min).`);
                await recargar();
              }, { clase: "boton boton--primario" }),
          !t.entrada_real && t.inicio > ahora
            ? botonAccion("Ofrecer", async () => {
                await api.ofrecerTurno(t.id);
                avisar("Turno ofrecido", "Quedó publicado para otros asistentes.");
                await recargar();
              })
            : null)),
      "No tiene turnos próximos.")),
    el("section", { "aria-labelledby": "t-ofertas", style: "margin-top:1.5rem" },
      el("h2", { id: "t-ofertas" }, `Ofertas de turno (${ofertas.length})`),
      lista(ofertas, (o) =>
        el("li", { clase: "tarjeta lista__item" },
          el("div", {},
            el("strong", {}, `${fechaCorta(o.inicio_turno)} · ${hora(o.inicio_turno)}`), el("br"),
            `${o.laboratorio_id} · Ofrece: ${o.ofrecido_por_nombre} `, insigniaEstado(o.estado)),
          el("div", { clase: "acciones" },
            o.estado === "PUBLICADA" && o.ofrecido_por === contexto.yo.id
              ? botonAccion("Retirar", async () => {
                  await api.retirarOferta(o.id);
                  avisar("Oferta retirada", o.laboratorio_id);
                  await recargar();
                }, { clase: "boton boton--peligro" })
              : null,
            o.estado === "PUBLICADA" && o.ofrecido_por !== contexto.yo.id
              ? botonAccion("Tomar turno", async () => {
                  await api.tomarOferta(o.id);
                  avisar("Oferta tomada", "Espera la aprobación del coordinador.");
                  await contexto.refrescarAvisos();
                  await recargar();
                }, { clase: "boton boton--primario" })
              : null)),
      "No hay ofertas activas.")),
    el("section", { "aria-labelledby": "t-baja", style: "margin-top:2rem; padding-top:1rem; border-top:1px solid var(--borde)" },
      el("h2", { id: "t-baja", style: "font-size:1rem" }, "Dejar la asistencia"),
      el("p", { clase: "ayuda" }, "Si ya no puede continuar este semestre, registre su renuncia para liberar sus turnos futuros."),
      el("div", { clase: "acciones", style: "margin-top:0.5rem" },
        botonAccion("Renunciar a la asistencia", renunciar, { clase: "boton boton--fantasma" }))),
  );
}
