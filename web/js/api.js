// Cliente de la API. Un solo lugar sabe cómo se habla con el servidor
// (cabecera de sesión, JSON, errores), así las vistas no repiten ese código.

let usuarioActual = null;

export function usarUsuario(id) {
  usuarioActual = id;
}

export class ErrorDeApi extends Error {
  constructor(estado, codigo, mensaje) {
    super(mensaje);
    this.estado = estado;
    this.codigo = codigo;
  }
}

async function pedir(metodo, ruta, cuerpo) {
  const opciones = { method: metodo, headers: {} };
  if (usuarioActual) opciones.headers["X-Usuario-Id"] = usuarioActual;
  if (cuerpo !== undefined) {
    opciones.headers["Content-Type"] = "application/json";
    opciones.body = JSON.stringify(cuerpo);
  }
  let respuesta;
  try {
    respuesta = await fetch(`/api${ruta}`, opciones);
  } catch {
    throw new ErrorDeApi(0, "SIN-CONEXION", "No se pudo conectar con el servidor. Revise su conexión.");
  }
  if (respuesta.ok) {
    const tipo = respuesta.headers.get("content-type") || "";
    return tipo.includes("application/json") ? respuesta.json() : respuesta;
  }
  let datos = {};
  try {
    datos = await respuesta.json();
  } catch {
    /* respuesta sin cuerpo JSON */
  }
  // Los errores de validación de FastAPI (422) traen "detail" como lista y en inglés:
  // se muestra un mensaje propio en español en vez de pasarlos tal cual.
  const validacion = Array.isArray(datos.detail) ? "Revise los datos: hay un campo vacío o con un formato que no es válido." : null;
  const mensaje = datos.mensaje || validacion || datos.detail || "Ocurrió un error inesperado.";
  throw new ErrorDeApi(respuesta.status, datos.codigo || `HTTP-${respuesta.status}`, String(mensaje));
}

export const api = {
  usuarios: () => pedir("GET", "/usuarios"),
  yo: () => pedir("GET", "/yo"),
  laboratorios: () => pedir("GET", "/laboratorios"),
  horario: (lab, fecha) => pedir("GET", `/laboratorios/${lab}/horario?fecha=${fecha}`),
  asistentes: (fecha) => pedir("GET", `/asistentes?fecha=${fecha}`),
  corregirTope: (id, nuevo_tope) => pedir("PATCH", `/asistentes/${id}/tope`, { nuevo_tope }),
  renunciar: (id) => pedir("POST", `/asistentes/${id}/renuncia`),
  darDeBaja: (id) => pedir("POST", `/asistentes/${id}/baja`),
  asignarTurno: (datos) => pedir("POST", "/turnos", datos),
  cancelarTurno: (id) => pedir("POST", `/turnos/${id}/cancelar`),
  misTurnos: () => pedir("GET", "/mis-turnos"),
  responderTurno: (id, acepta) => pedir("POST", `/turnos/${id}/respuesta`, { acepta }),
  ocupacion: (lab, fecha) => pedir("GET", `/laboratorios/${lab}/ocupacion?fecha=${fecha}`),
  reservar: (datos) => pedir("POST", "/reservas", datos),
  registrarLlegada: (id) => pedir("POST", `/reservas/${id}/llegada`),
  cancelarReserva: (id) => pedir("POST", `/reservas/${id}/cancelar`),
  cerrarSemestre: (semestre) => pedir("POST", `/semestres/${semestre}/cierre`),
  misReservas: () => pedir("GET", "/mis-reservas"),
  cierres: () => pedir("GET", "/cierres"),
  cierre: (anio, mes) => pedir("GET", `/cierres/${anio}/${mes}`),
  cerrarMes: (anio, mes) => pedir("POST", "/cierres", { anio, mes }),
  archivoBecas: (anio, mes) => pedir("GET", `/cierres/${anio}/${mes}/archivo`),
  tarifarios: () => pedir("GET", "/tarifarios"),
  crearTarifario: (datos) => pedir("POST", "/tarifarios", datos),
  convocatorias: () => pedir("GET", "/convocatorias"),
  abrirConvocatoria: (datos) => pedir("POST", "/convocatorias", datos),
  postulaciones: (convId) => pedir("GET", `/convocatorias/${convId}/postulaciones`),
  postularse: (convId, datos) => pedir("POST", `/convocatorias/${convId}/postulaciones`, datos),
  misPostulaciones: () => pedir("GET", "/mis-postulaciones"),
  registrarEntrevista: (postId, resultado) => pedir("POST", `/postulaciones/${postId}/entrevista`, { resultado }),
  resolverPostulacion: (postId, datos) => pedir("POST", `/postulaciones/${postId}/resolucion`, datos),
  sinCubrir: (lab, fecha) => pedir("GET", `/laboratorios/${lab}/sin-cubrir?fecha=${fecha}`),
  ofertas: (lab) => pedir("GET", `/laboratorios/${lab}/ofertas`),
  ofrecerTurno: (turnoId) => pedir("POST", `/turnos/${turnoId}/oferta`),
  tomarOferta: (ofertaId) => pedir("POST", `/ofertas/${ofertaId}/tomar`),
  retirarOferta: (ofertaId) => pedir("POST", `/ofertas/${ofertaId}/retirar`),
  resolverCambio: (ofertaId, aprobar) => pedir("POST", `/ofertas/${ofertaId}/resolucion`, { aprobar }),
  marcarEntrada: (turnoId) => pedir("POST", `/turnos/${turnoId}/entrada`),
  marcarSalida: (turnoId) => pedir("POST", `/turnos/${turnoId}/salida`),
  cambiarEstadoMaquina: (maquinaId, en_servicio) => pedir("PATCH", `/maquinas/${maquinaId}/estado`, { en_servicio }),
  reporteUso: (lab, fecha) => pedir("GET", `/laboratorios/${lab}/reporte-uso?fecha=${fecha}`),
};
