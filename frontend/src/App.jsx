import { Link, Navigate, Route, Routes } from "react-router-dom";
import { RequireAuth } from "./auth/AuthContext.jsx";
import Layout from "./components/Layout.jsx";
import Home from "./pages/Home.jsx";
import Login from "./pages/Login.jsx";
import Register from "./pages/Register.jsx";
import Catalog from "./pages/Catalog.jsx";
import MedicationDetail from "./pages/MedicationDetail.jsx";
import EquipmentDetail from "./pages/EquipmentDetail.jsx";
import Donate from "./pages/Donate.jsx";
import MyDonations from "./pages/MyDonations.jsx";
import MyRequests from "./pages/MyRequests.jsx";
import RequestDetail from "./pages/RequestDetail.jsx";
import Profile from "./pages/Profile.jsx";
import Messages from "./pages/Messages.jsx";
import Notifications from "./pages/Notifications.jsx";
import ReviewQueue from "./pages/pharmacist/ReviewQueue.jsx";
import Users from "./pages/admin/Users.jsx";
import AdminRequests from "./pages/admin/AdminRequests.jsx";
import History from "./pages/admin/History.jsx";

const guard = (element, roles) => <RequireAuth roles={roles}>{element}</RequireAuth>;

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/connexion" element={<Login />} />
        <Route path="/inscription" element={<Register />} />
        <Route path="/catalogue" element={guard(<Catalog />)} />
        <Route path="/medicaments/:id" element={guard(<MedicationDetail />)} />
        <Route path="/equipements/:id" element={guard(<EquipmentDetail />)} />
        <Route path="/donner" element={guard(<Donate />, ["DONOR"])} />
        <Route path="/mes-dons" element={guard(<MyDonations />, ["DONOR"])} />
        <Route path="/mes-demandes" element={guard(<MyRequests />, ["BENEFICIARY"])} />
        <Route path="/demandes/:id" element={guard(<RequestDetail />)} />
        <Route path="/profil" element={guard(<Profile />)} />
        <Route path="/messages" element={guard(<Messages />, ["DONOR", "BENEFICIARY"])} />
        <Route path="/messages/:id" element={guard(<Messages />, ["DONOR", "BENEFICIARY"])} />
        <Route path="/notifications" element={guard(<Notifications />)} />
        <Route path="/pharmacien/verification" element={guard(<ReviewQueue />, ["PHARMACIST"])} />
        {/* Le pharmacien ne décide plus des demandes : ancienne adresse redirigée vers les vérifications */}
        <Route path="/pharmacien/demandes" element={<Navigate to="/pharmacien/verification" replace />} />
        <Route path="/admin/utilisateurs" element={guard(<Users />, ["ADMIN"])} />
        <Route path="/admin/demandes" element={guard(<AdminRequests />, ["ADMIN"])} />
        <Route path="/historique" element={guard(<History />, ["ADMIN", "PHARMACIST"])} />
        <Route path="*" element={<div className="container narrow"><h1>Page introuvable</h1><Link to="/">Retour à l'accueil</Link></div>} />
      </Routes>
    </Layout>
  );
}
