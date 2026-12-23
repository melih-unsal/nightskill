import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Cost from "./pages/Cost";
import Learned from "./pages/Learned";
import Live from "./pages/Live";
import Memory from "./pages/Memory";
import Runs from "./pages/Runs";
import Settings from "./pages/Settings";
import Timeline from "./pages/Timeline";
import Tools from "./pages/Tools";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Runs />} />
        <Route path="live" element={<Live />} />
        <Route path="live/:runId" element={<Live />} />
        <Route path="timeline" element={<Timeline />} />
        <Route path="timeline/:runId" element={<Timeline />} />
        <Route path="memory" element={<Memory />} />
        <Route path="learned" element={<Learned />} />
        <Route path="learned/:app" element={<Learned />} />
        <Route path="tools" element={<Tools />} />
        <Route path="tools/:name" element={<Tools />} />
        <Route path="cost" element={<Cost />} />
        <Route path="settings" element={<Settings />} />
      </Route>
    </Routes>
  );
}
