// CU-01 a CU-04: Reclutamiento de asistentes (vista para Soporte y para Estudiantes).
import { api } from "../api.js";
import { botonAccion, campo, conBotonOcupado, encabezado, lista, tarjeta, vacio } from "../componentes.js";
import { avisar, confirmar, el, insigniaEstado } from "../dom.js";
import { DIAS } from "../formatos.js";

export async function mostrar(contenedor, contexto) {
  if (contexto.yo.rol === "COORDINADOR_SOPORTE") {
    await mostrarSoporte(contenedor, contexto);
  } else {
    await mostrarEstudiante(contenedor, contexto);
  }
}

async function mostrarSoporte(contenedor, contexto) {
  const convocatorias = await api.convocatorias();
  const abierta = convocatorias.find((c) => c.abierta) || convocatorias[0] || null;
  const postulaciones = abierta ? await api.postulaciones(abierta.id) : [];
  const recargar = () => mostrar(contenedor, contexto);

  const semestre = el("input", { id: "conv-sem", clase: "campo", required: true, placeholder: "2027-I" });
  const cierre = el("input", { id: "conv-cierre", clase: "campo", type: "date", required: true });
  const botonAbrir = el("button", { clase: "boton boton--primario", type: "submit" }, "Abrir convocatoria");

  async function abrir(evento) {
    evento.preventDefault();
    await conBotonOcupado(botonAbrir, async () => {
      await api.abrirConvocatoria({ semestre: semestre.value, fecha_cierre: cierre.value });
      avisar("Convocatoria abierta", `Semestre ${semestre.value} (cierra ${cierre.value}).`);
      await recargar();
    });
  }

  contenedor.replaceChildren(
    encabezado("Reclutamiento", "Convocatorias semestrales, entrevistas y admisión de asistentes."),
    el("div", { clase: "columnas" },
      tarjeta({ titulo: abierta ? `Postulaciones · ${abierta.semestre}` : "Postulaciones" },
        abierta
          ? lista(postulaciones, (p) => tarjetaPostulacion(p, recargar, contexto.refrescarAvisos),
              "Todavía no hay postulaciones en esta convocatoria.")
          : vacio("No hay convocatorias registradas.")),
      el("div", { clase: "formulario" },
        el("form", { clase: "tarjeta formulario", onsubmit: abrir },
          el("h2", {}, "Abrir convocatoria"),
          campo("Semestre", semestre),
          campo("Fecha de cierre", cierre),
          el("div", { clase: "acciones" }, botonAbrir)),
        tarjeta({ titulo: "Convocatorias" },
          lista(convocatorias, (c) =>
            el("li", { clase: "lista__item" },
              el("span", {}, el("strong", {}, c.semestre), el("br"), `${c.fecha_apertura} → ${c.fecha_cierre}`),
              insigniaEstado(c.estado)),
          "Ninguna todavía.")))),
  );
}

function tarjetaPostulacion(p, recargar, refrescarAvisos) {
  const resuelta = p.estado === "ADMITIDA" || p.estado === "RECHAZADA";
  const bloquesTxt = p.disponibilidad.map((b) => `${DIAS[b.dia]} ${b.hora_inicio}–${b.hora_fin}`).join(", ");
  const notaEntrevista = p.entrevista
    ? el("p", { clase: "ayuda" }, `Entrevista: ${p.entrevista.resultado}`)
    : null;

  const resultadoInput = el("input", { clase: "campo", placeholder: "Resultado de la entrevista…", "aria-label": `Entrevista de ${p.nombre_estudiante}` });
  const catSel = el("select", { clase: "campo", "aria-label": "Categoría" },
    el("option", { value: "A" }, "Categoría A"),
    el("option", { value: "B" }, "Categoría B"));
  const topeInput = el("input", { clase: "campo", type: "number", min: "1", max: "40", value: "10", style: "width:4.5rem", "aria-label": "Tope semanal" });

  return el("li", { clase: "lista__item", style: "flex-direction:column; align-items:stretch; gap:0.5rem" },
    el("div", { style: "display:flex; justify-content:space-between; align-items:center; gap:0.5rem" },
      el("span", {}, el("strong", {}, p.nombre_estudiante), el("br"),
        `Labs: ${p.laboratorios_ids.join(", ")} · ${bloquesTxt}`),
      insigniaEstado(p.estado)),
    notaEntrevista,
    !resuelta
      ? el("div", { clase: "acciones" },
          resultadoInput,
          botonAccion("Registrar entrevista", async () => {
            await api.registrarEntrevista(p.id, resultadoInput.value);
            avisar("Entrevista registrada", p.nombre_estudiante);
            await recargar();
          }),
          catSel,
          topeInput,
          botonAccion("Admitir", async () => {
            await api.resolverPostulacion(p.id, {
              admitir: true, categoria: catSel.value, tope_horas_semanales: topeInput.value,
            });
            avisar("Postulante admitido", `${p.nombre_estudiante} ahora es asistente.`);
            await refrescarAvisos();
            await recargar();
          }, { clase: "boton boton--primario" }),
          botonAccion("Rechazar", async () => {
            const ok = await confirmar("¿Rechazar postulación?", `Se notificará a ${p.nombre_estudiante}.`, "Rechazar");
            if (!ok) return;
            await api.resolverPostulacion(p.id, { admitir: false });
            avisar("Postulación rechazada", p.nombre_estudiante);
            await refrescarAvisos();
            await recargar();
          }, { clase: "boton boton--peligro" }))
      : null);
}

