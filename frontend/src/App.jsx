import Header from "./components/Header.jsx";
import ToolsPanel from "./components/ToolsPanel.jsx";
import Footer from "./components/Footer.jsx";
import MapView from "./map/MapView.jsx";
import PlotPanel from "./panel/PlotPanel.jsx";
import DialogHost from "./docs/DialogHost.jsx";
import { useStore } from "./store/useStore.js";

// pieces written separately; the app runs without them until the files exist
const extra = import.meta.glob(["./docs/TngisBadge.jsx", "./report/LandReport.jsx"], { eager: true });
const TngisBadge = extra["./docs/TngisBadge.jsx"]?.default;
const LandReportHost = extra["./report/LandReport.jsx"]?.default;

export default function App() {
  const hint = useStore((s) => s.hint);
  return (
    <>
      <Header />
      <MapView />
      <div className="hint" id="hint">
        {hint}
      </div>
      <ToolsPanel />
      <PlotPanel />
      <DialogHost />
      <Footer />
      {TngisBadge && <TngisBadge />}
      {LandReportHost && <LandReportHost />}
    </>
  );
}
