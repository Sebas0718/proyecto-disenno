// CU-15 Reservar máquina. La hora de inicio y la duración se eligen de listas que
// solo ofrecen lo permitido (dentro de una franja abierta, máximo 2 h), así esos
// errores no se pueden cometer desde la pantalla.
import { api } from "../api.js";
import { botonAccion, campo, conBotonOcupado, encabezado, lista, selectorLaboratorio, tarjeta, vacio } from "../componentes.js";
import { avisar, confirmar, el, icono, insigniaEstado } from "../dom.js";
import { aFecha, aHora, aMinutos, fechaCorta, hora, isoFecha, sumarMinutos } from "../formatos.js";

const estado = { laboratorio: null, fecha: null, maquina: null };
const DURACIONES = [30, 60, 90, 120];
const PASO = 15; // minutos entre una hora de inicio posible y la siguiente

// Franjas abiertas del día en minutos; las seguidas se unen, igual que `cubren()` del
// dominio. Un turno empieza y termina el mismo día, así que ninguna pasa de medianoche.
function franjasEnMinutos(franjas) {
  const unidas = [];
  const enMinutos = franjas.map((f) => ({ inicio: aMinutos(hora(f.inicio)), fin: aMinutos(hora(f.fin)) }));
  for (const f of enMinutos.sort((a, b) => a.inicio - b.inicio)) {
    const ultima = unidas.at(-1);
    if (ultima && f.inicio <= ultima.fin) ultima.fin = Math.max(ultima.fin, f.fin);
    else unidas.push(f);
  }
  return unidas;
}

// Horas de inicio de una franja que dejan caber al menos la reserva más corta y que
// no han pasado: `desde` es la hora actual (en minutos) si la fecha es hoy, o 0.
function horasDeInicio(franja, desde) {
  const inicios = [];
  const primera = Math.max(franja.inicio, Math.ceil(desde / PASO) * PASO);
  for (let m = primera; m + DURACIONES[0] <= franja.fin; m += PASO) inicios.push(m);
  return inicios;
}