async function mostrarEstudiante(contenedor, contexto) {
  const [convocatorias, labs, mias] = await Promise.all([
    api.convocatorias(), api.laboratorios(), api.misPostulaciones(),
  ]);
  const abierta = convocatorias.find((c) => c.abierta);
  const recargar = () => mostrar(contenedor, contexto);

  const checks = labs.map((l) => ({
    id: l.id,
    input: el("input", { type: "checkbox", value: l.id, checked: true }),
    etiqueta: `${l.nombre} (${l.campus})`,
  }));
  // "Indicando en qué bloques horarios podría trabajar": uno o varios bloques semanales.
  const bloques = [];
  const listaBloques = el("div", { clase: "formulario" });
  function agregarBloque() {
    const n = bloques.length + 1;
    const sufijo = n === 1 ? "" : `-${n}`;
    const bloque = {
      dia: el("select", { id: `post-dia${sufijo}`, clase: "campo" }, DIAS.map((d, i) => el("option", { value: String(i) }, d))),
      inicio: el("input", { id: `post-inicio${sufijo}`, clase: "campo", type: "time", value: "08:00", required: true }),
      fin: el("input", { id: `post-fin${sufijo}`, clase: "campo", type: "time", value: "12:00", required: true }),
    };
    bloques.push(bloque);
    listaBloques.append(el("fieldset", {}, el("legend", {}, `Bloque ${n}`),
      campo("Día disponible", bloque.dia),
      el("div", { clase: "fila" }, campo("Desde", bloque.inicio), campo("Hasta", bloque.fin))));
    if (n > 1) bloque.dia.focus();
  }
  agregarBloque();
  const otroBloque = el("button", { clase: "boton", type: "button", onclick: agregarBloque }, "Agregar otro bloque");
  const boton = el("button", { clase: "boton boton--primario", type: "submit" }, "Enviar postulación");

  async function enviar(evento) {
    evento.preventDefault();
    const seleccion = checks.filter((c) => c.input.checked).map((c) => c.id);
    await conBotonOcupado(boton, async () => {
      await api.postularse(abierta.id, {
        laboratorios_ids: seleccion,
        bloques: bloques.map((b) => ({ dia: Number(b.dia.value), hora_inicio: b.inicio.value, hora_fin: b.fin.value })),
      });
      avisar("Postulación enviada", `Convocatoria ${abierta.semestre}.`);
      await recargar();
    });
  }

  contenedor.replaceChildren(
    encabezado("Postulación a asistencia", "Declare sus laboratorios de interés y su disponibilidad semanal."),
    el("div", { clase: "columnas" },
      abierta
        ? el("form", { clase: "tarjeta formulario", onsubmit: enviar },
            el("h2", {}, `Convocatoria ${abierta.semestre}`),
            el("p", { clase: "ayuda" }, `Abierta hasta el ${abierta.fecha_cierre}.`),
            el("fieldset", {}, el("legend", {}, "Laboratorios"),
              ...checks.map((c) => el("label", { style: "display:flex; gap:0.5rem; align-items:center" }, c.input, c.etiqueta))),
            listaBloques,
            el("div", { clase: "acciones" }, otroBloque, boton))
        : tarjeta({ titulo: "Convocatoria" }, vacio("No hay convocatoria abierta en este momento.")),
      tarjeta({ titulo: "Mis postulaciones" },
        lista(mias, (p) =>
          el("li", { clase: "lista__item" },
            el("span", {}, el("strong", {}, p.convocatoria_id), el("br"), `Labs: ${p.laboratorios_ids.join(", ")}`),
            insigniaEstado(p.estado)),
        "Aún no se ha postulado."))),
  );
}
