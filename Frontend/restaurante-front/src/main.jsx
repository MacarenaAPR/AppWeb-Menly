
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource/inter/100.css'
import '@fontsource/inter/400.css'
import '@fontsource/inter/500.css'
import '@fontsource/inter/600.css'
import '@fontsource/inter/700.css'
import '@fortawesome/fontawesome-free/css/all.min.css'
import './index.css'
import App from './App.jsx'
import { initializeAnalytics } from './analytics'
import { registrarServiceWorkerMenly } from './pushNotifications'

initializeAnalytics()

registrarServiceWorkerMenly().catch(() => {
  // La aplicacion sigue funcionando aunque el navegador no pueda registrar la PWA.
})


createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