export async function mostrar(contenedor, contexto) {
  const hoy = isoFecha(aFecha(contexto.yo.ahora));
  estado.fecha ??= hoy;
  const laboratorios = await api.laboratorios();
  estado.laboratorio ??= laboratorios[0].id;
  const [ocupacion, mias] = await Promise.all([api.ocupacion(estado.laboratorio, estado.fecha), api.misReservas()]);
  const recargar = () => mostrar(contenedor, contexto);
  const abierto = ocupacion.franjas_abiertas;
  if (!abierto.length || !ocupacion.maquinas.some((m) => m.id === estado.maquina && m.en_servicio)) estado.maquina = null;

  const selectorLab = selectorLaboratorio({
    id: "lab-r", laboratorios, actual: estado.laboratorio,
    alCambiar: (id) => { estado.laboratorio = id; estado.maquina = null; recargar(); },
  });
  const inFecha = el("input", { id: "fecha-r", type: "date", clase: "campo", min: hoy, value: estado.fecha,
    onchange: (e) => { estado.fecha = e.target.value; recargar(); } });

  const franjas = el("div", { clase: "franjas", "aria-label": "Horario abierto" },
    abierto.length
      ? abierto.map((f) => el("span", { clase: "insignia insignia--exito" }, `Abierto ${hora(f.inicio)}–${hora(f.fin)}`))
      : el("span", { clase: "insignia insignia--peligro" }, "Cerrado todo el día: no hay turnos de asistente. Elija otra fecha."));

  const botonesMaquina = ocupacion.maquinas.map((m) =>
    el("button", {
        type: "button", clase: "maquina", disabled: !m.en_servicio || !abierto.length,
        "aria-pressed": String(m.id === estado.maquina),
        onclick: () => elegir(m.id),
      },
      el("span", { clase: "maquina__codigo" }, icono(m.en_servicio ? "monitor" : "monitor-off"), m.codigo),
      el("span", { clase: "maquina__detalle" },
        !m.en_servicio ? "Fuera de servicio"
          : !abierto.length ? "Laboratorio cerrado"
          : m.reservas.length ? `Ocupada: ${m.reservas.map((r) => `${hora(r.inicio)}–${hora(r.fin)}${r.propia ? " (suya)" : ""}`).join(", ")}`
          : "Libre todo el horario abierto")));
  const maquinas = el("div", { clase: "maquinas" }, botonesMaquina);

  // Hora del servidor (ADR-0009), no la del navegador.
  const desde = estado.fecha === hoy ? aMinutos(hora(contexto.yo.ahora)) : 0;
  const formulario = tarjeta({}, formularioReserva(ocupacion, desde, recargar));

  // Elegir una máquina solo cambia cuál está marcada y el formulario: no vuelve a pedir
  // datos ni pinta la vista entera, así el foco se queda en el botón que se apretó.
  function elegir(maquinaId) {
    estado.maquina = maquinaId;
    ocupacion.maquinas.forEach((m, i) => botonesMaquina[i].setAttribute("aria-pressed", String(m.id === maquinaId)));
    formulario.replaceChildren(formularioReserva(ocupacion, desde, recargar));
  }

  const misReservasTarjeta = tarjeta({ titulo: "Mis reservas", id: "mis-reservas" },
    lista(mias, (r) =>
      el("li", {}, el("strong", {}, `${fechaCorta(r.inicio)} ${hora(r.inicio)}–${hora(r.fin)}`), ` · ${r.maquina_id.replace("M-", "")} `, insigniaEstado(r.estado),
        r.estado === "ACTIVA" ? el("p", { clase: "ayuda" }, `Preséntese antes de las ${hora(r.limite_de_llegada)} o se libera sola.`) : null,
        r.estado === "ACTIVA"
          ? el("div", { clase: "acciones" },
              isoFecha(aFecha(r.inicio)) === hoy ? botonLlegada(r, recargar) : null,
              r.inicio > contexto.yo.ahora ? botonCancelarReserva(r, recargar) : null)
          : null),
    "Todavía no tiene reservas."));

  // Si el estudiante tiene una reserva activa, se muestra primero arriba para que
  // "Ya llegué" y "Cancelar" queden a un toque desde el celular (AC-06 / 14.3).
  const tieneActiva = mias.some((r) => r.estado === "ACTIVA");

  contenedor.replaceChildren(
    encabezado("Reservar una máquina", "Máximo 2 horas por reserva, una reserva activa a la vez y 6 horas por semana."),
    tieneActiva ? el("div", { style: "margin-bottom:1rem" }, misReservasTarjeta) : null,
    el("div", { clase: "columnas" },
      tarjeta({ etiqueta: "Máquinas" },
        el("div", { clase: "fila" }, selectorLab, campo("Fecha", inFecha)),
        el("h2", { style: "margin-top:1rem" }, `${fechaCorta(estado.fecha)} · ${ocupacion.laboratorio.nombre}`),
        franjas,
        maquinas,
        contexto.yo.es_asistente ? panelEstadoMaquinas(ocupacion.maquinas, recargar, contexto.refrescarAvisos) : null),
      el("div", { clase: "formulario" },
        formulario,
        !tieneActiva ? misReservasTarjeta : null)),
  );
}

// CU-16b: el estudiante confirma desde el celular que ya está en la máquina. Si no lo
// hace en los primeros 15 minutos, la reserva se libera sola (CU-16).
function botonLlegada(reserva, recargar) {
  const boton = el("button", { type: "button", clase: "boton boton--primario" }, "Ya llegué");
  boton.addEventListener("click", () => conBotonOcupado(boton, async () => {
    await api.registrarLlegada(reserva.id);
    avisar("Llegada registrada", "La máquina queda a su nombre hasta el final de la reserva.");
    await recargar();
  }));
  return boton;
}

function botonCancelarReserva(reserva, recargar) {
  return botonAccion("Cancelar", async () => {
    const ok = await confirmar(
      "¿Cancelar esta reserva?",
      `Se liberará ${reserva.maquina_id.replace("M-", "")} (${fechaCorta(reserva.inicio)} ${hora(reserva.inicio)}–${hora(reserva.fin)}) y no contará para su límite semanal.`,
      "Cancelar reserva",
    );
    if (!ok) return;
    await api.cancelarReserva(reserva.id);
    avisar("Reserva cancelada", "La máquina quedó libre y puede hacer otra reserva.");
    await recargar();
  }, { clase: "boton boton--peligro" });
}

