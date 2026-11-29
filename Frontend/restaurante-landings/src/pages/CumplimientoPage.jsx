import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiFetch } from "../Services/api";
import "../styles/cumplimiento.css";

export default function CumplimientoPage() {
  const { slug, tipo } = useParams();
  const [documento, setDocumento] = useState(null);
  const [error, setError] = useState("");
  const [formState, setFormState] = useState({ loading: false, message: "", error: "" });

  useEffect(() => {
    apiFetch(`/public/restaurantes/${slug}/legal/${tipo}/`, { retries: 0 })
      .then(setDocumento)
      .catch(() => setError("Este documento todavía no está disponible."));
  }, [slug, tipo]);

  const enviarSolicitud = async (event) => {
    event.preventDefault();
    setFormState({ loading: true, message: "", error: "" });
    const data = Object.fromEntries(new FormData(event.currentTarget));
    data.acepta_privacidad = data.acepta_privacidad === "on";
    try {
      const result = await apiFetch(`/public/restaurantes/${slug}/derechos-datos/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
        retries: 0,
      });
      setFormState({ loading: false, message: result.message, error: "" });
      event.currentTarget.reset();
    } catch (requestError) {
      setFormState({ loading: false, message: "", error: requestError?.payload?.error || "No se pudo enviar la solicitud." });
    }
  };

  return (
    <main className="legal-page">
      <Link to={`/restaurantes/${slug}`} className="legal-back">← Volver al comercio</Link>
      {error && <section className="legal-card"><h1>Documento no disponible</h1><p>{error}</p></section>}
      {documento && (
        <article className="legal-card">
          <header><span>Versión {documento.version}</span><h1>{documento.titulo}</h1><p>Vigente desde {new Date(documento.vigente_desde).toLocaleDateString("es-CL")}</p></header>
          <section className="legal-content">{documento.contenido.split("\n").map((line, index) => <p key={index}>{line || <br />}</p>)}</section>
          <aside className="legal-controller"><strong>Responsable informado por el comercio</strong><p>{documento.responsable.nombre}</p><p>{documento.responsable.rut || "RUT pendiente de configuración"}</p><p>{documento.responsable.email}</p><p>{documento.responsable.direccion}, {documento.responsable.ciudad}</p></aside>
        </article>
      )}
      {tipo === "privacidad" && documento && (
        <section className="legal-card" id="derechos-datos">
          <h2>Ejercer derechos sobre tus datos</h2>
          <p>Puedes solicitar acceso, rectificación, supresión, oposición, portabilidad, bloqueo o retiro del consentimiento. Verificaremos el control de tu correo antes de habilitar la gestión.</p>
          <form className="rights-form" onSubmit={enviarSolicitud}>
            <label>Tipo de solicitud<select name="tipo" required><option value="acceso">Acceso</option><option value="rectificacion">Rectificación</option><option value="supresion">Supresión</option><option value="oposicion">Oposición</option><option value="portabilidad">Portabilidad</option><option value="bloqueo">Bloqueo</option><option value="retiro_consentimiento">Retiro del consentimiento</option></select></label>
            <label>Nombre<input name="nombre" autoComplete="name" required maxLength="160" /></label>
            <label>Correo<input name="email" type="email" autoComplete="email" required /></label>
            <label>Referencia (pedido, reserva u otra)<input name="identificador_referencia" maxLength="120" /></label>
            <label>Detalle<textarea name="detalle" rows="5" /></label>
            <label className="legal-acknowledgement"><input type="checkbox" name="acepta_privacidad" required /><span>He leído esta política y autorizo el uso de estos datos para verificar y gestionar mi solicitud.</span></label>
            {formState.message && <p className="form-success" role="status">{formState.message}</p>}
            {formState.error && <p className="form-error" role="alert">{formState.error}</p>}
            <button type="submit" disabled={formState.loading}>{formState.loading ? "Enviando…" : "Enviar solicitud"}</button>
          </form>
        </section>
      )}
    </main>
  );
}
