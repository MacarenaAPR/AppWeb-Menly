import { useEffect, useRef, useState } from "react";
import Menu from "../components/Menu";
import { useCallback } from "react";
import { useParams } from "react-router-dom";
import ReservaForm from "../components/ReservaForm";
import SolicitudEspecialForm from "../components/SolicitudEspecialForm";
import WhatsAppFloatingButton from "../components/WhatsAppFloatingButton";
import { apiFetch, BASE_URL } from "../Services/api";
import { getSlugFromHostname } from "../utils/getSlugFromHostname";
import {
  getOptimizedFormImageUrl,
  getOptimizedImageUrl,
  getOptimizedLogoUrl,
  resolveImageUrl,
} from "../utils/images";
import { GiFireBowl } from "react-icons/gi";
import { TiShoppingCart } from "react-icons/ti";
import { MdOutlineShoppingBag } from "react-icons/md";
import RestaurantPageLoader from "../components/RestaurantPageLoader";
import MaintenancePage from "../components/MaintenancePage";
import ProductoOpcionesSelector from "../components/ProductoOpcionesSelector";
import ProductPrice from "../components/ProductPrice";
import {
  calcularPrecioConfigurado,
  calcularPrecioConfiguradoOriginal,
  calcularPrecioOpciones,
  construirResumenOpciones,
  crearClaveCarrito,
  gruposPersonalizacion,
  obtenerIdsOpciones,
  validarPersonalizacion,
} from "../utils/productCustomization";
import { obtenerPreciosMinimos, obtenerPrecioEfectivo, obtenerPrecioOriginal } from "../utils/pricing";
import {
  MAX_CANTIDAD_POR_PRODUCTO,
  MENSAJE_MAX_CANTIDAD_POR_PRODUCTO,
} from "../constants/carrito";
import { loadEssentialResources } from "../utils/backendAvailability";
const CLOUDINARY_BASE = import.meta.env.VITE_CLOUDINARY_BASE;
const MENU_CACHE_TTL = 60 * 5 * 1000;

const upsertMetaTag = (selector, attributes) => {
  let meta = document.querySelector(selector);

  if (!meta) {
    meta = document.createElement("meta");
    document.head.appendChild(meta);
  }

  Object.entries(attributes).forEach(([key, value]) => {
    meta.setAttribute(key, value);
  });
};

const getAbsoluteUrl = (url) => {
  if (!url) return "";

  return new URL(url, window.location.origin).href;
};

const upsertLinkTag = (selector, attributes) => {
  let link = document.querySelector(selector);

  if (!link) {
    link = document.createElement("link");
    document.head.appendChild(link);
  }

  Object.entries(attributes).forEach(([key, value]) => {
    link.setAttribute(key, value);
  });
};

const upsertJsonLd = (id, data) => {
  let script = document.getElementById(id);

  if (!script) {
    script = document.createElement("script");
    script.type = "application/ld+json";
    script.id = id;
    document.head.appendChild(script);
  }

  script.textContent = JSON.stringify(data);
};

const getCachedMenu = (slug) => {
  try {
    const cached = localStorage.getItem(`menu_${slug}`);
    if (!cached) return null;

    const parsed = JSON.parse(cached);
    if (Date.now() - parsed.timestamp > MENU_CACHE_TTL) {
      localStorage.removeItem(`menu_${slug}`);
      return null;
    }

    return parsed.data;
  } catch {
    localStorage.removeItem(`menu_${slug}`);
    return null;
  }
};

const setCachedMenu = (slug, data) => {
  localStorage.setItem(
    `menu_${slug}`,
    JSON.stringify({
      timestamp: Date.now(),
      data,
    })
  );
};

const getCategoriasFromMenuResponse = (menuResponse) =>
  Array.isArray(menuResponse) ? menuResponse : menuResponse?.categorias || [];

const getRestauranteFlagsFromMenuResponse = (menuResponse) =>
  Array.isArray(menuResponse) ? {} : menuResponse?.restaurante || {};

const formatearHoraHorario = (hora) => {
  if (!hora) return "--:--";
  return String(hora).slice(0, 5);
};

const formatearHorarioPublico = (horario) => {
  if (!horario || horario.cerrado) return "Cerrado";

  return `${formatearHoraHorario(horario.hora_apertura)} - ${formatearHoraHorario(horario.hora_cierre)}`;
};

const generarClaveIdempotencia = () => {
  const cryptoApi = window.crypto;
  if (typeof cryptoApi?.randomUUID === "function") {
    return cryptoApi.randomUUID();
  }
  if (typeof cryptoApi?.getRandomValues !== "function") {
    throw new Error("El navegador no permite generar una clave segura para el pedido.");
  }

  const bytes = cryptoApi.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hexadecimal = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0"));
  return [
    hexadecimal.slice(0, 4).join(""),
    hexadecimal.slice(4, 6).join(""),
    hexadecimal.slice(6, 8).join(""),
    hexadecimal.slice(8, 10).join(""),
    hexadecimal.slice(10, 16).join(""),
  ].join("-");
};

const extraerMensajeApi = (valor) => {
  if (!valor) return "";
  if (typeof valor === "string") return valor;
  if (Array.isArray(valor)) {
    for (const item of valor) {
      const mensaje = extraerMensajeApi(item);
      if (mensaje) return mensaje;
    }
    return "";
  }
  if (typeof valor === "object") {
    const camposPrioritarios = [
      "message", "mensaje", "detail", "productos", "opciones", "carrito",
      "metodo_pago_id", "non_field_errors", "error",
    ];
    for (const campo of camposPrioritarios) {
      const mensaje = extraerMensajeApi(valor[campo]);
      if (mensaje) return mensaje;
    }
    for (const contenido of Object.values(valor)) {
      const mensaje = extraerMensajeApi(contenido);
      if (mensaje) return mensaje;
    }
  }
  return "";
};

