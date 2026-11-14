import { useEffect, useState } from "react";
import logoMenly from "../assets/logoMenly.png";
import "../styles/MaintenancePage.css";

export default function MaintenancePage({ onRetry, retrying = false }) {
  const [secondsUntilRetry, setSecondsUntilRetry] = useState(30);

  useEffect(() => {
    const countdownId = window.setInterval(() => {
      setSecondsUntilRetry((seconds) => (seconds <= 1 ? 30 : seconds - 1));
    }, 1000);

    return () => window.clearInterval(countdownId);
  }, []);

  return (
    <main className="maintenance-page" aria-labelledby="maintenance-title">
      <div className="maintenance-page__glow maintenance-page__glow--one" aria-hidden="true" />
      <div className="maintenance-page__glow maintenance-page__glow--two" aria-hidden="true" />

      <section className="maintenance-card">
        <img className="maintenance-card__logo" src={logoMenly} alt="Menly" />

        <div className="maintenance-card__indicator" aria-hidden="true">
          <span />
          <span />
          <span />
        </div>

        <p className="maintenance-card__eyebrow">Volvemos pronto</p>
        <h1 id="maintenance-title">Menly en mantenimiento</h1>
        <p className="maintenance-card__message">
          Estamos realizando tareas de mantenimiento para mejorar nuestro servicio. Volveremos a
          estar disponibles lo antes posible. Agradecemos tu comprensión.
        </p>

        <button
          className="maintenance-card__button"
          type="button"
          onClick={onRetry}
          disabled={retrying}
        >
          <span className={retrying ? "maintenance-card__retry-icon is-spinning" : "maintenance-card__retry-icon"} aria-hidden="true">
            ↻
          </span>
          {retrying ? "Comprobando conexión…" : "Reintentar conexión"}
        </button>

        <p className="maintenance-card__auto-retry">
          {retrying
            ? "Estamos verificando el servicio."
            : `Comprobaremos nuevamente en ${secondsUntilRetry} s.`}
        </p>
      </section>
    </main>
  );
}
