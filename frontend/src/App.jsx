import { Suspense, lazy } from "react";
import Header from "./components/Header.jsx";
import ToolsPanel from "./components/ToolsPanel.jsx";
import Footer from "./components/Footer.jsx";
import MapView from "./map/MapView.jsx";
import PlotPanel from "./panel/PlotPanel.jsx";
import DialogHost from "./docs/DialogHost.jsx";
import TngisBadge from "./docs/TngisBadge.jsx";
import { useStore } from "./store/useStore.js";

// the report preview is loaded the first time a report is opened
const LandReportHost = lazy(() => import("./report/LandReport.jsx"));

export default function App() {
  const hint = useStore((s) => s.hint);
  const reportOpen = useStore((s) => !!s.report);
  return (
    <>
      <Header />
      <MapView />
      <div className="hint" id="hint" role="status">
        {hint}
      </div>
      <ToolsPanel />
      <PlotPanel />
      <DialogHost />
      <Footer />
      <TngisBadge />
      {reportOpen && (
        <Suspense fallback={null}>
          <LandReportHost />
        </Suspense>
      )}
    </>
  );
}
