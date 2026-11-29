import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import "bootstrap-icons/font/bootstrap-icons.css";
import PublicNavbar from "../componentes/public/PublicNavbar";
import DemosCoverflow from "../componentes/public/DemosCoverflow";
import "../styles/SaberMas.css";
import demoSmashHouse from "../assets/demo-smash-house-real.webp";
import demoLaAsesina from "../assets/demo-la-asesina-real.webp";
import demoMariaIgnacia from "../assets/demo-maria-ignacia-real.webp";
import kdsReal from "../assets/kds-real.webp";
import previewPanel from "../assets/recursologin1.png";
import previewCarta from "../assets/recursologin3.png";
import previewWeb from "../assets/recursologin2.png";
import logoMenly from "../assets/logoMenly2.png";
import recursopersona from "../assets/recursopersona.png";

const WHATSAPP_GENERAL =
  "https://wa.me/56988424939?text=Hola%2C%20quiero%20saber%20m%C3%A1s%20sobre%20Menly";

const problemasSoluciones = [
  {
    problema: "Recibes pedidos desordenados por WhatsApp.",
    solucion: "Centraliza pedidos en un flujo claro para responder más rápido.",
  },
  {
    problema: "Los clientes preguntan constantemente por la carta.",
    solucion: "Comparte tu menú digital mediante QR o enlace.",
  },
  {
    problema: "Pierdes reservas por falta de organización.",
    solucion: "Gestiona reservas y confirmaciones desde el panel.",
  },
  {
    problema: "Actualizar el menú toma demasiado tiempo.",
    solucion: "Edita productos, categorías y disponibilidad en segundos.",
  },
  {
    problema: "No sabes cuáles son tus productos más vendidos.",
    solucion: "Revisa estadísticas claras para tomar mejores decisiones.",
  },
  {
    problema: "Las solicitudes especiales quedan mezcladas con otros mensajes.",
    solucion: "Ordena solicitudes y conviértelas en oportunidades reales.",
  },
];

const featureGroups = [
  {
    id: "ventas",
    title: "Digitalización y ventas",
    icon: "bi-shop-window",
    description: "Convierte tu carta y tu atención en una experiencia digital fácil de compartir y administrar.",
    features: [
      "Tienda digital personalizada y menú QR",
      "Catálogo organizado por categorías",
      "Carrito de pedidos por WhatsApp",
      "Reservas y solicitudes especiales online",
      "Promociones, descuentos y productos destacados",
      "Variantes y extras de productos",
      "Retiro, domicilio y consumo en local",
      "Horarios, apertura y cierre de la tienda",
    ],
  },
  {
    id: "operacion",
    title: "Gestión operativa",
    icon: "bi-kanban",
    description: "Centraliza el trabajo diario y entrega a cada persona las herramientas que necesita.",
    features: [
      "Dashboard administrativo",
      "Productos y categorías",
      "Pedidos manuales, seguimiento y estados",
      "Pantalla de cocina KDS",
      "Pedidos en preparación y listos",
      "Usuarios, roles y permisos",
      "Notificaciones de nuevos pedidos",
      "Gestión de turnos y bitácora de actividades",
    ],
  },
  {
    id: "metricas",
    title: "Métricas y análisis",
    icon: "bi-graph-up-arrow",
    description: "Lee el rendimiento del negocio con información comercial trazable desde el panel.",
    features: [
      "Estadísticas de ventas",
      "Productos más vendidos y más visitados",
      "Métricas diarias, semanales y mensuales",
      "Reportes comerciales e históricos",
      "Reportes descargables disponibles según el plan",
    ],
  },
  {
    id: "inteligencia",
    title: "Inteligencia comercial",
    icon: "bi-cpu",
    description: "Aprovecha el historial propio de cada establecimiento para descubrir patrones y oportunidades.",
    badge: "Exclusivo Full Pro",
    features: [
      "Recomendaciones de productos mediante KNN",
      "Venta cruzada con productos complementarios",
      "Segmentación de clientes mediante K-Means",
      "Análisis RFM: recencia, frecuencia y monto",
      "Identificación de clientes de alto valor y en riesgo",
      "Análisis de patrones de compra",
    ],
  },
  {
    id: "seguridad",
    title: "Seguridad y privacidad",
    icon: "bi-shield-check",
    description: "Protege la operación con límites claros entre establecimientos y accesos controlados.",
    features: [
      "Aislamiento de datos por establecimiento",
      "Control de acceso mediante roles y permisos",
      "Protección de datos personales",
      "Comunicaciones cifradas en producción",
      "Documentos legales versionados y registro de consentimiento",
      "Solicitudes de derechos con verificación y trazabilidad",
    ],
  },
];