function formularioReserva(ocupacion, desde, recargar) {
  const maquina = ocupacion.maquinas.find((m) => m.id === estado.maquina);
  if (!maquina) {
    return el("div", {}, el("h2", {}, "Nueva reserva"), vacio("Elija una máquina disponible de la lista."));
  }
  const franjas = franjasEnMinutos(ocupacion.franjas_abiertas)
    .map((f) => ({ ...f, inicios: horasDeInicio(f, desde) }))
    .filter((f) => f.inicios.length);
  if (!franjas.length) {
    return el("div", {}, el("h2", {}, `Nueva reserva · ${maquina.codigo}`),
      el("p", { clase: "nota nota--aviso" }, "No quedan horas abiertas para reservar ese día. Elija otra fecha."));
  }
  const inicio = el("select", { id: "inicio-r", clase: "campo", required: true },
    franjas.map((f) => el("optgroup", { label: `Abierto ${aHora(f.inicio)}–${aHora(f.fin)}` },
      f.inicios.map((m) => el("option", { value: aHora(m) }, aHora(m))))));
  const duracion = el("select", { id: "duracion-r", clase: "campo" },
    DURACIONES.map((m) => el("option", { value: m, selected: m === 60 }, m < 60 ? `${m} minutos` : `${m / 60} h`)));
  const resumen = el("p", { clase: "ayuda", "aria-live": "polite" });
  const boton = el("button", { type: "submit", clase: "boton boton--primario" }, "Reservar");

  const calcularFin = () => sumarMinutos(inicio.value, Number(duracion.value));
  const actualizar = () => {
    const desde = aMinutos(inicio.value);
    const cierre = franjas.find((f) => f.inicio <= desde && desde < f.fin).fin;
    // Las duraciones que terminarían con el laboratorio cerrado no se pueden elegir.
    for (const opcion of duracion.options) opcion.disabled = desde + Number(opcion.value) > cierre;
    if (duracion.selectedOptions[0].disabled) {
      duracion.value = [...duracion.options].filter((o) => !o.disabled).at(-1).value;
    }
    resumen.textContent = `De ${inicio.value} a ${calcularFin()} (abierto hasta las ${aHora(cierre)}). Si no llega en 15 minutos, la reserva se libera.`;
  };
  inicio.addEventListener("input", actualizar);
  duracion.addEventListener("input", actualizar);
  actualizar();

  return el("form", {
      clase: "formulario",
      onsubmit: (evento) => {
        evento.preventDefault();
        conBotonOcupado(boton, async () => {
          const r = await api.reservar({ maquina_id: maquina.id, inicio: `${estado.fecha}T${inicio.value}`, fin: `${estado.fecha}T${calcularFin()}` });
          avisar("Reserva confirmada", `${maquina.codigo}, ${inicio.value}–${calcularFin()}. Preséntese antes de las ${hora(r.limite_de_llegada)}.`);
          // Se espera a que la vista se vuelva a pintar antes de soltar el botón,
          // para que no quede un instante en que se pueda reservar dos veces.
          await recargar();
        });
      },
    },
    el("h2", {}, `Nueva reserva · ${maquina.codigo}`),
    el("div", { clase: "fila" }, campo("Hora de inicio", inicio), campo("Duración", duracion)),
    resumen,
    el("div", { clase: "acciones" }, boton));
}

function panelEstadoMaquinas(maquinas, recargar, refrescarAvisos) {
  return el("div", { style: "margin-top:1.25rem" },
    el("h3", {}, "Reportar máquina (asistente de turno)"),
    el("p", { clase: "ayuda" }, "Disponible mientras tenga un turno en curso en este laboratorio."),
    lista(maquinas, (m) =>
      el("li", { clase: "lista__item" },
        el("span", {}, el("strong", {}, m.codigo), " · ", m.en_servicio ? "En servicio" : "Fuera de servicio"),
        m.en_servicio
          ? botonAccion("Fuera de servicio", async () => {
              const ok = await confirmar(
                `¿Marcar ${m.codigo} fuera de servicio?`,
                "Se cancelarán todas sus reservas futuras activas y se avisará a los estudiantes.",
                "Marcar fuera de servicio",
              );
              if (!ok) return;
              const r = await api.cambiarEstadoMaquina(m.id, false);
              avisar("Máquina fuera de servicio", `Se cancelaron ${r.reservas_canceladas} reservas futuras.`);
              await refrescarAvisos();
              await recargar();
            }, { clase: "boton boton--peligro" })
          : botonAccion("Marcar reparada", async () => {
              await api.cambiarEstadoMaquina(m.id, true);
              avisar("Máquina reparada", `${m.codigo} volvió al servicio.`);
              await recargar();
            }, { clase: "boton boton--primario" })),
    "Sin máquinas."));
}
