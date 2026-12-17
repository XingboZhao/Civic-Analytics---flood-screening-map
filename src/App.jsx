import { useEffect, useMemo, useState } from 'react';
import DetailCard from './components/DetailCard.jsx';
import LayerControl from './components/LayerControl.jsx';
import Legend from './components/Legend.jsx';
import MapLegend from './components/MapLegend.jsx';
import StoryDrawer from './components/StoryDrawer.jsx';
import { DEFAULT_VISIBILITY, STAGES, TRACT_MODE_DEFAULT } from './lib/constants.js';
import { loadAllLayers, summarizeData } from './lib/data.js';
import { TRACT_MODES } from './lib/tracts.js';
import MapView from './map/MapView.jsx';

export default function App() {
  const [panel, setPanel] = useState('map');
  const [stage, setStage] = useState(STAGES.city);
  const [sidebarTab, setSidebarTab] = useState('city');
  const [recommendedSiteId, setRecommendedSiteId] = useState('G1');
  const [drawerCollapsed, setDrawerCollapsed] = useState(false);
  const [visibility, setVisibility] = useState(DEFAULT_VISIBILITY);
  const [tractMode, setTractMode] = useState(TRACT_MODE_DEFAULT || TRACT_MODES.income);
  const [selection, setSelection] = useState(null);
  const [data, setData] = useState({});
  const [errors, setErrors] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    loadAllLayers()
      .then(({ data: nextData, errors: nextErrors }) => {
        if (!active) return;
        setData(nextData);
        setErrors(nextErrors);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const summary = useMemo(() => summarizeData(data), [data]);

  const explorePilot = () => {
    if (selection && selection.kind !== 'candidate') setSelection(null);
    setPanel('map');
    setSidebarTab('pilot');
    setStage(STAGES.pilot);
  };
  const openSiteDetails = (siteId = 'G1') => {
    setRecommendedSiteId(siteId || 'G1');
    setPanel('map');
    setDrawerCollapsed(false);
    setSidebarTab('sites');
    setStage(STAGES.pilot);
  };
  const viewCandidatesOnMap = () => {
    setDrawerCollapsed(false);
    explorePilot();
  };
  const backToCity = () => {
    setSelection(null);
    setSidebarTab('city');
    setStage(STAGES.city);
  };
  const handleStageChange = (nextStage) => {
    setStage(nextStage);
    setSidebarTab(nextStage === STAGES.pilot ? 'pilot' : 'city');
  };

  const toggleLayer = (layerId) => {
    setVisibility((current) => ({ ...current, [layerId]: !current[layerId] }));
  };

  const toggleParksColp = () => {
    setVisibility((current) => {
      const next = !(current.parks || current.colpAll || current.colpFinal);
      return { ...current, parks: next, colpAll: next, colpFinal: next };
    });
  };

  const handleTractModeChange = (mode) => {
    setTractMode(mode);
    setVisibility((current) => (current.tracts ? current : { ...current, tracts: true }));
  };

  return (
    <main className="app-shell">
      <MapView
        data={data}
        stage={stage}
        visibility={visibility}
        tractMode={tractMode}
        selection={selection}
        onSelect={setSelection}
        onStageChange={handleStageChange}
        onRecommendSite={openSiteDetails}
      />

      <MapLegend
        stage={stage}
        visibility={visibility}
        summary={summary}
        onToggle={toggleLayer}
        onToggleParksColp={toggleParksColp}
      />

      <div className="stage-chip" aria-live="polite">
        {sidebarTab === 'sites'
          ? 'Site details · Brownsville pilot'
          : stage === STAGES.city
            ? 'Stage 1 · Citywide screening'
            : 'Stage 2 · Brownsville pilot'}
      </div>

      <StoryDrawer
        panel={panel}
        onPanelChange={setPanel}
        onViewCandidates={viewCandidatesOnMap}
        stage={stage}
        collapsed={drawerCollapsed}
        onToggleCollapsed={() => setDrawerCollapsed((value) => !value)}
        sidebarTab={sidebarTab}
        recommendedSiteId={recommendedSiteId}
        onRecommendedSiteChange={setRecommendedSiteId}
        onOpenSites={() => openSiteDetails(recommendedSiteId || 'G1')}
        onExplorePilot={explorePilot}
        onBackToCity={backToCity}
        summary={summary}
        errors={errors}
        loading={loading}
        selection={selection}
      >
        <LayerControl
          stage={stage}
          visibility={visibility}
          onToggle={toggleLayer}
          data={data}
          tractMode={tractMode}
          onTractModeChange={handleTractModeChange}
        />
        <Legend
          stage={stage}
          visibility={visibility}
          floodPlaceholder={summary.floodPlaceholder}
          tractMode={tractMode}
          tractsCollection={data.tracts}
        />
        <DetailCard selection={selection} onClose={() => setSelection(null)} onExplorePilot={explorePilot} />
      </StoryDrawer>

      {selection && stage === STAGES.pilot ? (
        <button className="mobile-detail-peek" type="button" onClick={() => setDrawerCollapsed(false)}>
          {selection.title} — details in panel
        </button>
      ) : null}
    </main>
  );
}