const pasosMenly = [
  {
    titulo: "Crear tu restaurante",
    icono: "bi-shop",
    texto: "Configuramos la base de tu negocio, marca, datos y presencia inicial.",
  },
  {
    titulo: "Configurar menú",
    icono: "bi-card-list",
    texto: "Ordena categorías, productos, precios, fotos y disponibilidad.",
  },
  {
    titulo: "Compartir QR o enlace",
    icono: "bi-qr-code-scan",
    texto: "Publica tu menú en mesas, redes sociales, Google o tu sitio web.",
  },
  {
    titulo: "Recibir actividad",
    icono: "bi-graph-up-arrow",
    texto: "Empieza a recibir reservas, pedidos, solicitudes y datos útiles.",
  },
];

const planes = [
  {
    nombre: "Básico",
    slug: "basico",
    precio: "$24.990",
    texto: "Ideal para comenzar tu presencia digital.",
    url: "https://wa.me/56988424939?text=Hola%2C%20quiero%20informaci%C3%B3n%20sobre%20el%20Plan%20B%C3%A1sico%20de%20Menly",
    items: [
      "Tienda digital personalizada y menú QR",
      "Carrito de pedidos por WhatsApp",
      "Reservas online",
      "Gestión de menú, productos y categorías",
      "Estadísticas esenciales",
      "Configuración de la tienda",
    ],
  },
  {
    nombre: "Pro",
    slug: "pro",
    precio: "$39.990",
    texto: "Para restaurantes que quieren más control.",
    url: "https://wa.me/56988424939?text=Hola%2C%20quiero%20informaci%C3%B3n%20sobre%20el%20Plan%20Pro%20de%20Menly",
    items: [
      "Todo lo del plan Básico",
      "Gestión avanzada y registro manual de pedidos",
      "Seguimiento de pedidos y estados",
      "Pantalla de cocina KDS",
      "Métricas comerciales y reportes históricos",
      "Solicitudes especiales y notificaciones",
      "Usuarios, roles, permisos y bitácora",
    ],
  },
  {
    nombre: "Full Pro",
    slug: "full_pro",
    precio: "Consultar precio",
    texto: "Inteligencia comercial para crecer con los datos reales de tu restaurante.",
    destacado: true,
    badge: "Inteligencia comercial",
    url: "https://wa.me/56988424939?text=Hola%2C%20quiero%20informaci%C3%B3n%20sobre%20el%20Plan%20Full%20Pro%20de%20Menly",
    items: [
      "Todo lo del plan Pro",
      "Recomendaciones inteligentes de productos mediante Machine Learning",
      "Venta cruzada automatizada",
      "Segmentación inteligente de clientes",
      "Análisis RFM del comportamiento de compra",
      "Clientes de alto valor y clientes en riesgo",
      "Análisis de patrones de consumo",
    ],
  },
];

