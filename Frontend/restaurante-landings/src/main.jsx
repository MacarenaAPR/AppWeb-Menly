import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import '@fontsource/inter/100.css'
import '@fontsource/inter/400.css'
import '@fontsource/inter/500.css'
import '@fontsource/inter/600.css'
import '@fontsource/inter/700.css'
import '@fortawesome/fontawesome-free/css/all.min.css'
import 'bootstrap-icons/font/bootstrap-icons.css'
import './index.css'
import './themes/themes.css'
import './styles/theme-layout.css'
import './themes/theme-1.css'
import './themes/theme_7.hero.css'
import './themes/theme_8.hero.css'
import './themes/theme_9.css'
import './themes/theme_6.css'
import './themes/theme_5.css'
import './styles/theme-layout/responsive/theme-layout.breakpoints.css'
import App from './App.jsx'

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <App />
  </StrictMode>
);