export default function Home() {
  const { slug: routeSlug } = useParams();
  const hostnameSlug = getSlugFromHostname();
  const slug = hostnameSlug || routeSlug || "demo-menly";
  
  const [restaurante, setRestaurante] = useState(null);
  const [categorias, setCategorias] = useState([]);
  const [loading, setLoading] = useState(true);
  const [maintenanceMode, setMaintenanceMode] = useState(false);
  const [retryingConnection, setRetryingConnection] = useState(false);
  const [pageLoadError, setPageLoadError] = useState("");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [selectedPromotion, setSelectedPromotion] = useState(null);
  const [selectedPromotionVariantId, setSelectedPromotionVariantId] = useState("");
  const [selectedPromotionOptions, setSelectedPromotionOptions] = useState({});
  const [selectedGalleryImage, setSelectedGalleryImage] = useState(null);
  const [mensaje, setMensaje] = useState("");
  const [error, setError] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [solicitudMensaje, setSolicitudMensaje] = useState("");
  const [solicitudError, setSolicitudError] = useState("");
  const [solicitudEnviando, setSolicitudEnviando] = useState(false);
  const [restauranteInactivo, setRestauranteInactivo] = useState(null);
  const [carrito, setCarrito] = useState([]);
  const [recomendacionesCarrito, setRecomendacionesCarrito] = useState(null);
  const [recomendacionesLoading, setRecomendacionesLoading] = useState(false);
  const [pedidoMensaje, setPedidoMensaje] = useState("");
  const [pedidoError, setPedidoError] = useState("");
  const [pedidoEnviando, setPedidoEnviando] = useState(false);
  const [carritoAbierto, setCarritoAbierto] = useState(false);
  const [tipoEntregaPedido, setTipoEntregaPedido] = useState("");
  const [metodosPago, setMetodosPago] = useState([]);
  const [metodosPagoLoading, setMetodosPagoLoading] = useState(false);
  const [metodosPagoError, setMetodosPagoError] = useState("");
  const [metodoPagoId, setMetodoPagoId] = useState("");
  const [mostrarCarritoFlotante, setMostrarCarritoFlotante] = useState(false);
  const [cantidadPromocion, setCantidadPromocion] = useState(1);
  const [toastCarrito, setToastCarrito] = useState("");
  const [modalActivo, setModalActivo] = useState(null);
  const [tiendaCerradaModalCerrado, setTiendaCerradaModalCerrado] = useState(false);
  const [pedidoCerradoBackend, setPedidoCerradoBackend] = useState(null);
  const [destacadosIndex, setDestacadosIndex] = useState(0);
  const [destacadosPorVista, setDestacadosPorVista] = useState(3);
  const [destacadosOffset, setDestacadosOffset] = useState(0);
  const promocionesCarouselRef = useRef(null);
  const destacadosCarouselRef = useRef(null);
  const pedidoIntentoRef = useRef({ clave: "", firma: "" });
  const pedidoEnvioEnCursoRef = useRef(false);
  const availabilityCheckRef = useRef(false);

  const loadEssentialData = useCallback(async ({ initial = false } = {}) => {
    if (availabilityCheckRef.current || !slug) return;

    availabilityCheckRef.current = true;
    if (initial) setLoading(true);
    else setRetryingConnection(true);

    try {
      const availability = await loadEssentialResources([
        () => apiFetch(`/restaurantes/${slug}/?t=${Date.now()}`),
        () => apiFetch(`/menu/${slug}/?t=${Date.now()}`),
      ]);
      const { results } = availability;

      if (availability.type === "maintenance") {
        setMaintenanceMode(true);
        setPageLoadError("");
        return;
      }

      if (availability.type === "request-error") {
        const requestError = availability.error;
        const payload = requestError?.payload;

        setMaintenanceMode(false);
        if (requestError?.status === 403 && payload?.estado === "inactivo") {
          localStorage.removeItem(`menu_${slug}`);
          setRestauranteInactivo(payload);
          setPageLoadError("");
        } else {
          setPageLoadError("No pudimos encontrar la información de este restaurante.");
        }
        return;
      }

      const [dataRestaurante, dataMenu] = results.map((result) => result.value);

      if (
        !dataRestaurante ||
        typeof dataRestaurante !== "object" ||
        Array.isArray(dataRestaurante) ||
        !String(dataRestaurante?.nombre_empresa || "").trim() ||
        !dataMenu ||
        (typeof dataMenu !== "object" && !Array.isArray(dataMenu))
      ) {
        setMaintenanceMode(true);
        setPageLoadError("");
        return;
      }

      if (dataRestaurante?.estado === "inactivo" || dataMenu?.estado === "inactivo") {
        localStorage.removeItem(`menu_${slug}`);
        setRestauranteInactivo(dataRestaurante?.estado === "inactivo" ? dataRestaurante : dataMenu);
        setMaintenanceMode(false);
        setPageLoadError("");
        return;
      }

      setRestaurante({
        ...getRestauranteFlagsFromMenuResponse(dataMenu),
        ...dataRestaurante,
      });
      setCategorias(getCategoriasFromMenuResponse(dataMenu));
      setRestauranteInactivo(null);
      setMaintenanceMode(false);
      setPageLoadError("");
    } finally {
      availabilityCheckRef.current = false;
      setLoading(false);
      setRetryingConnection(false);
    }
  }, [slug]);

  useEffect(() => {
    // La carga inicial sincroniza el componente con dos recursos HTTP externos.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadEssentialData({ initial: true });
  }, [loadEssentialData]);

  useEffect(() => {
    if (!maintenanceMode) return undefined;

    const retryIntervalId = window.setInterval(() => {
      loadEssentialData();
    }, 30000);

    return () => window.clearInterval(retryIntervalId);
  }, [loadEssentialData, maintenanceMode]);

  const handleClickProducto = async (id) => {
    try {
      await apiFetch(`/productos/${id}/click/`, {
        method: "POST",
        retries: 0,
      });
    } catch {

    }
  };

  const getProductConditions = (producto) =>
    producto?.condiciones ||
    producto?.condicion ||
    producto?.terminos ||
    producto?.terminos_condiciones ||
    producto?.restricciones ||
    producto?.detalle_promocion ||
    "";

  const getVariantesActivas = (producto) =>
    (producto?.variantes || []).filter((variante) => variante.activo !== false);

  const renderPrecioProducto = (producto, className = "", as = "span") => {
    const precios = obtenerPreciosMinimos(producto);
    return (
      <ProductPrice
        producto={producto}
        precioOriginal={precios.original}
        precioEfectivo={precios.efectivo}
        desde={precios.tieneVariantes}
        className={className}
        as={as}
      />
    );
  };

  const hasProductImage = (producto) =>
    Boolean(producto?.imagen_url || producto?.imagen || producto?.foto_url || producto?.foto);

  const getProductImage = (producto, size = {}) => {
    const image =
      producto?.imagen_url ||
      producto?.imagen ||
      producto?.foto_url ||
      producto?.foto;

    if (!image) {
      if (restaurante?.logo_url) return logoOptimizado;

      return restaurante?.imgen_principal
        ? resolveImageUrl(restaurante.imgen_principal, CLOUDINARY_BASE, "/favicon.svg")
        : "/favicon.svg";
    }

    return getOptimizedImageUrl(image, {
      baseUrl: CLOUDINARY_BASE,
      fallbackImage: "/favicon.svg",
      width: size.width || 800,
      height: size.height || 600,
    });
  };

  const handlePromotionClick = (producto) => {
    handleClickProducto(producto.id);
    setCantidadPromocion(1);
    const variantes = (producto.variantes || []).filter((variante) => variante.activo !== false);
    setSelectedPromotionVariantId(variantes.length === 1 ? String(variantes[0].id) : "");
    setSelectedPromotionOptions({});
    setSelectedPromotion(producto);
  };

  const mostrarToastCarrito = (mensaje) => {
    setToastCarrito(mensaje);
    window.clearTimeout(window.menlyCartToastTimer);
    window.menlyCartToastTimer = window.setTimeout(() => {
      setToastCarrito("");
    }, 2600);
  };

  const agregarAlCarrito = (producto, cantidad = 1, variante = null, selecciones = {}) => {
    let maximoAlcanzado = false;
    const variantes = (producto.variantes || []).filter((item) => item.activo !== false);
    if (variantes.length > 0 && !variante) {
      mostrarToastCarrito("Selecciona una variante antes de agregar");
      return false;
    }
    const grupos = gruposPersonalizacion(producto);
    const validacion = validarPersonalizacion(grupos, selecciones);
    if (!validacion.valida) {
      mostrarToastCarrito(Object.values(validacion.errores)[0]);
      return false;
    }
    const opciones = obtenerIdsOpciones(grupos, selecciones);
    const gruposOpciones = construirResumenOpciones(grupos, selecciones);
    const precioBaseOriginal = obtenerPrecioOriginal(variante || producto);
    const precioBase = obtenerPrecioEfectivo(variante || producto);
    const precioOpciones = calcularPrecioOpciones(grupos, selecciones);
    const unitPrice = precioBase + precioOpciones;
    const lineId = crearClaveCarrito(producto.id, variante?.id ?? null, opciones);

    setPedidoMensaje("");
    setPedidoError("");
    setCarrito((items) => {
      const existente = items.find((item) => item.lineId === lineId);
      const cantidadSegura = Math.min(
        MAX_CANTIDAD_POR_PRODUCTO,
        Math.max(1, Number(cantidad) || 1)
      );
      maximoAlcanzado = Number(cantidad) > MAX_CANTIDAD_POR_PRODUCTO;

      if (existente) {
        const cantidadSolicitada = existente.cantidad + cantidadSegura;
        const nuevaCantidad = Math.min(
          MAX_CANTIDAD_POR_PRODUCTO,
          cantidadSolicitada
        );
        maximoAlcanzado = cantidadSolicitada > MAX_CANTIDAD_POR_PRODUCTO;

        return items.map((item) =>
          item.lineId === lineId
            ? { ...item, cantidad: nuevaCantidad }
            : item
        );
      }

      return [
        ...items,
        {
          producto_id: producto.id,
          variantId: variante?.id ?? null,
          variantName: variante?.nombre || "",
          opciones,
          gruposOpciones,
          precioBaseOriginal,
          porcentajeDescuento: producto.porcentaje_descuento,
          precioBase,
          precioOpciones,
          lineId,
          nombre: producto.nombre,
          unitPrice,
          cantidad: cantidadSegura,
        },
      ];
    });

    mostrarToastCarrito(
      maximoAlcanzado
        ? MENSAJE_MAX_CANTIDAD_POR_PRODUCTO
        : "Producto agregado al carrito"
    );
    return true;
  };

  const cambiarCantidadCarrito = (lineId, delta) => {
    if (
      delta < 0 &&
      carrito.length === 1 &&
      carrito[0].lineId === lineId &&
      carrito[0].cantidad <= 1
    ) {
      setMetodoPagoId("");
    }
    setCarrito((items) =>
      items
        .map((item) =>
          item.lineId === lineId
            ? {
                ...item,
                cantidad: Math.min(
                  MAX_CANTIDAD_POR_PRODUCTO,
                  item.cantidad + delta
                ),
              }
            : item
        )
        .filter((item) => item.cantidad > 0)
    );
  };

  const eliminarDelCarrito = (lineId) => {
    if (carrito.length === 1 && carrito[0].lineId === lineId) {
      setMetodoPagoId("");
    }
    setCarrito((items) => items.filter((item) => item.lineId !== lineId));
  };

  const totalCarrito = carrito.reduce(
    (total, item) => total + item.unitPrice * item.cantidad,
    0
  );
  const totalUnidadesCarrito = carrito.reduce((total, item) => total + item.cantidad, 0);
  const productosCarritoClave = Array.from(
    new Set(carrito.map((item) => Number(item.producto_id)).filter(Number.isInteger))
  ).sort((a, b) => a - b).join(",");
  const productosCatalogo = categorias.flatMap((categoria) => categoria.productos || []);
  const productosRecomendados = (recomendacionesCarrito?.products || [])
    .map((recomendado) => productosCatalogo.find(
      (producto) => Number(producto.id) === Number(recomendado.id)
    ))
    .filter(Boolean);

  const handlePedidoWhatsApp = async (e) => {
    e.preventDefault();
    if (pedidoEnviando || pedidoEnvioEnCursoRef.current) return;

    const form = e.currentTarget;
    const formData = new FormData(form);
    const data = {
      nombre_cliente: String(formData.get("nombre_cliente") || "").trim(),
      telefono_cliente: String(formData.get("telefono_cliente") || "").trim(),
      tipo_entrega: formData.get("tipo_entrega"),
      direccion_entrega: String(formData.get("direccion_entrega") || "").trim(),
      metodo_pago_id: metodoPagoId ? Number(metodoPagoId) : null,
      productos: carrito.map((item) => ({
        producto_id: item.producto_id,
        variante_id: item.variantId,
        cantidad: item.cantidad,
        opciones: item.opciones || [],
      })),
      acepta_privacidad: formData.get("acepta_privacidad") === "on",
    };

    setPedidoMensaje("");
    setPedidoError("");

    if (
      restaurante?.carrito_whatsapp_activo === true &&
      restaurante?.abierto_ahora === false
    ) {
      setPedidoError("Los pedidos estarán disponibles cuando la tienda esté abierta.");
      return;
    }

    if (carrito.length === 0) {
      setPedidoError("Agrega al menos un producto para enviar el pedido.");
      return;
    }

    if (!data.nombre_cliente || !data.telefono_cliente || !data.tipo_entrega) {
      setPedidoError("Completa tu nombre, teléfono y tipo de entrega.");
      return;
    }

    if (metodosPago.length > 0 && !data.metodo_pago_id) {
      setPedidoError("Selecciona un método de pago.");
      return;
    }

    if (data.tipo_entrega === "delivery" && !data.direccion_entrega) {
      setPedidoError("Debe ingresar una dirección para delivery.");
      return;
    }

    const firmaIntento = JSON.stringify(data);
    try {
      if (
        !pedidoIntentoRef.current.clave ||
        pedidoIntentoRef.current.firma !== firmaIntento
      ) {
        pedidoIntentoRef.current = {
          clave: generarClaveIdempotencia(),
          firma: firmaIntento,
        };
      }
    } catch (claveError) {
      setPedidoError(claveError.message);
      return;
    }

    pedidoEnvioEnCursoRef.current = true;
    setPedidoEnviando(true);

    try {
      const pedido = await apiFetch(`/pedidos-whatsapp/${slug}/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Idempotency-Key": pedidoIntentoRef.current.clave,
        },
        body: JSON.stringify(data),
        retries: 0,
      });

      const totalDefinitivo = Number(pedido.total ?? totalCarrito);
      const precioActualizado = totalDefinitivo !== totalCarrito;
      setPedidoMensaje(
        precioActualizado
          ? `Pedido guardado. El total definitivo se actualizó a $${totalDefinitivo.toLocaleString("es-CL")}.`
          : "Pedido guardado correctamente. Se abrirá WhatsApp para enviarlo.",
      );
      if (precioActualizado) {
        mostrarToastCarrito(`Total definitivo: $${totalDefinitivo.toLocaleString("es-CL")}`);
      }
      setCarrito([]);
      setCarritoAbierto(false);
      setTipoEntregaPedido("");
      setMetodoPagoId("");
      pedidoIntentoRef.current = { clave: "", firma: "" };
      form.reset();
      window.open(pedido.whatsapp_url, "_blank", "noopener,noreferrer");
    } catch (requestError) {
      if (
        requestError?.status === 409 &&
        requestError?.payload?.error === "restaurante_cerrado"
      ) {
        setPedidoCerradoBackend({
          message: requestError.payload.message,
          proximaApertura: requestError.payload.proxima_apertura || "",
        });
        setRestaurante((actual) => actual
          ? { ...actual, abierto_ahora: false }
          : actual
        );
        setTiendaCerradaModalCerrado(false);
        return;
      }

      setPedidoError(
        extraerMensajeApi(requestError?.payload) ||
        "No se pudo guardar el pedido. Intenta nuevamente.",
      );
    } finally {
      pedidoEnvioEnCursoRef.current = false;
      setPedidoEnviando(false);
    }
  };

  const renderBotonCarrito = (className = "") => (
    <button
      type="button"
      className={`cart-trigger ${className}`.trim()}
      onClick={() => setCarritoAbierto(true)}
      aria-label={`Abrir carrito, ${totalUnidadesCarrito} productos`}
    >
      <i aria-hidden="true"><TiShoppingCart /></i>
      <strong>{totalUnidadesCarrito}</strong>
    </button>
  );

  const handleReserva = async (e) => {
    e.preventDefault();
    if (enviando) return;

    const form = e.currentTarget;
    setMensaje("");
    setError("");
    setEnviando(true);

    const formData = new FormData(form);

    const data = {
      nombre_cliente: formData.get("nombre_cliente"),
      telefono: formData.get("telefono"),
      email: formData.get("email"),
      fecha: formData.get("fecha"),
      hora: formData.get("hora"),
      cantidad_personas: Number(formData.get("cantidad_personas")),
      mensaje: formData.get("mensaje") || "",
      acepta_privacidad: formData.get("acepta_privacidad") === "on",
    };

    try {
      await apiFetch(`/reservas/${slug}/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(data),
        retries: 0,
      });

      setMensaje("Reserva enviada correctamente. Te contactaremos para confirmar.");
      form.reset();
    } catch (requestError) {
      const apiMessage =
        requestError?.payload?.error ||
        requestError?.payload?.detail ||
        "No se pudo enviar la reserva. Intenta nuevamente.";
      setError(apiMessage);
    } finally {
      setEnviando(false);
    }
  };

  const handleSolicitudEspecial = async (e) => {
    e.preventDefault();
    if (solicitudEnviando) return;

    const form = e.currentTarget;
    const formData = new FormData(form);

    setSolicitudMensaje("");
    setSolicitudError("");

    const data = {
      restaurante_id: restaurante?.id,
      nombre: String(formData.get("nombre") || "").trim(),
      apellido: String(formData.get("apellido") || "").trim(),
      fecha_evento: formData.get("fecha_evento"),
      telefono_contacto: String(formData.get("telefono_contacto") || "").trim(),
      email_contacto: String(formData.get("email_contacto") || "").trim(),
      descripcion_solicitud: String(formData.get("descripcion_solicitud") || "").trim(),
      acepta_privacidad: formData.get("acepta_privacidad") === "on",
    };

    const camposRequeridos = [
      "nombre",
      "apellido",
      "fecha_evento",
      "telefono_contacto",
      "email_contacto",
      "descripcion_solicitud",
    ];
    const campoVacio = camposRequeridos.some((field) => !data[field]);

    if (!data.restaurante_id) {
      setSolicitudError("No se pudo identificar el restaurante. Recarga la página e intenta nuevamente.");
      return;
    }

    if (campoVacio) {
      setSolicitudError("Completa todos los campos para enviar la solicitud.");
      return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email_contacto)) {
      setSolicitudError("Ingresa un email válido.");
      return;
    }

    setSolicitudEnviando(true);

    try {
      await apiFetch(`/solicitudes-especiales/${slug}/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(data),
        retries: 0,
      });

      setSolicitudMensaje("Solicitud enviada. El restaurante se pondrá en contacto contigo.");
      form.reset();
    } catch (requestError) {
      const apiMessage =
        requestError?.payload?.error ||
        requestError?.payload?.detail ||
        "Error al enviar la solicitud.";
      setSolicitudError(apiMessage);
    } finally {
      setSolicitudEnviando(false);
    }
  };

  const getCategoryName = (cat) => cat?.categoria || cat?.nombre || "";
  const normalizeText = (value = "") =>
    String(value)
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .trim();
  const isFeaturedProduct = (producto) =>
    producto?.destacado === true ||
    producto?.destacado === "true" ||
    producto?.destacado === 1 ||
    producto?.destacado === "1";
  const isPromotionCategory = (cat) =>
    normalizeText(getCategoryName(cat)) === "promociones";

  const categoriaPromociones = categorias.find(isPromotionCategory);

  const promociones = (categoriaPromociones?.productos || []).filter(isFeaturedProduct);

  const productosDestacados = categorias
    .filter((cat) => !isPromotionCategory(cat))
    .flatMap((cat) =>
      (cat?.productos || [])
        .filter(isFeaturedProduct)
        .map((producto) => ({
          ...producto,
          categoriaNombre: getCategoryName(cat) || "Sin categoría",
        }))
    );
  const destacadosVisibles = Math.min(Math.max(productosDestacados.length, 1), destacadosPorVista);
  const destacadosConCarrusel = productosDestacados.length > 3;
  const destacadosMaxIndex = Math.max(0, productosDestacados.length - destacadosVisibles);

  const imagenesRestaurante = (restaurante?.imagenes || [])
    .filter((imagen) => Boolean(imagen?.url))
    .sort((a, b) => (a?.orden || 0) - (b?.orden || 0));

  const logoOptimizado = getOptimizedLogoUrl(restaurante?.logo_url, {
    baseUrl: CLOUDINARY_BASE,
    fallbackImage: "",
    width: 800,
  });
  const imagenPrincipalOriginal = resolveImageUrl(
    restaurante?.imgen_principal,
    CLOUDINARY_BASE,
    ""
  );
  const imagenFormularioOptimizada = getOptimizedFormImageUrl(restaurante?.imgen_form, {
    baseUrl: CLOUDINARY_BASE,
    fallbackImage: "/img/default.jpg",
    width: 1200,
  });
  const tieneImagenFormulario = Boolean(restaurante?.imgen_form && imagenFormularioOptimizada);
  const imagenSobreNosotrosOptimizadaTheme7 = getOptimizedFormImageUrl(restaurante?.imgen_form, {
    baseUrl: CLOUDINARY_BASE,
    fallbackImage: "",
    width: 1200,
  });
  const imagenHeroIzquierda = imagenPrincipalOriginal || (
    imagenesRestaurante[0]?.url
      ? getOptimizedImageUrl(imagenesRestaurante[0].url, {
      baseUrl: CLOUDINARY_BASE,
      fallbackImage: "/favicon.svg",
      width: 1000,
      height: 900,
      })
      : logoOptimizado || "/favicon.svg"
  );
  const fuenteHeroDerecha = imagenesRestaurante[0]?.url || restaurante?.imgen_principal;
  const imagenHeroDerechaOptimizada = fuenteHeroDerecha
    ? getOptimizedImageUrl(fuenteHeroDerecha, {
        baseUrl: CLOUDINARY_BASE,
        fallbackImage: imagenHeroIzquierda || "/favicon.svg",
        width: 1000,
        height: 900,
      })
    : imagenPrincipalOriginal || logoOptimizado || "/favicon.svg";

  useEffect(() => {
    if (BASE_URL) {
      try {
        const apiOrigin = new URL(BASE_URL, window.location.origin).origin;
        upsertLinkTag(`link[rel="preconnect"][href="${apiOrigin}"]`, {
          rel: "preconnect",
          href: apiOrigin,
        });
      } catch {
        // Invalid API URL is handled by apiFetch when requests are made.
      }
    }

    if (CLOUDINARY_BASE) {
      try {
        const cloudinaryOrigin = new URL(CLOUDINARY_BASE, window.location.origin).origin;
        upsertLinkTag(`link[rel="preconnect"][href="${cloudinaryOrigin}"]`, {
          rel: "preconnect",
          href: cloudinaryOrigin,
        });
      } catch {
        // Optional optimization only.
      }
    }
  }, []);

  useEffect(() => {
    if (!restaurante?.nombre_empresa) return;

    const nombre = restaurante.nombre_empresa;
    const descripcion =
      restaurante.descripcion ||
      `Revisa el menú de ${nombre}, descubre nuestros platos y realiza tu reserva online.`;
    const ogImage = getAbsoluteUrl(
      logoOptimizado || imagenPrincipalOriginal || "/favicon.svg"
    );

    document.title = `${nombre} | Menú Digital`;

    upsertMetaTag('meta[name="description"]', {
      name: "description",
      content: descripcion,
    });
    upsertMetaTag('meta[property="og:title"]', {
      property: "og:title",
      content: `${nombre} | Menú Digital`,
    });
    upsertMetaTag('meta[property="og:description"]', {
      property: "og:description",
      content: descripcion,
    });
    upsertMetaTag('meta[property="og:image"]', {
      property: "og:image",
      content: ogImage,
    });
    upsertMetaTag('meta[property="og:url"]', {
      property: "og:url",
      content: window.location.href,
    });
    upsertMetaTag('meta[property="og:type"]', {
      property: "og:type",
      content: "restaurant",
    });
    upsertMetaTag('meta[name="twitter:card"]', {
      name: "twitter:card",
      content: "summary_large_image",
    });
    upsertMetaTag('meta[name="twitter:title"]', {
      name: "twitter:title",
      content: `${nombre} | Menú Digital`,
    });
    upsertMetaTag('meta[name="twitter:description"]', {
      name: "twitter:description",
      content: descripcion,
    });
    upsertMetaTag('meta[name="twitter:image"]', {
      name: "twitter:image",
      content: ogImage,
    });
    upsertLinkTag('link[rel="canonical"]', {
      rel: "canonical",
      href: window.location.href.split("#")[0],
    });
    upsertJsonLd("menly-restaurant-jsonld", {
      "@context": "https://schema.org",
      "@type": "Restaurant",
      name: nombre,
      description: descripcion,
      image: ogImage,
      address: `${restaurante.direccion || ""}, ${restaurante.ciudad || ""}`.trim(),
      telephone: restaurante.telefono || restaurante.whatsapp || "",
      url: window.location.href.split("#")[0],
      servesCuisine: "Restaurant",
      hasMenu: `${window.location.href.split("#")[0]}#menu`,
    });
  }, [imagenPrincipalOriginal, logoOptimizado, restaurante]);

  useEffect(() => {
    if (restaurante && restaurante.delivery_activo !== true && tipoEntregaPedido === "delivery") {
      setTipoEntregaPedido("");
    }
  }, [restaurante, tipoEntregaPedido]);

  useEffect(() => {
    setTiendaCerradaModalCerrado(false);
  }, [slug]);

  useEffect(() => {
    const carritoCerrado =
      restaurante?.carrito_whatsapp_activo === true &&
      restaurante?.abierto_ahora === false;

    if (!carritoCerrado) return;

    setCarrito([]);
    setCarritoAbierto(false);
    setTipoEntregaPedido("");
    setMetodoPagoId("");
    setPedidoMensaje("");
    setPedidoError("");
  }, [restaurante]);

  useEffect(() => {
    if (
      restaurante?.carrito_whatsapp_activo === true &&
      restaurante?.abierto_ahora === false
    ) {
      return undefined;
    }

    setTiendaCerradaModalCerrado(false);
  }, [restaurante?.carrito_whatsapp_activo, restaurante?.abierto_ahora]);

  useEffect(() => {
    const startAutoScroll = (carousel, delay) => {
      if (!carousel) return null;

      return setInterval(() => {
        const reachedEnd =
          carousel.scrollLeft + carousel.clientWidth >= carousel.scrollWidth - 8;

        carousel.scrollTo({
          left: reachedEnd ? 0 : carousel.scrollLeft + carousel.clientWidth,
          behavior: "smooth",
        });
      }, delay);
    };

    const promocionesTimer =
      promociones.length > 1
        ? startAutoScroll(promocionesCarouselRef.current, 10000)
        : null;

    return () => {
      if (promocionesTimer) clearInterval(promocionesTimer);
    };
  }, [promociones.length]);

  useEffect(() => {
    const actualizarDestacadosPorVista = () => {
      if (window.innerWidth <= 640) {
        setDestacadosPorVista(1);
        return;
      }

      if (window.innerWidth <= 900) {
        setDestacadosPorVista(2);
        return;
      }

      setDestacadosPorVista(3);
    };

    actualizarDestacadosPorVista();
    window.addEventListener("resize", actualizarDestacadosPorVista);

    return () => {
      window.removeEventListener("resize", actualizarDestacadosPorVista);
    };
  }, []);

  useEffect(() => {
    setDestacadosIndex((actual) => Math.min(actual, destacadosMaxIndex));
  }, [destacadosMaxIndex]);

  useEffect(() => {
    const actualizarOffsetDestacados = () => {
      const carousel = destacadosCarouselRef.current;
      const track = carousel?.querySelector(".featured-track");
      const slide = carousel?.querySelector(".featured-slide");

      if (!track || !slide) {
        setDestacadosOffset(0);
        return;
      }

      const gap = Number.parseFloat(window.getComputedStyle(track).gap) || 0;
      const slideWidth = slide.getBoundingClientRect().width;
      setDestacadosOffset(destacadosIndex * (slideWidth + gap));
    };

    actualizarOffsetDestacados();
    window.addEventListener("resize", actualizarOffsetDestacados);

    return () => {
      window.removeEventListener("resize", actualizarOffsetDestacados);
    };
  }, [destacadosIndex, destacadosVisibles, productosDestacados.length]);

  useEffect(() => {
    if (!destacadosConCarrusel) return undefined;

    const destacadosTimer = setInterval(() => {
      setDestacadosIndex((actual) => (
        actual >= destacadosMaxIndex
          ? 0
          : Math.min(actual + destacadosVisibles, destacadosMaxIndex)
      ));
    }, 8000);

    return () => clearInterval(destacadosTimer);
  }, [destacadosConCarrusel, destacadosMaxIndex, destacadosVisibles]);

  useEffect(() => {
    if (!selectedPromotion) return undefined;

    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        setSelectedPromotion(null);
      }
    };

    document.body.classList.add("modal-open");
    window.addEventListener("keydown", handleKeyDown);

    return () => {
      document.body.classList.remove("modal-open");
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [selectedPromotion]);

  useEffect(() => {
    const handleScroll = () => {
      setMostrarCarritoFlotante(window.scrollY > 96);
    };

    handleScroll();
    window.addEventListener("scroll", handleScroll, { passive: true });

    return () => {
      window.removeEventListener("scroll", handleScroll);
    };
  }, []);

  useEffect(() => {
    if (!carritoAbierto) return undefined;

    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        setCarritoAbierto(false);
      }
    };

    document.body.classList.add("modal-open");
    window.addEventListener("keydown", handleKeyDown);

    return () => {
      document.body.classList.remove("modal-open");
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [carritoAbierto]);

  useEffect(() => {
    if (!carritoAbierto || !slug) return undefined;

    let cancelado = false;
    const cargarMetodosPago = async () => {
      setMetodosPagoLoading(true);
      setMetodosPagoError("");
      try {
        const data = await apiFetch(
          `/public/restaurantes/${slug}/metodos-pago/`,
          { retries: 0 }
        );
        if (cancelado) return;
        const disponibles = Array.isArray(data) ? data : [];
        setMetodosPago(disponibles);
        setMetodoPagoId((actual) =>
          disponibles.some((metodo) => String(metodo.id) === String(actual))
            ? actual
            : ""
        );
      } catch {
        if (cancelado) return;
        setMetodosPago([]);
        setMetodoPagoId("");
        setMetodosPagoError("No pudimos cargar los métodos de pago.");
      } finally {
        if (!cancelado) setMetodosPagoLoading(false);
      }
    };

    cargarMetodosPago();
    return () => {
      cancelado = true;
    };
  }, [carritoAbierto, slug]);

  useEffect(() => {
    if (!carritoAbierto || !slug || !productosCarritoClave || restaurante?.ml_habilitado !== true) return undefined;

    let cancelado = false;
    const timeoutId = window.setTimeout(async () => {
      setRecomendacionesLoading(true);
      try {
        const data = await apiFetch(
          `/public/restaurantes/${slug}/recomendaciones/?products=${encodeURIComponent(productosCarritoClave)}`,
          { retries: 0 }
        );
        if (!cancelado) setRecomendacionesCarrito(data);
      } catch {
        if (!cancelado) setRecomendacionesCarrito(null);
      } finally {
        if (!cancelado) setRecomendacionesLoading(false);
      }
    }, 180);

    return () => {
      cancelado = true;
      window.clearTimeout(timeoutId);
    };
  }, [carritoAbierto, productosCarritoClave, restaurante?.ml_habilitado, slug]);

  useEffect(() => {
    if (!modalActivo) return undefined;

    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        setModalActivo(null);
      }
    };

    document.body.classList.add("modal-open");
    window.addEventListener("keydown", handleKeyDown);

    return () => {
      document.body.classList.remove("modal-open");
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [modalActivo]);

  useEffect(() => {
    const modalVisible =
      restaurante?.carrito_whatsapp_activo === true &&
      restaurante?.abierto_ahora === false &&
      !tiendaCerradaModalCerrado;

    if (!modalVisible) return undefined;

    document.body.classList.add("modal-open");

    return () => {
      document.body.classList.remove("modal-open");
    };
  }, [restaurante?.carrito_whatsapp_activo, restaurante?.abierto_ahora, tiendaCerradaModalCerrado]);

  useEffect(() => {
    document.body.classList.toggle("mobile-nav-open", mobileNavOpen);

    return () => {
      document.body.classList.remove("mobile-nav-open");
    };
  }, [mobileNavOpen]);

  if (loading) {
    return <RestaurantPageLoader logoUrl={logoOptimizado} />;
  }

  if (maintenanceMode) {
    return (
      <MaintenancePage
        onRetry={() => loadEssentialData()}
        retrying={retryingConnection}
      />
    );
  }

  if (!slug) {
    return (
      <div className="page-shell inactive-restaurant-screen">
        <section className="inactive-restaurant-card">
          <span className="inactive-restaurant-kicker">Menú no disponible</span>
          <h1>No encontramos un restaurante para este dominio.</h1>
          <p>
            Ingresa desde el subdominio asignado a tu restaurante o usa un enlace válido.
          </p>
        </section>
      </div>
    );
  }

  if (restauranteInactivo) {
    return (
      <div className="page-shell inactive-restaurant-screen">
        <section className="inactive-restaurant-card">
          <span className="inactive-restaurant-kicker">Menú temporalmente no disponible</span>
          <h1>Este restaurante se encuentra temporalmente inactivo.</h1>
          <p>
            El propietario debe regularizar su suscripción para volver a activar el menú digital.
          </p>
          <small>{restauranteInactivo.detalle}</small>
        </section>
      </div>
    );
  }

  if (pageLoadError) {
    return (
      <div className="page-shell inactive-restaurant-screen">
        <section className="inactive-restaurant-card">
          <span className="inactive-restaurant-kicker">Menú no disponible</span>
          <h1>{pageLoadError}</h1>
          <p>Comprueba que el enlace del restaurante sea correcto e intenta nuevamente.</p>
          <button type="button" onClick={() => loadEssentialData()} disabled={retryingConnection}>
            {retryingConnection ? "Comprobando…" : "Reintentar"}
          </button>
        </section>
      </div>
    );
  }

  const allowedThemes = ["theme_1", "theme_2", "theme_3", "theme_4", "theme_5", "theme_6", "theme_7", "theme_8", "theme_9"];
  const themeClass = allowedThemes.includes(restaurante?.theme_color)
    ? restaurante.theme_color
    : "theme_9";
  const usesThemeFiveLayout = themeClass === "theme_5";
  const usesThemeSevenHeroLayout = themeClass === "theme_7";
  const usesThemeNineHeroLayout = themeClass === "theme_8" || themeClass === "theme_9";
  const usesBottomHeroFeatures = usesThemeFiveLayout || usesThemeSevenHeroLayout || usesThemeNineHeroLayout;
  const heroBadgeText = String(restaurante?.slogan || "").trim();
  const reservasActivas = Boolean(restaurante?.reservas_activas);
  const solicitudesEspecialesActivas = Boolean(restaurante?.solicitudes_especiales_activas);
  const mostrarSeccionAcciones = reservasActivas || solicitudesEspecialesActivas;
  const cantidadAcciones = Number(reservasActivas) + Number(solicitudesEspecialesActivas);
  const claseAcciones =
    cantidadAcciones === 1
      ? "reservation-showcase reservation-showcase--una"
      : "reservation-showcase reservation-showcase--dos";
  const carritoWhatsappActivo = restaurante?.carrito_whatsapp_activo === true;
  const mlHabilitado = restaurante?.ml_habilitado === true;
  const deliveryActivo = restaurante?.delivery_activo === true;
  const descripcionRestaurante = String(
    restaurante?.sobre_nosotros || restaurante?.descripcion || ""
  ).trim();
  const horariosRestaurante = Array.isArray(restaurante?.horarios)
    ? restaurante.horarios
    : [];
  const ubicacionRestaurante = [restaurante?.direccion, restaurante?.ciudad]
    .filter(Boolean)
    .join(", ");
  const telefonoRestaurante = restaurante?.telefono || restaurante?.whatsapp || "";
  const tieneRedesRestaurante = Boolean(
    restaurante?.facebook || restaurante?.instagram || restaurante?.whatsapp
  );
  const tieneInformacionRestaurante = Boolean(
    horariosRestaurante.length || ubicacionRestaurante || telefonoRestaurante || tieneRedesRestaurante
  );
  const imagenSobreNosotrosTheme7 =
    imagenSobreNosotrosOptimizadaTheme7 || logoOptimizado || "/img/default.jpg";
  const imagenSobreNosotrosEsLogoTheme7 =
    Boolean(logoOptimizado) && imagenSobreNosotrosTheme7 === logoOptimizado;
  const mensajeHero = String(
    restaurante?.mensaje_bienvenida || restaurante?.descripcion || ""
  ).trim();
  const nombreRestauranteTheme7 = String(restaurante?.nombre_empresa || "").trim();
  const palabrasNombreTheme7 = usesThemeSevenHeroLayout
    ? nombreRestauranteTheme7.split(/\s+/).filter(Boolean)
    : [];
  // Theme 7 usa la última palabra como firma sólo en nombres de 3+ palabras.
  const nombrePrincipalTheme7 = palabrasNombreTheme7.length >= 3
    ? palabrasNombreTheme7.slice(0, -1).join(" ")
    : nombreRestauranteTheme7;
  const nombreSecundarioTheme7 = palabrasNombreTheme7.length >= 3
    ? palabrasNombreTheme7.at(-1)
    : "";
  const heroFeatures = usesThemeFiveLayout ? (
    <div
      className="hero-features hero-features-theme-5"
      aria-label="Servicios del restaurante"
    >
      <div className="hero-feature">
        <i className="bi bi-cup-hot" aria-hidden="true"></i>
        <span>Coffee Break</span>
      </div>
      <div className="hero-feature">
        <i className="bi bi-cookie" aria-hidden="true"></i>
        <span>Banquetería</span>
      </div>
      <div className="hero-feature">
        <i className="bi bi-cake2" aria-hidden="true"></i>
        <span>Dulcería</span>
      </div>
      <div className="hero-feature">
        <i className="bi bi-calendar-event" aria-hidden="true"></i>
        <span>Eventos</span>
      </div>
    </div>
  ) : (
    <div
      className={`hero-features${usesThemeSevenHeroLayout ? " hero-features-theme-7" : ""}${usesThemeNineHeroLayout ? " hero-features-theme-9" : ""}`}
      aria-label="Características del restaurante"
    >
      <div className="hero-feature">
        <i className="bi bi-basket2" aria-hidden="true"></i>
        <span>Ingredientes frescos</span>
      </div>
      <div className="hero-feature">
        <i className="bi bi-person-workspace" aria-hidden="true"></i>
        <span>Preparado al momento</span>
      </div>
      <div className="hero-feature">
        <i className="bi bi-fire" aria-hidden="true"></i>
        <span>Sabor casero</span>
      </div>
      {!usesThemeSevenHeroLayout && carritoWhatsappActivo && deliveryActivo && (
        <div className="hero-feature">
          <i className="bi bi-bicycle" aria-hidden="true"></i>
          <span>Delivery</span>
        </div>
      )}
      <div className="hero-feature">
        <i className="bi bi-lightning-charge" aria-hidden="true"></i>
        <span>Atención rápida</span>
      </div>
    </div>
  );
  const tiendaCerradaConCarrito =
    carritoWhatsappActivo && restaurante?.abierto_ahora === false;
  const carritoDisponible = carritoWhatsappActivo && !tiendaCerradaConCarrito;
  const variantesPromocion = getVariantesActivas(selectedPromotion);
  const variantePromocionSeleccionada = variantesPromocion.find(
    (variante) => String(variante.id) === String(selectedPromotionVariantId),
  ) || null;
  const gruposPromocion = gruposPersonalizacion(selectedPromotion);
  const validacionPromocion = validarPersonalizacion(
    gruposPromocion,
    selectedPromotionOptions,
  );
  const precioPromocionConfigurada = selectedPromotion
    ? calcularPrecioConfigurado(
      selectedPromotion,
      variantePromocionSeleccionada,
      selectedPromotionOptions,
    )
    : 0;
  const precioPromocionConfiguradaOriginal = selectedPromotion
    ? calcularPrecioConfiguradoOriginal(
      selectedPromotion,
      variantePromocionSeleccionada,
      selectedPromotionOptions,
    )
    : 0;
  const mostrarModalTiendaCerrada =
    tiendaCerradaConCarrito && !tiendaCerradaModalCerrado;
  const destacadosClase = [
    "featured-carousel",
    destacadosConCarrusel ? "is-carousel" : "is-static",
    `featured-count-${destacadosVisibles}`,
  ].join(" ");
  const themeFiveFeaturedItems = usesThemeFiveLayout
    ? [
        ...promociones.map((producto) => ({ producto, tipo: "promocion" })),
        ...productosDestacados.map((producto) => ({ producto, tipo: "destacado" })),
      ]
    : [];
  const usesThemeFiveEditorialFeatured =
    usesThemeFiveLayout &&
    themeFiveFeaturedItems.length > 0 &&
    themeFiveFeaturedItems.length <= 2;

  const abrirModalAccion = (tipo) => {
    setMobileNavOpen(false);
    setModalActivo(tipo);
  };

  const moverDestacados = (direccion) => {
    setDestacadosIndex((actual) => {
      const siguiente = actual + direccion * destacadosVisibles;

      if (siguiente < 0) return destacadosMaxIndex;
      if (siguiente > destacadosMaxIndex) return 0;
      return siguiente;
    });
  };

  const detallesRestaurante = (
    <div className="restaurant-details-column">
      {(!usesThemeSevenHeroLayout || imagenesRestaurante.length > 0) && (
        <section
          className="gallery-panel"
          id={usesThemeSevenHeroLayout ? "galeria" : undefined}
          aria-label="Galería del restaurante"
        >
          <h2>Galería</h2>
          <div className="gallery-grid">
            {imagenesRestaurante.length > 0 ? (
              <div className="gallery-track">
                <div className="gallery-group">
                  {imagenesRestaurante.map((imagen, index) => (
                    <button
                      key={imagen.id || imagen.url || index}
                      type="button"
                      className="gallery-card"
                      onClick={() => setSelectedGalleryImage(imagen)}
                      aria-label={`Ampliar ${imagen.label || `imagen ${index + 1}`}`}
                    >
                      <img
                        src={getOptimizedImageUrl(imagen.url, {
                          baseUrl: CLOUDINARY_BASE,
                          width: 520,
                          height: 390,
                        })}
                        alt={imagen.label || `Imagen ${index + 1} de ${restaurante?.nombre_empresa || "restaurante"}`}
                        loading="lazy"
                        width="520"
                        height="390"
                      />
                    </button>
                  ))}
                </div>

                <div className="gallery-group" aria-hidden="true">
                  {imagenesRestaurante.map((imagen, index) => (
                    <button
                      key={`gallery-copy-${imagen.id || imagen.url || index}`}
                      type="button"
                      className="gallery-card"
                      tabIndex="-1"
                      onClick={() => setSelectedGalleryImage(imagen)}
                    >
                      <img
                        src={getOptimizedImageUrl(imagen.url, {
                          baseUrl: CLOUDINARY_BASE,
                          width: 520,
                          height: 390,
                        })}
                        alt=""
                        loading="lazy"
                        width="520"
                        height="390"
                      />
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <p className="gallery-empty">No hay imágenes disponibles.</p>
            )}
          </div>
        </section>
      )}

      {(!usesThemeSevenHeroLayout || descripcionRestaurante || tieneInformacionRestaurante) && (
        <section className="about-panel" id="nosotros">
          {(!usesThemeSevenHeroLayout || descripcionRestaurante) && (
            <div className="about-panel-heading">
              {(usesThemeSevenHeroLayout ? imagenSobreNosotrosTheme7 : logoOptimizado) && (
                <img
                  className={
                    usesThemeSevenHeroLayout
                      ? `theme-7-about-image${imagenSobreNosotrosEsLogoTheme7 ? " is-logo" : ""}`
                      : undefined
                  }
                  src={usesThemeSevenHeroLayout ? imagenSobreNosotrosTheme7 : logoOptimizado}
                  alt={restaurante?.nombre_empresa}
                  loading="lazy"
                  width={usesThemeSevenHeroLayout ? "640" : "110"}
                  height={usesThemeSevenHeroLayout ? "480" : "110"}
                />
              )}
              <div>
                <h2>Sobre Nosotros</h2>
                <p>
                  {usesThemeSevenHeroLayout
                    ? descripcionRestaurante
                    : restaurante?.sobre_nosotros ||
                      restaurante?.descripcion ||
                      "Sabores que convierten cualquier momento en algo especial."}
                </p>
              </div>
            </div>
          )}

          {(!usesThemeSevenHeroLayout || tieneInformacionRestaurante) && (
            <div
              className="about-panel-details"
              id={usesThemeSevenHeroLayout ? "contacto" : undefined}
            >
              {!usesThemeFiveLayout && (!usesThemeSevenHeroLayout || horariosRestaurante.length > 0) && (
                <article>
                  <h3>Horarios</h3>
                  {horariosRestaurante.length > 0 ? (
                    <ul className="about-schedule-list">
                      {horariosRestaurante.map((horario) => (
                        <li key={horario.id || horario.dia}>
                          <span>{horario.dia_nombre || horario.dia}</span>
                          <strong>{formatearHorarioPublico(horario)}</strong>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p>Consulta nuestros horarios de atención.</p>
                  )}
                </article>
              )}
              {(!usesThemeSevenHeroLayout || ubicacionRestaurante) && (
                <article>
                  <h3>Ubicación</h3>
                  <p>
                    {usesThemeSevenHeroLayout
                      ? ubicacionRestaurante
                      : `${restaurante?.direccion}, ${restaurante?.ciudad}`}
                  </p>
                  {restaurante?.google_maps && (
                    <a href={restaurante.google_maps} target="_blank" rel="noreferrer">
                      Ver mapa
                    </a>
                  )}
                </article>
              )}
              {(!usesThemeSevenHeroLayout || telefonoRestaurante) && (
                <article>
                  <h3>Contacto</h3>
                  <p>{telefonoRestaurante}</p>
                </article>
              )}
              {(!usesThemeSevenHeroLayout || tieneRedesRestaurante) && (
                <article>
                  <h3>Síguenos</h3>
                  <div className="social-links">
                    {restaurante?.facebook && (
                      <a href={restaurante.facebook} target="_blank" rel="noreferrer" aria-label="Facebook">
                        <i className="bi bi-facebook"></i>
                      </a>
                    )}
                    {restaurante?.instagram && (
                      <a href={restaurante.instagram} target="_blank" rel="noreferrer" aria-label="Instagram">
                        <i className="bi bi-instagram"></i>
                      </a>
                    )}
                    {restaurante?.whatsapp && (
                      <a
                        href={`https://wa.me/${String(restaurante.whatsapp).replace(/\D/g, "")}`}
                        target="_blank"
                        rel="noreferrer"
                        aria-label="WhatsApp"
                      >
                        <i className="bi bi-whatsapp"></i>
                      </a>
                    )}
                  </div>
                </article>
              )}
            </div>
          )}
        </section>
      )}
    </div>
  );
 
  return (
    <div
      className={`page-shell ${themeClass}`}
      style={{
        "--img-principal-base-restaurante": restaurante?.imgen_principal
          ? `url(${imagenPrincipalOriginal})`
          : "none",
      }}
    >
      <header className="site-header">
        <button
          type="button"
          className="mobile-menu-toggle"
          aria-label={mobileNavOpen ? "Cerrar menú" : "Abrir menú"}
          aria-expanded={mobileNavOpen}
          onClick={() => setMobileNavOpen((isOpen) => !isOpen)}
        >
          <span></span>
          <span></span>
          <span></span>
        </button>

        <div className="brand-block">
          {!usesThemeFiveLayout && logoOptimizado && (
            <img
              src={logoOptimizado}
              alt={restaurante.nombre_empresa}
              className="brand-logo"
              loading="lazy"
              width="64"
              height="64"
            />
          )}
          <div className="span-info-brand-block">
            {usesThemeFiveLayout ? (
              <>
                <span className="brand-name">Maria Ignacia</span>
                <span className="brand-subtitle">Dulcería de Autor</span>
                <span className="brand-tag">Valdivia</span>
              </>
            ) : (
              <>
                <span className="brand-name">{restaurante?.nombre_empresa || "Restaurante"}</span>
                {(!usesThemeSevenHeroLayout || restaurante?.ciudad) && (
                  <span className="brand-tag">{restaurante?.ciudad || "Bienvenido"}</span>
                )}
              </>
            )}
          </div>
          
        </div>

        <nav className={`site-nav ${mobileNavOpen ? "is-open" : ""}`}>
          <button
            type="button"
            className="mobile-nav-close"
            aria-label="Cerrar menú"
            onClick={() => setMobileNavOpen(false)}
          >
            <i className="bi bi-x-lg" aria-hidden="true"></i>
          </button>
          {usesThemeSevenHeroLayout && (
            <a href="#inicio" onClick={() => setMobileNavOpen(false)}>Inicio</a>
          )}
          <a href="#menu" onClick={() => setMobileNavOpen(false)}>Menú</a>
          {usesThemeSevenHeroLayout && descripcionRestaurante && (
            <a href="#nosotros" onClick={() => setMobileNavOpen(false)}>Nosotros</a>
          )}
          {usesThemeSevenHeroLayout && imagenesRestaurante.length > 0 && (
            <a href="#galeria" onClick={() => setMobileNavOpen(false)}>Galería</a>
          )}
          {usesThemeSevenHeroLayout && tieneInformacionRestaurante && (
            <a href="#contacto" onClick={() => setMobileNavOpen(false)}>Contacto</a>
          )}
          {!usesThemeSevenHeroLayout && reservasActivas && (
            <a
              href="#reserva"
              onClick={(event) => {
                event.preventDefault();
                abrirModalAccion("reserva");
              }}
            >
              Reservas
            </a>
          )}
          {!usesThemeSevenHeroLayout && (
            <a href="#nosotros" onClick={() => setMobileNavOpen(false)}>Contacto</a>
          )}
        </nav>

        {mobileNavOpen && (
          <button
            type="button"
            className="mobile-nav-backdrop"
            aria-label="Cerrar menú"
            onClick={() => setMobileNavOpen(false)}
          ></button>
        )}

        <div className="header-actions">
          {!usesThemeSevenHeroLayout && (
            <div className="header-social" aria-label="Redes sociales">
              <span>Síguenos</span>
              {restaurante?.facebook && (
                <a href={restaurante.facebook} target="_blank" rel="noreferrer" aria-label="Facebook">
                  <i className="bi bi-facebook" aria-hidden="true"></i>
                </a>
              )}
              {restaurante?.instagram && (
                <a href={restaurante.instagram} target="_blank" rel="noreferrer" aria-label="Instagram">
                  <i className="bi bi-instagram" aria-hidden="true"></i>
                </a>
              )}
              {restaurante?.whatsapp && (
                <a
                  href={`https://wa.me/${String(restaurante.whatsapp).replace(/\D/g, "")}`}
                  target="_blank"
                  rel="noreferrer"
                  aria-label="WhatsApp"
                >
                  <i className="bi bi-whatsapp" aria-hidden="true"></i>
                </a>
              )}
            </div>
          )}
          {carritoDisponible && !mostrarCarritoFlotante && renderBotonCarrito("cart-trigger-header")}
        </div>
      </header>

      <main className="page-content">
        <section className="hero-panel" id="inicio">
          <figure
            className="hero-visual hero-visual-left theme-one-primary-visual"
          >
            <img
              className="hero-image-background-theme-8"
              src={imagenHeroIzquierda}
              alt={`Propuesta gastronómica de ${restaurante?.nombre_empresa || "este restaurante"}`}
              fetchPriority="high"
            />
          </figure>

          <div className="hero-copy">
            {usesThemeNineHeroLayout ? (
              logoOptimizado && (
                <div className="hero-logo-wrapper-theme-9">
                  <img
                    className="hero-brand-logo hero-logo-theme-9"
                    src={logoOptimizado}
                    alt={`Logo de ${restaurante?.nombre_empresa || "restaurante"}`}
                    width="220"
                    height="220"
                    fetchPriority="high"
                  />
                </div>
              )
            ) : (
              logoOptimizado && (
                <img
                  className="hero-brand-logo"
                  src={logoOptimizado}
                  alt={`Logo de ${restaurante?.nombre_empresa || "restaurante"}`}
                  width="220"
                  height="220"
                  fetchPriority="high"
                />
              )
            )}
            {usesThemeSevenHeroLayout ? (
              <div className="theme-7-hero-name">
                <h1>{nombrePrincipalTheme7}</h1>
                {nombreSecundarioTheme7 && (
                  <span className="theme-7-hero-name-secondary">
                    {nombreSecundarioTheme7}
                  </span>
                )}
              </div>
            ) : (
              !usesThemeNineHeroLayout && (
                <h1 className={usesThemeFiveLayout ? "theme-5-visually-hidden-title" : undefined}>
                  {restaurante?.nombre_empresa}
                </h1>
              )
            )}
            {!usesThemeNineHeroLayout && heroBadgeText && (
              <div className="hero-theme-badge">
                <span>{heroBadgeText}</span>
              </div>
            )}
            {(!usesThemeSevenHeroLayout || mensajeHero) && (
              <p className={usesThemeNineHeroLayout ? "hero-welcome-theme-9" : undefined}>
                {usesThemeSevenHeroLayout
                  ? mensajeHero
                  : restaurante?.mensaje_bienvenida ||
                    restaurante?.descripcion ||
                    "Sabores preparados con ingredientes frescos para convertir cada momento en algo especial."}
              </p>
            )}

            <div className={`hero-actions${usesThemeNineHeroLayout ? " hero-actions-theme-9" : ""}`}>
              <a className="button-primary" href="#menu">
                Ver menú <span aria-hidden="true">→</span>
              </a>
              {usesThemeFiveLayout && solicitudesEspecialesActivas && (
                <a
                  className="button-secondary"
                  href="#solicitud-especial"
                  onClick={(event) => {
                    event.preventDefault();
                    abrirModalAccion("solicitud");
                  }}
                >
                  Cotizar
                </a>
              )}
              {!usesThemeFiveLayout && !usesThemeSevenHeroLayout && reservasActivas && (
                <a
                  className="button-secondary"
                  href="#reserva"
                  onClick={(event) => {
                    event.preventDefault();
                    abrirModalAccion("reserva");
                  }}
                >
                  Reserva ahora
                </a>
              )}
            </div>

            {!usesBottomHeroFeatures && heroFeatures}

            {restaurante?.link_delivery && (
              <div className="partner-row">
                <span>Pídelo por</span>

                <a
                  href={restaurante.link_delivery}
                  target="_blank"
                  rel="noreferrer"
                  className="partner-pill pedidosya-pill"
                >
                  <MdOutlineShoppingBag />
                  PedidosYa
                </a>
              </div>
            )}
          </div>

          {usesBottomHeroFeatures && heroFeatures}

          <figure className="hero-visual hero-visual-right">
            <img
              src={imagenHeroDerechaOptimizada}
              alt={`Ambiente de ${restaurante?.nombre_empresa || "este restaurante"}`}
              fetchPriority="high"
            />
          </figure>
        </section>

        {(!usesThemeSevenHeroLayout || promociones.length > 0 || productosDestacados.length > 0) && (
        <section className="promo-panel" id="promociones">
          <article className="promo-card promo-card-small commercial-showcase-card">
            <div className="promo-card-header">
              <span className="promo-tag">
                {!usesThemeFiveLayout && <GiFireBowl />}
                {usesThemeFiveLayout ? "Lo más visto" : "Destacados y promociones"}
              </span>
              {destacadosConCarrusel && (
                <div className="featured-controls" aria-label="Controles de destacados">
                </div>
              )}
            </div>

            {(promociones.length > 0 || productosDestacados.length > 0) ? (
              usesThemeFiveEditorialFeatured ? (
                <div
                  className={`theme5-featured-editorial theme5-featured-editorial--${themeFiveFeaturedItems.length === 1 ? "single" : "double"}`}
                  aria-label="Contenido destacado"
                >
                  {themeFiveFeaturedItems.map(({ producto, tipo }) => (
                    <article
                      key={`theme5-${tipo}-${producto.id}`}
                      className="theme5-featured-item"
                    >
                      <div className="theme5-featured-content">
                        <span className="theme5-featured-label">
                          {tipo === "promocion" ? "Promoción" : "Destacado"}
                        </span>
                        <h3>{producto.nombre}</h3>
                        {producto.descripcion && <p>{producto.descripcion}</p>}
                        {renderPrecioProducto(producto, "theme5-featured-price", "strong")}
                        {tipo === "promocion" ? (
                          <button
                            type="button"
                            className="commercial-action"
                            onClick={() => handlePromotionClick(producto)}
                          >
                            Ver promoción
                          </button>
                        ) : (
                          carritoDisponible && (
                            <button
                              type="button"
                              className="commercial-action"
                              onClick={() => (
                                getVariantesActivas(producto).length || gruposPersonalizacion(producto).length
                                  ? handlePromotionClick(producto)
                                  : agregarAlCarrito(producto)
                              )}
                            >
                              Añadir
                            </button>
                          )
                        )}
                      </div>

                      <div className="theme5-featured-image">
                        <img
                          src={getProductImage(producto, {
                            width: themeFiveFeaturedItems.length === 1 ? 760 : 620,
                            height: themeFiveFeaturedItems.length === 1 ? 570 : 390,
                          })}
                          alt={producto.nombre}
                          loading="lazy"
                          width={themeFiveFeaturedItems.length === 1 ? "760" : "620"}
                          height={themeFiveFeaturedItems.length === 1 ? "570" : "390"}
                        />
                      </div>
                    </article>
                  ))}
                </div>
              ) : (
              <div
                ref={destacadosCarouselRef}
                className={`${destacadosClase} commercial-showcase`}
                aria-label="Carrusel de destacados y promociones"
                style={{
                  "--featured-visible": destacadosVisibles,
                }}
              >
                <div
                  className="featured-track"
                  style={{ transform: `translateX(-${destacadosOffset}px)` }}
                >
                  <div className="commercial-showcase-group">
                    {promociones.map((producto) => (
                      <div key={`promocion-${producto.id}`} className="featured-slide commercial-slide">
                        <div className="featured-slide-image">
                          <img
                            src={getProductImage(producto, { width: 520, height: 390 })}
                            alt={producto.nombre}
                            loading="lazy"
                            width="520"
                            height="390"
                          />
                        </div>

                        <span className="commercial-badge">Promoción</span>

                        <div className="promo-item-small">
                          <h3>{producto.nombre}</h3>
                          {renderPrecioProducto(producto, "featured-product-price", "strong")}
                          <button
                            type="button"
                            className="commercial-action"
                            onClick={() => handlePromotionClick(producto)}
                          >
                            Ver promoción
                          </button>
                        </div>
                      </div>
                    ))}

                    {productosDestacados.map((producto) => (
                      <div key={`destacado-${producto.id}`} className="featured-slide commercial-slide">
                        <div className="featured-slide-image">
                          <img
                            src={getProductImage(producto, { width: 420, height: 320 })}
                            alt={producto.nombre}
                            loading="lazy"
                            width="420"
                            height="320"
                          />
                        </div>

                        <span className="commercial-badge">Destacado</span>

                        <div className="promo-item-small">
                          <h3>{producto.nombre}</h3>
                          {renderPrecioProducto(producto, "featured-product-price", "strong")}
                          {carritoDisponible && (
                            <button
                              type="button"
                              className="commercial-action"
                              onClick={() => (
                                getVariantesActivas(producto).length || gruposPersonalizacion(producto).length
                                  ? handlePromotionClick(producto)
                                  : agregarAlCarrito(producto)
                              )}
                            >
                              Añadir
                            </button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>

                  <div className="commercial-showcase-group" aria-hidden="true">
                    {promociones.map((producto) => (
                      <div key={`promocion-copy-${producto.id}`} className="featured-slide commercial-slide">
                        <div className="featured-slide-image">
                          <img
                            src={getProductImage(producto, { width: 520, height: 390 })}
                            alt=""
                            loading="lazy"
                            width="520"
                            height="390"
                          />
                        </div>
                        <span className="commercial-badge">Promoción</span>
                        <div className="promo-item-small">
                          <h3>{producto.nombre}</h3>
                          {renderPrecioProducto(producto, "featured-product-price", "strong")}
                        </div>
                      </div>
                    ))}

                    {productosDestacados.map((producto) => (
                      <div key={`destacado-copy-${producto.id}`} className="featured-slide commercial-slide">
                        <div className="featured-slide-image">
                          <img
                            src={getProductImage(producto, { width: 420, height: 320 })}
                            alt=""
                            loading="lazy"
                            width="420"
                            height="320"
                          />
                        </div>
                        <span className="commercial-badge">Destacado</span>
                        <div className="promo-item-small">
                          <h3>{producto.nombre}</h3>
                          {renderPrecioProducto(producto, "featured-product-price", "strong")}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
              )
            ) : (
              <p>
                {usesThemeFiveLayout
                  ? "Próximamente encontrarás aquí nuestras recomendaciones."
                  : "No hay destacados ni promociones disponibles."}
              </p>
            )}
          </article>
        </section>
        )}

        {selectedPromotion && (
          <div
            className="product-modal-backdrop"
            role="presentation"
            onClick={() => {
              setSelectedPromotion(null);
              setSelectedPromotionOptions({});
            }}
          >
            <article
              className="product-modal"
              role="dialog"
              aria-modal="true"
              aria-labelledby="promotion-modal-title"
              onClick={(event) => event.stopPropagation()}
            >
              <button
                type="button"
                className="product-modal-close"
                aria-label="Cerrar promoción"
                onClick={() => {
                  setSelectedPromotion(null);
                  setSelectedPromotionOptions({});
                }}
              >
                <i className="bi bi-x-lg" aria-hidden="true"></i>
              </button>

              <div className="product-modal-image">
                <img
                  src={getProductImage(selectedPromotion, { width: 900, height: 650 })}
                  alt={selectedPromotion.nombre}
                  loading="lazy"
                  width="900"
                  height="650"
                />
              </div>

              <div className="product-modal-content">
                <span className="product-modal-label">Promoción</span>
                <h2 id="promotion-modal-title">{selectedPromotion.nombre}</h2>
                {(variantesPromocion.length === 0 || variantePromocionSeleccionada) && (
                  <ProductPrice
                    producto={selectedPromotion}
                    precioOriginal={precioPromocionConfiguradaOriginal}
                    precioEfectivo={precioPromocionConfigurada}
                    className="product-configured-price"
                    as="strong"
                  />
                )}
                <p>{selectedPromotion.descripcion || "Sin descripción disponible."}</p>
                {getProductConditions(selectedPromotion) && (
                  <p><small>{getProductConditions(selectedPromotion)}</small></p>
                )}
                {carritoDisponible && (
                  <div className="product-modal-cart-actions">
                    {variantesPromocion.length > 0 && (
                      <fieldset className="product-variants" aria-label="Selecciona un tamaño">
                        <legend>Selecciona una variante o tamaño</legend>
                        {variantesPromocion.map((variante) => (
                          <label className="product-variant-option" key={variante.id}>
                            <input
                              type="radio"
                              name={`promocion-variante-${selectedPromotion.id}`}
                              checked={String(selectedPromotionVariantId) === String(variante.id)}
                              onChange={() => setSelectedPromotionVariantId(String(variante.id))}
                            />
                            <span>
                              <strong>{variante.nombre}</strong>
                              {variante.descripcion && <small>{variante.descripcion}</small>}
                            </span>
                            <ProductPrice
                              producto={selectedPromotion}
                              precioOriginal={obtenerPrecioOriginal(variante)}
                              precioEfectivo={obtenerPrecioEfectivo(variante)}
                              className="product-variant-price"
                              as="b"
                            />
                          </label>
                        ))}
                      </fieldset>
                    )}
                    <ProductoOpcionesSelector
                      gruposOpciones={gruposPromocion}
                      selecciones={selectedPromotionOptions}
                      errores={validacionPromocion.errores}
                      onChange={setSelectedPromotionOptions}
                    />
                    <label className="cart-modal-qty">
                      <span>Cantidad</span>
                      <input
                        type="number"
                        min="1"
                        max={MAX_CANTIDAD_POR_PRODUCTO}
                        value={cantidadPromocion}
                        onChange={(event) => {
                          const value = Number(event.target.value);
                          if (value > MAX_CANTIDAD_POR_PRODUCTO) {
                            mostrarToastCarrito(MENSAJE_MAX_CANTIDAD_POR_PRODUCTO);
                          }
                          setCantidadPromocion(
                            Math.min(
                              MAX_CANTIDAD_POR_PRODUCTO,
                              Math.max(1, value || 1)
                            )
                          );
                        }}
                      />
                    </label>
                    <button
                      type="button"
                      className="producto-add-cart product-modal-add"
                      disabled={
                        (variantesPromocion.length > 0 && !selectedPromotionVariantId) ||
                        !validacionPromocion.valida
                      }
                      onClick={() => {
                        const agregado = agregarAlCarrito(
                          selectedPromotion,
                          cantidadPromocion,
                          variantePromocionSeleccionada,
                          selectedPromotionOptions,
                        );
                        if (agregado) {
                          setSelectedPromotion(null);
                          setCantidadPromocion(1);
                          setSelectedPromotionVariantId("");
                          setSelectedPromotionOptions({});
                        }
                      }}
                    >
                      Agregar · ${(precioPromocionConfigurada * cantidadPromocion).toLocaleString("es-CL")}
                    </button>
                  </div>
                )}
              </div>
            </article>
          </div>
        )}

        {carritoDisponible && (
          <section className="order-modes" aria-label="Pide como quieras">
            <div>
              <span>Pide como quieras</span>
              <h2>Elige tu forma favorita</h2>
            </div>
            <article>
              <i className="bi bi-whatsapp" aria-hidden="true"></i>
              <strong>Por WhatsApp</strong>
              <small>Rápido y directo</small>
            </article>
            <article>
              <i className="bi bi-truck" aria-hidden="true"></i>
              <strong>Delivery</strong>
              <small>Hasta tu puerta</small>
            </article>
            <article>
              <i className="bi bi-shop" aria-hidden="true"></i>
              <strong>Retiro en local</strong>
              <small>Pide y retira</small>
            </article>
            <article>
              <i className="bi bi-bag-check" aria-hidden="true"></i>
              <strong>Para llevar</strong>
              <small>Listo para salir</small>
            </article>
          </section>
        )}

        <section className="menu-wrapper" id="menu">
          <Menu
            categorias={categorias}
            sectionTitle={usesThemeFiveLayout ? "Catálogo" : "Menú"}
            onProductClick={handleClickProducto}
            fallbackImage={
              usesThemeSevenHeroLayout
                ? "/theme-7-product-placeholder.svg"
                : logoOptimizado
            }
            carritoActivo={carritoDisponible}
            onAddToCart={agregarAlCarrito}
            maxCantidad={MAX_CANTIDAD_POR_PRODUCTO}
            onMaxCantidad={() => mostrarToastCarrito(MENSAJE_MAX_CANTIDAD_POR_PRODUCTO)}
            carritoMensajeInactivo={
              tiendaCerradaConCarrito
                ? "Los pedidos estarán disponibles cuando la tienda esté abierta."
                : ""
            }
          />
        </section>

        {mostrarSeccionAcciones ? (
          <section className={claseAcciones}>
            <span id="reserva" className="landing-action-anchor" aria-hidden="true"></span>
            <span id="solicitudes-especiales" className="landing-action-anchor" aria-hidden="true"></span>

            <article
              className={`reservation-card${
                usesThemeFiveLayout && tieneImagenFormulario
                  ? " reservation-card--form-image"
                  : ""
              }`}
              style={
                usesThemeFiveLayout
                  ? tieneImagenFormulario
                    ? { "--theme5-form-image": `url(${imagenFormularioOptimizada})` }
                    : undefined
                  : { "--about-bg": `url(${imagenFormularioOptimizada})` }
              }
            >
              <div className="reservation-card-copy">
                <h2>
                  {usesThemeFiveLayout
                    ? "¿Tienes un evento en mente?"
                    : restaurante?.nombre_empresa}
                </h2>
                <p>
                  {usesThemeFiveLayout
                    ? "Cuéntanos lo que necesitas y preparemos una propuesta especial para tu celebración o evento."
                    : restaurante?.descripcion ||
                      "Reserva tu momento perfecto o solicita preparaciones especiales para ti."}
                </p>
              </div>

              <div className="action-cards" aria-label="Acciones del restaurante">
                {solicitudesEspecialesActivas && (
                  <button
                    type="button"
                    className={`action-card${usesThemeFiveLayout ? " action-card--quote" : ""}`}
                    onClick={() => abrirModalAccion("solicitud")}
                  >
                    <i className="bi bi-stars" aria-hidden="true"></i>
                    <strong>{usesThemeFiveLayout ? "Cotiza aquí" : "Pedido Especial"}</strong>
                  </button>
                )}

                {reservasActivas && (
                  <button
                    type="button"
                    className="action-card"
                    onClick={() => abrirModalAccion("reserva")}
                  >
                    <i className="bi bi-calendar2-check" aria-hidden="true"></i>
                    <strong>Solicitar Reserva</strong>
                  </button>
                )}
              </div>
            </article>

            {detallesRestaurante}
          </section>
        ) : (
          <section className="restaurant-details-showcase">
            {detallesRestaurante}
          </section>
        )}

        <footer className="landing-footer">
          {usesThemeSevenHeroLayout ? (
            <>
              <div className="theme-7-footer-brand">
                {logoOptimizado && (
                  <img src={logoOptimizado} alt="" loading="lazy" width="72" height="72" />
                )}
                <strong>{restaurante?.nombre_empresa}</strong>
              </div>
              <nav className="theme-7-footer-nav" aria-label="Enlaces del pie de página">
                <a href="#inicio">Inicio</a>
                <a href="#menu">Menú</a>
                {descripcionRestaurante && <a href="#nosotros">Nosotros</a>}
                {imagenesRestaurante.length > 0 && <a href="#galeria">Galería</a>}
                {tieneInformacionRestaurante && <a href="#contacto">Contacto</a>}
              </nav>
              {tieneRedesRestaurante && (
                <div className="theme-7-footer-social" aria-label="Redes sociales">
                  {restaurante?.facebook && (
                    <a href={restaurante.facebook} target="_blank" rel="noreferrer" aria-label="Facebook">
                      <i className="bi bi-facebook" aria-hidden="true"></i>
                    </a>
                  )}
                  {restaurante?.instagram && (
                    <a href={restaurante.instagram} target="_blank" rel="noreferrer" aria-label="Instagram">
                      <i className="bi bi-instagram" aria-hidden="true"></i>
                    </a>
                  )}
                  {restaurante?.whatsapp && (
                    <a
                      href={`https://wa.me/${String(restaurante.whatsapp).replace(/\D/g, "")}`}
                      target="_blank"
                      rel="noreferrer"
                      aria-label="WhatsApp"
                    >
                      <i className="bi bi-whatsapp" aria-hidden="true"></i>
                    </a>
                  )}
                </div>
              )}
              <p>
                © 2026 {restaurante?.nombre_empresa} ·{" "}
                <a
                  className="footer-menly-link"
                  href="https://menly.cl"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Desarrollado con Menly
                </a>
              </p>
              <nav className="landing-legal-links" aria-label="Información legal">
                <a href={`/restaurantes/${slug}/legal/privacidad`}>Privacidad</a>
                <a href={`/restaurantes/${slug}/legal/terminos`}>Términos y condiciones</a>
              </nav>
            </>
          ) : (
            <>
            <p>
              © 2026 {restaurante?.nombre_empresa} ·{" "}
              <a
                className="footer-menly-link"
                href="https://menly.cl"
                target="_blank"
                rel="noopener noreferrer"
              >
                Desarrollado con Menly
              </a>
            </p>
            <nav className="landing-legal-links" aria-label="Información legal">
              <a href={`/restaurantes/${slug}/legal/privacidad`}>Privacidad</a>
              <a href={`/restaurantes/${slug}/legal/terminos`}>Términos y condiciones</a>
            </nav>
            </>
          )}
        </footer>
      </main>
      {selectedGalleryImage && (
        <div
          className="gallery-lightbox-backdrop"
          role="presentation"
          onClick={() => setSelectedGalleryImage(null)}
        >
          <section
            className="gallery-lightbox"
            role="dialog"
            aria-modal="true"
            aria-label="Imagen ampliada de la galería"
            onClick={(event) => event.stopPropagation()}
          >
            <button
              type="button"
              className="gallery-lightbox-close"
              aria-label="Cerrar imagen"
              onClick={() => setSelectedGalleryImage(null)}
            >
              <i className="bi bi-x-lg" aria-hidden="true"></i>
            </button>
            <img
              src={getOptimizedImageUrl(selectedGalleryImage.url, {
                baseUrl: CLOUDINARY_BASE,
                width: 1400,
                height: 1000,
              })}
              alt={selectedGalleryImage.label || `Imagen de ${restaurante?.nombre_empresa || "restaurante"}`}
            />
          </section>
        </div>
      )}
      {carritoDisponible && mostrarCarritoFlotante && renderBotonCarrito("cart-trigger-floating")}
      {toastCarrito && <div className="cart-toast">{toastCarrito}</div>}
      {modalActivo && (
        <div
          className="landing-modal-backdrop"
          role="presentation"
          onClick={() => setModalActivo(null)}
        >
          <section
            className={`landing-modal${
              modalActivo === "solicitud" ? " landing-modal--special-request" : ""
            }`}
            role="dialog"
            aria-modal="true"
            aria-label={modalActivo === "reserva" ? "Reserva tu mesa" : "Solicitudes especiales"}
            onClick={(event) => event.stopPropagation()}
          >
            <button
              type="button"
              className="landing-modal-close"
              aria-label="Cerrar"
              onClick={() => setModalActivo(null)}
            >
              <i className="bi bi-x-lg" aria-hidden="true"></i>
            </button>

            {modalActivo === "reserva" && reservasActivas && (
              <ReservaForm
                onSubmit={handleReserva}
                enviando={enviando}
                mensaje={mensaje}
                error={error}
                privacyUrl={`/restaurantes/${slug}/legal/privacidad`}
              />
            )}

            {modalActivo === "solicitud" && solicitudesEspecialesActivas && (
              <SolicitudEspecialForm
                restauranteId={restaurante?.id}
                onSubmit={handleSolicitudEspecial}
                enviando={solicitudEnviando}
                mensaje={solicitudMensaje}
                error={solicitudError}
                privacyUrl={`/restaurantes/${slug}/legal/privacidad`}
              />
            )}
          </section>
        </div>
      )}
      {mostrarModalTiendaCerrada && (
        <div className="store-closed-modal-backdrop" role="presentation">
          <section
            className="store-closed-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="store-closed-modal-title"
          >
            <button
              type="button"
              className="store-closed-modal-close"
              aria-label="Cerrar aviso de tienda cerrada"
              onClick={() => {
                setTiendaCerradaModalCerrado(true);
                setPedidoCerradoBackend(null);
              }}
            >
              <i className="bi bi-x-lg" aria-hidden="true"></i>
            </button>
            <div className="store-closed-modal-icon" aria-hidden="true">
              <i className="bi bi-clock-history"></i>
            </div>
            <div>
              <h2 id="store-closed-modal-title">La tienda está cerrada</h2>
              <p>
                {pedidoCerradoBackend?.message || "Solo podrás ver y revisar el menú."}
              </p>
              <small>
                {pedidoCerradoBackend?.proximaApertura
                  ? `Próxima apertura: ${pedidoCerradoBackend.proximaApertura}`
                  : "Los pedidos estarán disponibles cuando la tienda esté abierta."}
              </small>
            </div>
          </section>
        </div>
      )}
      {carritoDisponible && carritoAbierto && (
        <div
          className="cart-modal-backdrop"
          role="presentation"
          onClick={() => setCarritoAbierto(false)}
        >
          <section
            className="cart-whatsapp-panel cart-whatsapp-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="cart-modal-title"
            onClick={(event) => event.stopPropagation()}
          >
            <button
              type="button"
              className="product-modal-close"
              aria-label="Cerrar carrito"
              onClick={() => setCarritoAbierto(false)}
            >
              <i className="bi bi-x-lg" aria-hidden="true"></i>
            </button>

            <div className="cart-whatsapp-header">
              <span>Pedido por WhatsApp</span>
              <h2 id="cart-modal-title">Tu carrito</h2>
              <p>Revisa tu pedido, completa tus datos y envíalo al restaurante.</p>
            </div>

            <div className="cart-whatsapp-body">
              <div className="cart-items-column">
                <div className="cart-items">
                  {carrito.length === 0 ? (
                    <p className="cart-empty">Tu carrito está vacío</p>
                  ) : (
                    carrito.map((item) => (
                    <article key={item.lineId} className="cart-item">
                      <div className="cart-item-detail">
                        <h3>{item.nombre}{item.variantName ? ` — ${item.variantName}` : ""}</h3>
                        {(item.gruposOpciones || []).map((grupo) => (
                          <p className="cart-item-customization" key={grupo.grupo_id}>
                            <strong>{grupo.grupo_nombre}:</strong>{" "}
                            {grupo.opciones.map((opcion) => (
                              `${opcion.nombre}${Number(opcion.precio_adicional) > 0
                                ? ` (+$${Number(opcion.precio_adicional).toLocaleString("es-CL")})`
                                : ""}`
                            )).join(", ")}
                          </p>
                        ))}
                        {Number(item.porcentajeDescuento) >= 1 && item.precioBase < item.precioBaseOriginal ? (
                          <p className="cart-item-unit-price cart-item-unit-price-with-offer">
                            <span>{item.cantidad} ×</span>
                            <span className="cart-item-unit-price-original">
                              ${item.precioBaseOriginal.toLocaleString("es-CL")}
                            </span>
                            <strong className="cart-item-unit-price-effective">
                              ${item.precioBase.toLocaleString("es-CL")}
                            </strong>
                          </p>
                        ) : (
                          <p className="cart-item-unit-price">
                            {item.cantidad} × ${item.unitPrice.toLocaleString("es-CL")}
                          </p>
                        )}
                      </div>
                      <div className="cart-quantity">
                        <button
                          type="button"
                          aria-label={`Disminuir ${item.nombre}`}
                          onClick={() => cambiarCantidadCarrito(item.lineId, -1)}
                        >
                          -
                        </button>
                        <span>{item.cantidad}</span>
                        <button
                          type="button"
                          aria-label={`Aumentar ${item.nombre}`}
                          onClick={() => {
                            if (item.cantidad >= MAX_CANTIDAD_POR_PRODUCTO) {
                              mostrarToastCarrito(MENSAJE_MAX_CANTIDAD_POR_PRODUCTO);
                              return;
                            }
                            cambiarCantidadCarrito(item.lineId, 1);
                          }}
                        >
                          +
                        </button>
                      </div>
                      <strong>${(item.unitPrice * item.cantidad).toLocaleString("es-CL")}</strong>
                      <button
                        type="button"
                        className="cart-remove"
                        onClick={() => eliminarDelCarrito(item.lineId)}
                      >
                        Eliminar
                      </button>
                    </article>
                    ))
                  )}
                </div>

                {mlHabilitado && carrito.length > 0 && (recomendacionesLoading || productosRecomendados.length > 0) && (
                  <section className="cart-recommendations" aria-labelledby="cart-recommendations-title">
                    <div className="cart-recommendations-header">
                      <div>
                        <h3 id="cart-recommendations-title">Complementa tu pedido</h3>
                        <p>
                          {recomendacionesCarrito?.is_ml
                            ? "Sugerencias basadas en patrones de pedidos anteriores."
                            : "Productos populares del local."}
                        </p>
                      </div>
                      {recomendacionesLoading && <span>Cargando...</span>}
                    </div>
                    {!recomendacionesLoading && (
                      <div className="cart-recommendations-grid">
                        {productosRecomendados.map((producto) => (
                          <article key={producto.id} className="cart-recommendation-card">
                            <img src={getProductImage(producto, { width: 180, height: 140 })} alt="" />
                            <div>
                              <h4>{producto.nombre}</h4>
                              {renderPrecioProducto(producto, "cart-recommendation-price")}
                            </div>
                            <button
                              type="button"
                              onClick={() => {
                                setCarritoAbierto(false);
                                handlePromotionClick(producto);
                              }}
                            >
                              Agregar
                            </button>
                          </article>
                        ))}
                      </div>
                    )}
                  </section>
                )}
              </div>

              <form className="cart-form" onSubmit={handlePedidoWhatsApp}>
                <label>
                  <span>Nombre</span>
                  <input name="nombre_cliente" type="text" autoComplete="name" required />
                </label>
                <label>
                  <span>Teléfono</span>
                  <input name="telefono_cliente" type="tel" autoComplete="tel" required />
                </label>
                <label>
                  <span>Tipo de entrega</span>
                  <select
                    name="tipo_entrega"
                    required
                    value={tipoEntregaPedido}
                    onChange={(e) => setTipoEntregaPedido(e.target.value)}
                  >
                    <option value="" disabled>Selecciona una opción</option>
                    {deliveryActivo && <option value="delivery">Delivery</option>}
                    <option value="retiro_local">Retiro en local</option>
                    <option value="para_llevar">Para llevar</option>
                    <option value="servir_en_local">Servir en el local</option>
                  </select>
                </label>
                {tipoEntregaPedido === "delivery" && (
                  <>
                    <label>
                      <span>Dirección de entrega</span>
                      <input
                        name="direccion_entrega"
                        type="text"
                        autoComplete="street-address"
                        required
                        placeholder="Ej: Av. Pedro Aguirre Cerda 1234"
                      />
                    </label>
                    <aside
                      className="cart-delivery-notice"
                      role="note"
                      aria-live="polite"
                    >
                      <i className="bi bi-info-circle-fill" aria-hidden="true"></i>
                      <p>
                        Importante: el costo de delivery no está incluido en el total mostrado. El restaurante confirmará el valor según la dirección ingresada antes de completar el pedido.
                      </p>
                    </aside>
                  </>
                )}

                <label>
                  <span>Método de pago{metodosPago.length > 0 ? " *" : ""}</span>
                  <select
                    name="metodo_pago_id"
                    value={metodoPagoId}
                    onChange={(e) => setMetodoPagoId(e.target.value)}
                    required={metodosPago.length > 0}
                    disabled={metodosPagoLoading || Boolean(metodosPagoError)}
                  >
                    <option value="" disabled>
                      {metodosPagoLoading
                        ? "Cargando métodos de pago..."
                        : metodosPago.length > 0
                          ? "Selecciona cómo pagarás"
                          : "Sin métodos configurados"}
                    </option>
                    {metodosPago.map((metodo) => (
                      <option key={metodo.id} value={metodo.id}>
                        {metodo.nombre}
                      </option>
                    ))}
                  </select>
                </label>
                {metodosPagoError && <p className="form-error">{metodosPagoError}</p>}

                <label className="legal-acknowledgement">
                  <input type="checkbox" name="acepta_privacidad" required />
                  <span>He leído la <a href={`/restaurantes/${slug}/legal/privacidad`} target="_blank" rel="noreferrer">política de privacidad</a>. Mis datos se usarán para gestionar el pedido.</span>
                </label>

                <div className="cart-total">
                  <span>{tipoEntregaPedido === "delivery" ? "Total productos:" : "Total"}</span>
                  <strong>${totalCarrito.toLocaleString("es-CL")}</strong>
                </div>
                {tipoEntregaPedido === "delivery" && (
                  <div className="cart-delivery-pending" aria-live="polite">
                    <span>Delivery:</span>
                    <strong>por confirmar</strong>
                  </div>
                )}

                {pedidoMensaje && <p className="form-success">{pedidoMensaje}</p>}
                {pedidoError && <p className="form-error">{pedidoError}</p>}

                <button
                  type="submit"
                  className="button-primary cart-submit"
                  disabled={
                    pedidoEnviando ||
                    carrito.length === 0 ||
                    metodosPagoLoading ||
                    Boolean(metodosPagoError)
                  }
                >
                  {pedidoEnviando ? "Enviando pedido..." : "Enviar pedido por WhatsApp"}
                </button>
              </form>
            </div>
          </section>
        </div>
      )}
      <WhatsAppFloatingButton telefono={restaurante?.whatsapp || restaurante?.telefono} />
    </div>
  );
}