const disenoWeb = [
  {
    titulo: "Landing personalizada",
    icono: "bi-window-sidebar",
    texto: "Diseñamos una página alineada con la identidad de tu restaurante.",
  },
  {
    titulo: "Diseño Responsive",
    icono: "bi-display",
    texto: "Optimizada para celulares, tablets y escritorio.",
  },
  {
    titulo: "SEO",
    icono: "bi-search",
    texto: "Preparada para aparecer en Google.",
  },
  {
    titulo: "Dominio propio",
    icono: "bi-globe2",
    texto: "Publicación bajo un dominio profesional.",
  },
  {
    titulo: "Branding",
    icono: "bi-palette",
    texto: "Colores, fotografías y diseño coherentes con tu marca.",
  },
  {
    titulo: "Optimización móvil",
    icono: "bi-phone",
    texto: "Carga rápida y navegación pensada para dispositivos móviles.",
  },
];

const razonesMenly = [
  {
    icono: "bi-grid-1x2",
    titulo: "Todo en un solo lugar",
    texto: "Gestiona menú, pedidos, reservas, estadísticas y solicitudes desde un único panel.",
  },
  {
    icono: "bi-shop-window",
    titulo: "Pensado para restaurantes",
    texto: "No necesitas conocimientos técnicos para administrar tu restaurante.",
  },
  {
    icono: "bi-layers",
    titulo: "Escalable",
    texto: "Comienza con lo básico y activa nuevas funcionalidades cuando tu negocio crezca.",
  },
];

const preguntasFrecuentes = [
  ["¿Necesito instalar algo?", "No. Menly funciona desde el navegador, sin instalaciones complejas."],
  ["¿Funciona desde el celular?", "Sí. El panel y las páginas están pensados para usarse en celular, tablet y escritorio."],
  ["¿Puedo actualizar mi menú cuando quiera?", "Sí. Puedes editar productos, categorías, precios y disponibilidad desde el panel."],
  ["¿Puedo usar mi propio dominio?", "Sí. Los planes con landing personalizada pueden publicarse bajo un dominio profesional."],
  ["¿Cómo funcionan los pedidos por WhatsApp?", "El cliente arma su pedido y Menly prepara un resumen ordenado para enviarlo por WhatsApp."],
  ["¿Las reservas llegan en tiempo real?", "Las solicitudes quedan registradas para que puedas revisarlas, confirmarlas y gestionarlas."],
  ["¿Qué incluye el soporte?", "Incluye orientación inicial, ayuda de configuración y acompañamiento según el plan contratado."],
  ["¿Puedo cambiar de plan más adelante?", "Sí. Puedes partir con un plan y crecer cuando tu negocio necesite más herramientas."],
  ["¿Cómo solicito una demostración?", "Puedes solicitar una demo desde cualquier botón de contacto y coordinamos una revisión guiada."],
];

const demos = [
  {
    nombre: "María Ignacia — Dulcería de Autor",
    categoria: "Dulcería y banquetería",
    url: "https://dulceria-de-autor.menly.cl/",
    img: demoMariaIgnacia,
  },
  {
    nombre: "La Asesina Mata tu Hambre",
    categoria: "Comida rápida",
    url: "https://laasesina-matatuhambre.menly.cl/",
    img: demoLaAsesina,
  },
  {
    nombre: "Smash House",
    categoria: "Hamburguesería",
    url: "https://smash-house.menly.cl/",
    img: demoSmashHouse,
  },
];

import recursopizzeria from "../assets/recursopizzeria.png";
import recursopasteleria from "../assets/recursopasteleria.png";
import recursofoodtrucks from "../assets/recursofoodtrucks.png";
import recursobares from "../assets/recursobares.png";
import recursorestaurantes from "../assets/recursorestaurante.png";
const rubrosGastronomicos = [
  ["Cafeterías y Pastelerías","", recursopasteleria],
  ["Restaurantes","", recursorestaurantes],
  ["Food Trucks","", recursofoodtrucks],
  ["Pizzeria","", recursopizzeria],
  ["Bares","", recursobares],
];

const RUBROS_AUTOPLAY_MS = 3600;

