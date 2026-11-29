const ANALYTICS_CONSENT_KEY = "menly:analytics-consent";
const ANALYTICS_CONSENT_EVENT = "menly:analytics-consent-changed";
const GA_MEASUREMENT_ID = import.meta.env.VITE_GA_MEASUREMENT_ID || "G-7L232H87F5";

let initialized = false;

const gtag = (...args) => {
  window.dataLayer = window.dataLayer || [];
  window.dataLayer.push(args);
};

const privacySignalEnabled = () => (
  navigator.globalPrivacyControl === true
  || navigator.doNotTrack === "1"
  || window.doNotTrack === "1"
);

const consentState = (granted) => ({
  ad_storage: "denied",
  ad_user_data: "denied",
  ad_personalization: "denied",
  analytics_storage: granted ? "granted" : "denied",
});

const readStoredConsent = () => {
  try {
    return window.localStorage.getItem(ANALYTICS_CONSENT_KEY);
  } catch {
    return null;
  }
};

const storeConsent = (value) => {
  try {
    window.localStorage.setItem(ANALYTICS_CONSENT_KEY, value);
  } catch {
    // El consentimiento sigue aplicandose durante la sesion aunque el
    // navegador bloquee el almacenamiento local.
  }
};

export function setAnalyticsConsent(granted) {
  const allowed = Boolean(granted) && !privacySignalEnabled();
  storeConsent(allowed ? "granted" : "denied");
  gtag("consent", "update", consentState(allowed));
}

export function initializeAnalytics() {
  if (initialized || !GA_MEASUREMENT_ID) return;
  initialized = true;

  const storedConsent = readStoredConsent();
  const analyticsGranted = storedConsent === "granted" && !privacySignalEnabled();

  gtag("consent", "default", consentState(false));
  if (analyticsGranted) {
    gtag("consent", "update", consentState(true));
  }

  gtag("js", new Date());
  gtag("config", GA_MEASUREMENT_ID, {
    allow_ad_personalization_signals: false,
    allow_google_signals: false,
    anonymize_ip: true,
  });

  const script = document.createElement("script");
  script.async = true;
  script.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(GA_MEASUREMENT_ID)}`;
  document.head.appendChild(script);

  window.addEventListener(ANALYTICS_CONSENT_EVENT, (event) => {
    setAnalyticsConsent(event.detail?.granted === true);
  });
}
