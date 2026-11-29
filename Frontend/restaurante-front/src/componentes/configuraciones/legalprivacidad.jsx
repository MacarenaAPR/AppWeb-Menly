import { useCallback, useEffect, useMemo, useState } from "react";
import { authFetch } from "../../api";

const plantillaPrivacidad = (r) => `1. Responsable del tratamiento
El responsable de los datos entregados a través de esta página es ${r?.nombre_empresa || "[NOMBRE DEL COMERCIO]"}, RUT ${r?.rut || "[CONFIGURAR RUT]"}, con domicilio en ${r?.direccion || "[CONFIGURAR DOMICILIO]"}, contacto ${r?.email_contacto || "[CONFIGURAR CORREO]"}.

2. Datos y finalidades
Tratamos los datos de identificación, contacto, pedido, entrega, reserva y solicitudes que proporciones para gestionar la relación solicitada, confirmar y entregar pedidos, atender reservas, responder consultas, prevenir fraude y cumplir obligaciones legales. Las comunicaciones comerciales opcionales requieren una autorización separada y pueden revocarse.

3. Base jurídica
El tratamiento necesario se realiza para atender medidas solicitadas por el titular, ejecutar el pedido o servicio y cumplir obligaciones legales. Cuando la ley exija consentimiento, se solicitará de forma específica y revocable.

4. Destinatarios y proveedores
Los datos podrán ser tratados por Menly como proveedor tecnológico y por proveedores de alojamiento, correo, almacenamiento de imágenes y comunicaciones, solo en la medida necesaria. El comercio no venderá datos personales. Las transferencias internacionales dependerán de la ubicación y garantías de los proveedores configurados.

5. Conservación y seguridad
Los datos se conservarán durante la gestión solicitada y luego por los plazos necesarios para obligaciones legales, contables, defensa de reclamos y seguridad. Se aplican controles de acceso, cifrado en tránsito, trazabilidad y respaldo. La supresión podrá realizarse mediante anonimización cuando corresponda conservar el registro transaccional.

6. Derechos
Puedes solicitar acceso, rectificación, supresión, oposición, portabilidad, bloqueo o retiro del consentimiento mediante el formulario disponible en esta página. Verificaremos tu identidad y responderemos en el plazo aplicable. Una solicitud no permite borrar información que deba conservarse legalmente ni datos de terceros.

7. Cookies y seguimiento
Esta página utiliza almacenamiento técnico estrictamente necesario para operar. Si el comercio incorpora analítica, publicidad u otras tecnologías no necesarias deberá informarlo y habilitar el consentimiento aplicable antes de activarlas.

8. Cambios y contacto
La versión y fecha de vigencia aparecen al inicio. Consultas: ${r?.email_contacto || "[CONFIGURAR CORREO]"}.`;

const plantillaTerminos = (r) => `1. Identificación y alcance
Estas condiciones regulan el uso de la página de ${r?.nombre_empresa || "[NOMBRE DEL COMERCIO]"}, RUT ${r?.rut || "[CONFIGURAR RUT]"}, contacto ${r?.email_contacto || "[CONFIGURAR CORREO]"}. Menly provee la tecnología; el comercio es quien ofrece productos, confirma pedidos, fija precios, disponibilidad y condiciones de entrega.

2. Productos, precios y promociones
Las características, precio de productos y descuentos se informan antes del envío. Los costos adicionales, incluido delivery cuando no esté determinado, se informarán y deberán ser confirmados antes de completar la compra. Las promociones se sujetan a vigencia, stock y condiciones publicadas.

3. Pedidos y confirmación
El envío por la página o WhatsApp constituye una solicitud. El contrato se perfecciona cuando el comercio confirma disponibilidad, precio total, entrega y aceptación. El cliente debe revisar los datos antes de enviar. Se entregará una confirmación o medio de seguimiento cuando esté disponible.

4. Entrega, retiro y disponibilidad
Las modalidades disponibles se muestran en el pedido. Horarios y tiempos son estimados y pueden variar por demanda o fuerza mayor; cualquier cambio relevante será informado. Para delivery, el cliente debe proporcionar una dirección correcta y estar disponible para recibir.

5. Cancelaciones, devoluciones y retracto
El comercio informará el canal de cancelación y reclamos. Se respetarán la Ley N.º 19.496 y demás derechos irrenunciables. El retracto y las devoluciones se aplicarán cuando legalmente correspondan, considerando las excepciones propias de bienes perecibles, preparados o confeccionados conforme a especificaciones del consumidor.

6. Responsabilidades
El comercio responde por la información, productos, cumplimiento sanitario, precios, promociones, entrega, garantía y atención al consumidor. Menly responde por el servicio tecnológico en el ámbito que le corresponde y no sustituye al comercio en la venta. Ninguna cláusula limita derechos irrenunciables ni excluye responsabilidad que la ley impida excluir.

7. Atención y reclamos
Contacto del comercio: ${r?.email_contacto || "[CONFIGURAR CORREO]"}, ${r?.telefono || "[CONFIGURAR TELÉFONO]"}, ${r?.direccion || "[CONFIGURAR DOMICILIO]"}.`;

