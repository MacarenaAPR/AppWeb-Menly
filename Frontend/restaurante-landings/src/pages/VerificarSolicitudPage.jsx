import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { apiFetch } from "../Services/api";
import "../styles/cumplimiento.css";

export default function VerificarSolicitudPage() {
  const { solicitudId, token } = useParams();
  const [estado, setEstado] = useState("Verificando tu solicitud…");
  useEffect(() => {
    apiFetch(`/public/derechos-datos/${solicitudId}/verificar/${token}/`, { method: "POST", retries: 0 })
      .then((result) => setEstado(result.message))
      .catch(() => setEstado("El enlace es inválido, expiró o ya fue utilizado."));
  }, [solicitudId, token]);
  return <main className="legal-page"><section className="legal-card"><h1>Verificación de identidad</h1><p>{estado}</p></section></main>;
}
