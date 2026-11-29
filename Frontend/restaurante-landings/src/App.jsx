import { BrowserRouter, Routes, Route } from "react-router-dom";
import Home from "./pages/home";
import SeguimientoPedidoPage from "./pages/SeguimientoPedidoPage";
import CumplimientoPage from "./pages/CumplimientoPage";
import VerificarSolicitudPage from "./pages/VerificarSolicitudPage";

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/restaurantes/:slug" element={<Home />} />
        <Route path="/seguimiento/pedido/:trackingToken" element={<SeguimientoPedidoPage />} />
        <Route path="/restaurantes/:slug/legal/:tipo" element={<CumplimientoPage />} />
        <Route path="/privacidad/verificar/:solicitudId/:token" element={<VerificarSolicitudPage />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