export default function LegalPrivacidadConfig({ restaurante, readOnly }) {
  const [documentos, setDocumentos] = useState([]);
  const [solicitudes, setSolicitudes] = useState([]);
  const [mensaje, setMensaje] = useState("");
  const [error, setError] = useState("");
  const [form, setForm] = useState({ tipo: "privacidad", version: "1.0", titulo: "Política de privacidad", contenido: "", publicado: false });
  const plantilla = useMemo(() => form.tipo === "privacidad" ? plantillaPrivacidad(restaurante) : plantillaTerminos(restaurante), [form.tipo, restaurante]);

  const cargar = useCallback(async () => {
    try {
      const [docsResponse, rightsResponse] = await Promise.all([
        authFetch("/mi-restaurante/documentos-legales/"),
        authFetch("/mi-restaurante/derechos-datos/"),
      ]);
      if (!docsResponse.ok || !rightsResponse.ok) throw new Error("No se pudo cargar la configuración legal");
      setDocumentos(await docsResponse.json());
      setSolicitudes(await rightsResponse.json());
    } catch (requestError) { setError(requestError.message); }
  }, []);

  useEffect(() => { cargar(); }, [cargar]);

  const crearDocumento = async (event) => {
    event.preventDefault(); setError(""); setMensaje("");
    const response = await authFetch("/mi-restaurante/documentos-legales/", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(form) });
    if (!response.ok) { setError("No se pudo guardar. Verifica que la versión sea nueva."); return; }
    setMensaje("Documento guardado con trazabilidad."); setForm({ ...form, contenido: "", publicado: false }); cargar();
  };

  const gestionar = async (solicitud, estado) => {
    const respuesta = window.prompt("Respuesta que se notificará al titular:", solicitud.respuesta || "");
    if (respuesta === null) return;
    const response = await authFetch(`/mi-restaurante/derechos-datos/${solicitud.id}/`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ estado, respuesta }) });
    if (!response.ok) { setError("No se pudo actualizar la solicitud."); return; }
    cargar();
  };

  return <div className="config-card config-card-main">
    <div className="card-title"><i className="bi bi-file-earmark-lock" /><div><h2>Privacidad y documentos legales</h2><p>Versiona, publica y conserva evidencia de las condiciones informadas.</p></div></div>
    {error && <div className="alert alert-danger">{error}</div>}{mensaje && <p className="success-text">{mensaje}</p>}
    {!readOnly && <form className="form-grid" onSubmit={crearDocumento}>
      <label>Documento<select value={form.tipo} onChange={(e) => setForm({ ...form, tipo: e.target.value, titulo: e.target.value === "privacidad" ? "Política de privacidad" : "Términos y condiciones" })}><option value="privacidad">Política de privacidad</option><option value="terminos">Términos y condiciones</option></select></label>
      <label>Versión<input value={form.version} onChange={(e) => setForm({ ...form, version: e.target.value })} required /></label>
      <label className="full">Título<input value={form.titulo} onChange={(e) => setForm({ ...form, titulo: e.target.value })} required /></label>
      <label className="full">Contenido<textarea rows="18" value={form.contenido} onChange={(e) => setForm({ ...form, contenido: e.target.value })} required /></label>
      <button type="button" className="btn-card-action" onClick={() => setForm({ ...form, contenido: plantilla })}>Usar plantilla editable</button>
      <label className="config-check-row"><input type="checkbox" checked={form.publicado} onChange={(e) => setForm({ ...form, publicado: e.target.checked })} /><span><strong>Publicar al guardar</strong><small>Revísalo legalmente antes de publicar.</small></span></label>
      <button type="submit" className="btn-card-action">Guardar nueva versión</button>
    </form>}
    <h3>Versiones</h3>{documentos.length === 0 ? <p>No hay documentos. Los formularios públicos que tratan datos permanecerán bloqueados hasta publicar una política.</p> : documentos.map((doc) => <div className="config-row" key={doc.id}><span>{doc.titulo} · v{doc.version}</span><strong className={doc.publicado ? "status open" : "status closed"}>{doc.publicado ? "Publicado" : "Borrador"}</strong></div>)}
    <h3>Solicitudes verificadas sobre datos personales</h3>{solicitudes.length === 0 ? <p>No hay solicitudes verificadas.</p> : solicitudes.map((s) => <div className="config-row" key={s.id}><span>{s.tipo} · {s.email}<small>{s.detalle}</small></span><strong>{s.estado}</strong><button type="button" onClick={() => gestionar(s, "en_revision")}>Revisar</button><button type="button" onClick={() => gestionar(s, "resuelta")}>Resolver</button></div>)}
  </div>;
}
