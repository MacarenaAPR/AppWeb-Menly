import { Navigate, Link, useParams } from "react-router-dom";
import PublicNavbar from "../componentes/public/PublicNavbar";
import logoMenly from "../assets/logoMenly2.png";
import "../styles/SaberMas.css";

const documents = {
  terminos: {
    label: "Términos y condiciones del servicio",
    intro: "Este documento debe regular la relación entre Menly como proveedor de software y cada establecimiento que utiliza la plataforma.",
    sections: [
      ["Alcance pendiente de formalización", "Falta incorporar la identificación legal del proveedor, las condiciones de contratación, facturación, vigencia, soporte, terminación y responsabilidades contractuales aprobadas comercialmente."],
      ["Responsabilidades diferenciadas", "Menly provee la infraestructura de software. Cada establecimiento es responsable de sus productos, precios, disponibilidad, preparación, medios de pago, atención, despacho o retiro y cumplimiento frente a sus consumidores."],
      ["Estado del documento", "La página comercial no presenta este texto como términos vigentes hasta completar la información y obtener revisión legal."],
    ],
  },
  privacidad: {
    label: "Política de privacidad de Menly",
    intro: "Esta política corresponde a Menly como plataforma SaaS y es distinta de las políticas que publica cada establecimiento para sus propios clientes.",
    sections: [
      ["Tratamientos observados en la plataforma", "La solución administra cuentas, accesos, datos operativos por establecimiento, pedidos, reservas, solicitudes, métricas y registros de seguridad. El alcance final, las bases de licitud y los plazos de conservación requieren validación jurídica."],
      ["Medidas implementadas", "El producto incluye aislamiento por establecimiento, roles y permisos, controles de sesión, comunicaciones HTTPS en producción, documentos versionados, registro de consentimiento y trazabilidad de solicitudes."],
      ["Información pendiente", "Antes de publicar una política definitiva se debe confirmar la razón social, RUT, domicilio, identidad del responsable, canal de privacidad, proveedores encargados y períodos de conservación."],
    ],
  },
  derechos: {
    label: "Derechos sobre datos personales",
    intro: "Las personas pueden solicitar información, rectificación, eliminación o bloqueo cuando corresponda conforme a la normativa chilena aplicable.",
    sections: [
      ["Datos administrados por una tienda", "Si la solicitud se relaciona con un pedido, reserva o interacción con un establecimiento, debe utilizarse el canal y el formulario de privacidad publicado en la tienda correspondiente."],
      ["Datos administrados por Menly", "El canal formal de Menly para solicitudes sobre cuentas o datos propios de la plataforma está pendiente de confirmación. No se publica un formulario sin un destinatario responsable y un procedimiento aprobados."],
      ["Trazabilidad disponible", "El sistema ya contempla verificación por correo y trazabilidad para las solicitudes asociadas a establecimientos; esa funcionalidad no reemplaza la definición del responsable legal de Menly."],
    ],
  },
  cookies: {
    label: "Política de cookies y almacenamiento local",
    intro: "La aplicación utiliza mecanismos técnicos necesarios para autenticación, seguridad, continuidad de sesión y funcionamiento de módulos como la pantalla de cocina.",
    sections: [
      ["Uso esencial", "Las cookies de sesión y el almacenamiento local permiten mantener accesos autenticados, recordar el establecimiento activo y proteger sesiones administrativas y de cocina."],
      ["Analítica", "La página pública incluye una etiqueta de Google Analytics. La versión legal definitiva debe identificar al proveedor, finalidad, duración, transferencias y configuración efectiva, además de confirmar el mecanismo de consentimiento que corresponda antes de su publicación."],
      ["Configuración", "Bloquear mecanismos esenciales puede impedir el inicio de sesión o el uso correcto de ciertas funciones. El detalle definitivo de nombres, duración y proveedores debe incorporarse a la versión legal aprobada."],
    ],
  },
  "contacto-privacidad": {
    label: "Contacto de privacidad",
    intro: "Menly aún no tiene un canal de privacidad formal confirmado para publicar en esta página.",
    sections: [
      ["Pendiente de confirmación", "Se requiere definir el correo o canal oficial, la identidad del responsable, los plazos internos y el procedimiento de respuesta antes de habilitar solicitudes dirigidas a Menly."],
      ["Solicitudes a establecimientos", "Para datos entregados a una tienda, utiliza la sección legal de esa tienda. Allí se muestran sus documentos publicados y, cuando está habilitado, el formulario de ejercicio de derechos."],
      ["Sin datos inventados", "Este estado se mantiene visible para no atribuir a Menly una razón social, domicilio, RUT o correo que no hayan sido confirmados."],
    ],
  },
};

export default function MenlyLegal() {
  const { tipo } = useParams();
  const document = documents[tipo];

  if (!document) return <Navigate to="/saber-mas" replace />;

  return (
    <main className="saber-mas-page menly-legal-page">
      <PublicNavbar />
      <section className="menly-legal-hero">
        <span className="saber-kicker">Información legal de la plataforma</span>
        <h1>{document.label}</h1>
        <p>{document.intro}</p>
        <div className="menly-legal-status" role="status">
          <i className="bi bi-exclamation-triangle" aria-hidden="true"></i>
          <div>
            <strong>Documento pendiente de validación y publicación</strong>
            <span>Contenido informativo para revisión legal; no constituye una versión contractual definitiva.</span>
          </div>
        </div>
      </section>

      <section className="menly-legal-content">
        {document.sections.map(([title, text]) => (
          <article key={title}>
            <h2>{title}</h2>
            <p>{text}</p>
          </article>
        ))}

        <aside>
          <h2>Referencias oficiales consultadas</h2>
          <p>La revisión definitiva debe considerar la normativa vigente al momento de publicar.</p>
          <a href="https://www.bcn.cl/leychile/navegar?idNorma=141599" target="_blank" rel="noreferrer">Ley N.º 19.628 sobre protección de la vida privada</a>
          <a href="https://www.bcn.cl/leychile/navegar?idNorma=1209272" target="_blank" rel="noreferrer">Ley N.º 21.719 y su vigencia actualizada</a>
          <a href="https://www.bcn.cl/leychile/navegar?idNorma=1230520" target="_blank" rel="noreferrer">Ley N.º 21.855 sobre entrada en vigencia de la Ley N.º 21.719</a>
          <a href="https://www.sernac.cl/portal/618/w3-propertyvalue-20982.html" target="_blank" rel="noreferrer">SERNAC: comercio electrónico y derechos del consumidor</a>
        </aside>

        <Link className="saber-primary-btn" to="/saber-mas">Volver a Menly</Link>
      </section>

      <footer className="menly-legal-footer">
        <img src={logoMenly} alt="Menly" />
        <p>© 2026 Menly. Información legal de la plataforma SaaS.</p>
      </footer>
    </main>
  );
}
