import { Suspense, lazy, useEffect, useState } from "react";
import Header from "./components/Header.jsx";
import Home from "./components/Home.jsx";
import LoginPage from "./components/LoginPage.jsx";
import ToolsPanel from "./components/ToolsPanel.jsx";
import Footer from "./components/Footer.jsx";
import MapView from "./map/MapView.jsx";
import PlotPanel from "./panel/PlotPanel.jsx";
import DialogHost from "./docs/DialogHost.jsx";
import TngisBadge from "./docs/TngisBadge.jsx";
import { useRoute } from "./lib/route.js";
import { openLink } from "./lib/deepLink.js";
import { useStore } from "./store/useStore.js";

// the report preview is loaded the first time a report is opened
const LandReportHost = lazy(() => import("./report/LandReport.jsx"));
// the buyer report screen (#report/…, #sample) is loaded the first time it is opened
const ReportScreen = lazy(() => import("./check/ReportScreen.jsx"));

/** The map page. Mounted the first time it is opened and then kept (hidden on the home page), so going home and
 * back keeps the map where it was and the plot that was open. An open report is shown again on return: it locks the
 * page's scrolling, so it is not kept behind the home page. */
function MapPage({ shown }) {
  const hint = useStore((s) => s.hint);
  const reportOpen = useStore((s) => !!s.report);
  return (
    <div className="map-page" hidden={!shown}>
      <Header />
      <MapView />
      <div className="hint" id="hint" role="status">
        {hint}
      </div>
      <ToolsPanel />
      <PlotPanel />
      <Footer />
      <TngisBadge />
      {reportOpen && shown && (
        <Suspense fallback={null}>
          <LandReportHost />
        </Suspense>
      )}
    </div>
  );
}

export default function App() {
  const route = useRoute();
  const onMap = route.page === "map";
  const onReport = route.page === "report" || route.page === "sample";
  const [started, setStarted] = useState(onMap);
  useEffect(() => {
    openLink();
  }, []);
  useEffect(() => {
    if (onMap) setStarted(true);
  }, [onMap]);
  useEffect(() => {
    if (onReport) window.scrollTo?.(0, 0);
  }, [onReport, route.village, route.survey]);
  return (
    <>
      {route.page === "home" && <Home />}
      {route.page === "login" && <LoginPage />}
      {onReport && (
        <Suspense fallback={null}>
          <ReportScreen route={route} />
        </Suspense>
      )}
      {started && <MapPage shown={onMap} />}
      <DialogHost />
    </>
  );
}