const footerGroups = [
  {
    title: "Producto",
    links: [
      ["Funcionalidades", "#funciones"],
      ["Planes", "#planes"],
      ["Pantalla de cocina KDS", "#kds"],
      ["Inteligencia comercial", "#inteligencia-comercial"],
      ["Diseño web", "#diseno-web"],
    ],
  },
  {
    title: "Recursos",
    links: [
      ["Negocios que utilizan Menly", "#demos-web"],
      ["Preguntas frecuentes", "#preguntas-frecuentes"],
      ["Contacto", "#contacto"],
      ["Soporte", WHATSAPP_GENERAL],
    ],
  },
  {
    title: "Información legal",
    links: [
      ["Términos y condiciones", "/legal/menly/terminos"],
      ["Política de privacidad", "/legal/menly/privacidad"],
      ["Derechos sobre datos personales", "/legal/menly/derechos"],
      ["Política de cookies", "/legal/menly/cookies"],
      ["Contacto de privacidad", "/legal/menly/contacto-privacidad"],
    ],
  },
];

export default function SaberMas() {
  const [openFaq, setOpenFaq] = useState(null);
  const [activeFeature, setActiveFeature] = useState("ventas");
  const [activeRubro, setActiveRubro] = useState(0);
  const [isRubroInteracting, setIsRubroInteracting] = useState(false);
  const rubroDragStartX = useRef(null);
  const navigate = useNavigate();
  const activeFeatureGroup = featureGroups.find((group) => group.id === activeFeature) || featureGroups[0];

  const abrirPlan = () => {
    navigate("/planes");
  };
  const scrollToSection = (id) => {
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const cambiarRubro = (direction) => {
    setActiveRubro((current) => {
      const total = rubrosGastronomicos.length;
      return (current + direction + total) % total;
    });
  };

  const obtenerPosicionRubro = (index) => {
    const total = rubrosGastronomicos.length;
    let offset = index - activeRubro;

    if (offset > total / 2) offset -= total;
    if (offset < -total / 2) offset += total;

    return offset;
  };

  const iniciarArrastreRubro = (event) => {
    rubroDragStartX.current = event.clientX;
    setIsRubroInteracting(true);
  };

  const terminarArrastreRubro = (event) => {
    if (rubroDragStartX.current === null) {
      setIsRubroInteracting(false);
      return;
    }

    const deltaX = event.clientX - rubroDragStartX.current;

    if (Math.abs(deltaX) > 42) {
      cambiarRubro(deltaX < 0 ? 1 : -1);
    }

    rubroDragStartX.current = null;
    setIsRubroInteracting(false);
  };

  useEffect(() => {
    const previousTitle = document.title;
    const description = "Menly digitaliza negocios gastronómicos con tienda online, menú QR, pedidos, reservas, KDS, métricas e inteligencia comercial.";
    let metaDescription = document.querySelector('meta[name="description"]');
    const previousDescription = metaDescription?.getAttribute("content") || "";

    document.title = "Menly | Tienda digital, KDS, métricas e inteligencia comercial";
    if (!metaDescription) {
      metaDescription = document.createElement("meta");
      metaDescription.setAttribute("name", "description");
      document.head.appendChild(metaDescription);
    }
    metaDescription.setAttribute("content", description);

    return () => {
      document.title = previousTitle;
      if (metaDescription) metaDescription.setAttribute("content", previousDescription);
    };
  }, []);

  useEffect(() => {
    const sectionId = window.location.hash.replace(/^#/, "");
    if (!sectionId) return undefined;

    const frameId = window.requestAnimationFrame(() => {
      document.getElementById(sectionId)?.scrollIntoView({ block: "start" });
    });
    return () => window.cancelAnimationFrame(frameId);
  }, []);

  useEffect(() => {
    if (isRubroInteracting) return undefined;

    const rubrosAutoplay = window.setInterval(() => {
      cambiarRubro(1);
    }, RUBROS_AUTOPLAY_MS);

    return () => window.clearInterval(rubrosAutoplay);
  }, [isRubroInteracting]);

  return (
    <main className="saber-mas-page">
      <PublicNavbar />

      <section className="saber-hero" id="inicio">
        <div className="saber-hero__content">
          <span className="saber-kicker">Menly para restaurantes</span>
          <h1>Digitaliza tu restaurante con una experiencia web completa</h1>
          <p>
            Menly reúne sitio web, menú digital, pedidos por WhatsApp, reservas,
            solicitudes especiales y métricas en una plataforma pensada para negocios
            gastronómicos.
          </p>
          <button type="button" className="saber-primary-btn" onClick={abrirPlan}>
            Solicitar demo
          </button>
        </div>

        <div className="saber-hero__mockup" aria-label="Mockups de Menly">
          <img src={previewPanel} alt="Panel administrativo de Menly" />
          <img src={previewCarta} alt="Menú digital de Menly" />
          <img src={previewWeb} alt="Página web creada con Menly" />
        </div>
      </section>

      <section className="saber-section saber-functions-story" id="funciones">
        <div className="saber-section__heading">
          <span className="saber-kicker">Funciones</span>
          <h2>Menly convierte el caos operativo en un sistema simple</h2>
          <p>
            Antes de hablar de herramientas, hablemos de lo que pasa todos los días
            en un restaurante: mensajes dispersos, reservas sueltas, cartas
            desactualizadas y poca claridad para decidir.
          </p>
        </div>

        <div className="saber-problem-solution">
          <article className="saber-story-panel saber-story-panel--problems">
            <h3>¿Te suena familiar?</h3>
            <ul>
              {problemasSoluciones.map((item) => (
                <li key={item.problema}>
                  <i className="bi bi-x-circle-fill" aria-hidden="true"></i>
                  <span>{item.problema}</span>
                </li>
              ))}
            </ul>
          </article>

          <div className="saber-solution-mockup" aria-label="Dashboard de Menly resolviendo la gestión del restaurante">
            <div className="saber-solution-mockup__halo"></div>
            <img src={recursopersona} alt="Dashboard administrativo de Menly" />
            <div className="saber-solution-chip saber-solution-chip--top">
              <i className="bi bi-lightning-charge-fill" aria-hidden="true"></i>
              Gestión en vivo
            </div>
            <div className="saber-solution-chip saber-solution-chip--bottom">
              <i className="bi bi-check2-circle" aria-hidden="true"></i>
              Todo conectado
            </div>
          </div>

          <article className="saber-story-panel saber-story-panel--solutions">
            <h3>Con Menly, lo solucionas</h3>
            <ul>
              {problemasSoluciones.map((item) => (
                <li key={item.solucion}>
                  <i className="bi bi-check-circle-fill" aria-hidden="true"></i>
                  <span>{item.solucion}</span>
                </li>
              ))}
            </ul>
          </article>
        </div>

        <div className="saber-feature-suite">
          <div className="saber-section__heading saber-section__heading--center">
            <span className="saber-kicker">Todo lo que incluye Menly</span>
            <h2>Funciones diseñadas para vender, ordenar y medir mejor</h2>
          </div>

          <div className="saber-feature-categories" role="tablist" aria-label="Categorías de funcionalidades">
            {featureGroups.map((group) => (
              <button
                type="button"
                role="tab"
                aria-selected={activeFeature === group.id}
                className={activeFeature === group.id ? "is-active" : ""}
                key={group.id}
                onClick={() => setActiveFeature(group.id)}
              >
                <i className={`bi ${group.icon}`} aria-hidden="true"></i>
                <span>{group.title}</span>
                {group.badge && <small>{group.badge}</small>}
              </button>
            ))}
          </div>

          <article className="saber-feature-category-panel" role="tabpanel">
            <div className="saber-feature-category-panel__intro">
              <span><i className={`bi ${activeFeatureGroup.icon}`} aria-hidden="true"></i></span>
              <div>
                {activeFeatureGroup.badge && <small>{activeFeatureGroup.badge}</small>}
                <h3>{activeFeatureGroup.title}</h3>
                <p>{activeFeatureGroup.description}</p>
              </div>
            </div>
            <ul>
              {activeFeatureGroup.features.map((feature) => (
                <li key={feature}>
                  <i className="bi bi-check2-circle" aria-hidden="true"></i>
                  <span>{feature}</span>
                </li>
              ))}
            </ul>
          </article>
          </div>

        <div className="saber-timeline-block">
          <div className="saber-section__heading saber-section__heading--center">
            <span className="saber-kicker">Implementación</span>
            <h2>Así de fácil funciona Menly</h2>
          </div>

          <div className="saber-timeline" aria-label="Pasos para comenzar con Menly">
            {pasosMenly.map((paso, index) => (
              <article className="saber-timeline-step" key={paso.titulo}>
                <div className="saber-timeline-step__number">{index + 1}</div>
                <div className="saber-timeline-step__content">
                  <i className={`bi ${paso.icono}`} aria-hidden="true"></i>
                  <h3>{paso.titulo}</h3>
                  <p>{paso.texto}</p>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="saber-section saber-kds-section" id="kds">
        <div className="saber-kds-visual">
          <div className="saber-kds-visual__copy">
            <span className="saber-kicker">Pantalla de cocina KDS</span>
            <h2>Organiza tu cocina y controla cada pedido</h2>
            <p>
              Centraliza los pedidos de tu negocio en una pantalla de cocina, visualiza su estado y facilita la coordinación entre la recepción y la preparación.
            </p>
            <span className="saber-availability-badge">Disponible en Pro y Full Pro</span>
            <ul>
              {[
                "Visualización de pedidos pendientes",
                "Organización de pedidos en cocina",
                "Seguimiento de estados",
                "Actualización de pedidos",
                "Coordinación operativa",
              ].map((item) => (
                <li key={item}><i className="bi bi-check2" aria-hidden="true"></i>{item}</li>
              ))}
            </ul>
          </div>
          <figure>
            <img src={kdsReal} alt="Pantalla real del módulo de cocina KDS de Menly" loading="lazy" />
            <figcaption>Captura del módulo KDS actual. La disponibilidad depende de los permisos vigentes del establecimiento.</figcaption>
          </figure>
        </div>
      </section>

      <section className="saber-section saber-intelligence-section" id="inteligencia-comercial">
        <div className="saber-section__heading saber-section__heading--center">
          <span className="saber-kicker">Exclusivo Full Pro</span>
          <h2>Transforma tus pedidos en decisiones inteligentes</h2>
          <p>
            Menly analiza el comportamiento de compra para ayudarte a descubrir oportunidades comerciales y conocer mejor a tus clientes.
          </p>
        </div>
        <div className="saber-intelligence-grid">
          <article>
            <i className="bi bi-basket2" aria-hidden="true"></i>
            <h3>Recomendaciones inteligentes</h3>
            <p>Menly analiza los patrones de compra de cada establecimiento para sugerir productos complementarios directamente desde el carrito.</p>
          </article>
          <article>
            <i className="bi bi-people" aria-hidden="true"></i>
            <h3>Segmentación de clientes</h3>
            <p>Identifica diferentes grupos de clientes según su frecuencia de compra, gasto y última compra, facilitando la planificación de promociones y estrategias comerciales.</p>
          </article>
        </div>
        <p className="saber-intelligence-disclaimer">
          La disponibilidad y calidad de los resultados dependen de la cantidad y calidad del historial de compras de cada establecimiento.
        </p>
        <button type="button" className="saber-primary-btn" onClick={() => scrollToSection("planes")}>
          Conocer Full Pro
        </button>
      </section>

      <section className="saber-section saber-plans-section" id="planes">
        <div className="saber-section__heading saber-section__heading--center">
          <span className="saber-kicker">Planes</span>
          <h2>Planes que se adaptan a tu restaurante</h2>
          <p>
            Empieza con lo que necesitas y crece cuando tu negocio lo requiera.
          </p>
        </div>

        <div className="saber-plans-grid">
          {planes.map((plan) => (
            <article
              className={`saber-plan-card ${plan.destacado ? "is-featured" : ""}`}
              key={plan.nombre}
            >
              {plan.badge && <span className="saber-plan-badge">{plan.badge}</span>}
              <div className="saber-plan-card__head">
                <h3>Plan {plan.nombre}</h3>
                <p>{plan.texto}</p>
                <div className="saber-plan-price">
                  <span>{plan.precio}</span>
                  {!plan.precio.startsWith("Consultar") && <small>/mes</small>}
                </div>
              </div>
              <ul>
                {plan.items.map((item) => (
                  <li key={item}>
                    <i className="bi bi-check-circle-fill" aria-hidden="true"></i>
                    {item}
                  </li>
                ))}
              </ul>
              <a className="saber-primary-btn" href={plan.url} target="_blank" rel="noreferrer">
                Consultar plan
              </a>
            </article>
          ))}
        </div>
      </section>

      <section className="saber-section saber-web-design" id="diseno-web">
        <div className="saber-web-hero">
          <div className="saber-web-hero__copy">
            <span className="saber-kicker">DISEÑO WEB</span>
            <h2>Una landing profesional para hacer crecer tu restaurante.</h2>
            <p>
              Tu restaurante merece una presencia digital profesional. En Menly
              diseñamos páginas rápidas, modernas y optimizadas para convertir
              visitas en reservas, pedidos y nuevos clientes.
            </p>
            <button
              type="button"
              className="saber-primary-btn"
              onClick={() => scrollToSection("demos-web")}
            >
              Ver demos
            </button>
          </div>

          <div className="saber-design-grid">
            {disenoWeb.map((item) => (
              <article className="saber-design-card" key={item.titulo}>
                <span>
                  <i className={`bi ${item.icono}`} aria-hidden="true"></i>
                </span>
                <h3>{item.titulo}</h3>
                <p>{item.texto}</p>
              </article>
            ))}
          </div>
        </div>

        <div className="saber-business-block">
          <div className="saber-section__heading saber-section__heading--center">
            <span className="saber-kicker">Rubros</span>
            <h2>Hecho para cualquier negocio gastronómico</h2>
          </div>

          <div className="saber-business-grid">
            {rubrosGastronomicos.map(([nombre, , imagen], index) => {
              const coverflowPosition = obtenerPosicionRubro(index);

              return (
                <article
                  className={`saber-business-card ${coverflowPosition === 0 ? "is-active" : ""}`}
                  data-coverflow-position={coverflowPosition}
                  key={nombre}
                  onPointerDown={iniciarArrastreRubro}
                  onPointerUp={terminarArrastreRubro}
                  onPointerCancel={() => {
                    rubroDragStartX.current = null;
                    setIsRubroInteracting(false);
                  }}
                >
                  <img src={imagen} alt={`${nombre} con landing Menly`} loading="lazy" />
                  <div>
                    <h3>{nombre}</h3>
                  </div>
                </article>
              );
            })}

            <button
              type="button"
              className="saber-business-nav saber-business-nav--prev"
              aria-label="Ver rubro anterior"
              onClick={() => cambiarRubro(-1)}
              onPointerEnter={() => setIsRubroInteracting(true)}
              onPointerLeave={() => setIsRubroInteracting(false)}
            >
              <i className="bi bi-chevron-left" aria-hidden="true"></i>
            </button>
            <button
              type="button"
              className="saber-business-nav saber-business-nav--next"
              aria-label="Ver rubro siguiente"
              onClick={() => cambiarRubro(1)}
              onPointerEnter={() => setIsRubroInteracting(true)}
              onPointerLeave={() => setIsRubroInteracting(false)}
            >
              <i className="bi bi-chevron-right" aria-hidden="true"></i>
            </button>

            <div className="saber-business-dots" aria-label="Selector de rubros">
              {rubrosGastronomicos.map(([nombre], index) => (
                <button
                  type="button"
                  className={index === activeRubro ? "is-active" : ""}
                  key={nombre}
                  aria-label={`Ver ${nombre}`}
                  aria-current={index === activeRubro ? "true" : undefined}
                  onClick={() => setActiveRubro(index)}
                ></button>
              ))}
            </div>
          </div>
        </div>

        <DemosCoverflow demos={demos} />

      </section>

      <section className="saber-section saber-resources-section saber-section--band" id="recursos">
        <div className="saber-section__heading saber-section__heading--center">
          <span className="saber-kicker">Por qué elegir Menly</span>
          <h2>Una plataforma clara para operar y crecer</h2>
          <p>
            Sin testimonios inventados: preferimos mostrarte razones concretas para
            ordenar tu operación digital.
          </p>
        </div>

        <div className="saber-value-grid">
          {razonesMenly.map((razon) => (
            <article className="saber-value-card" key={razon.titulo}>
              <i className={`bi ${razon.icono}`} aria-hidden="true"></i>
              <h3>{razon.titulo}</h3>
              <p>{razon.texto}</p>
            </article>
          ))}
        </div>

        <div className="saber-faq-block" id="preguntas-frecuentes">
          <div className="saber-section__heading saber-section__heading--center">
            <span className="saber-kicker">Dudas frecuentes</span>
            <h2>Preguntas frecuentes</h2>
          </div>

          <div className="saber-faq-list">
            {preguntasFrecuentes.map(([pregunta, respuesta], index) => {
              const isOpen = openFaq === index;
              const panelId = `saber-faq-${index}`;

              return (
                <article className={`saber-faq-item ${isOpen ? "is-open" : ""}`} key={pregunta}>
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    aria-controls={panelId}
                    onClick={() => setOpenFaq(openFaq === index ? null : index)}
                  >
                    <span>{pregunta}</span>
                    <i className="bi bi-chevron-down" aria-hidden="true"></i>
                  </button>
                  <div className="saber-faq-panel" id={panelId}>
                    <p>{respuesta}</p>
                  </div>
                </article>
              );
            })}
          </div>
        </div>

      </section>

      <section className="saber-contact-cta" id="contacto">
        <div className="saber-contact-cta__copy">
          <span className="saber-kicker">Contacto</span>
          <h2>¿Listo para digitalizar tu negocio?</h2>
          <p>
            Solicita una demostración y descubre cómo Menly puede ayudarte a gestionar tu restaurante de forma más simple.
          </p>
        </div>

        <div className="saber-contact-cta__actions">
          <button type="button" className="saber-primary-btn" onClick={abrirPlan}>
            Solicitar demo gratuita
          </button>
          <a className="saber-secondary-action" href={WHATSAPP_GENERAL} target="_blank" rel="noreferrer">
            Hablar por WhatsApp
          </a>
        </div>
      </section>

      <footer className="saber-footer">
        <div className="saber-footer__brand">
          <img src={logoMenly} alt="Menly" />
          <div>
            <strong>Menly</strong>
            <p>© 2026 Menly. Todos los derechos reservados.</p>
            <small>Software para negocios gastronómicos.</small>
          </div>
        </div>

        <div className="saber-footer__groups">
          {footerGroups.map((group) => (
            <nav key={group.title} aria-label={group.title}>
              <strong>{group.title}</strong>
              {group.links.map(([label, href]) => (
                <a
                  key={href}
                  href={href}
                  target={href.startsWith("http") ? "_blank" : undefined}
                  rel={href.startsWith("http") ? "noreferrer" : undefined}
                >
                  {label}
                </a>
              ))}
            </nav>
          ))}
        </div>
      </footer>
    </main>
  );
}
