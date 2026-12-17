import { LAYER_GROUPS } from '../lib/constants.js';
import { countFeatures, featuresOf } from '../lib/geo.js';
import { formatNumber } from '../lib/format.js';
import { TRACT_MODE_OPTIONS } from '../lib/tracts.js';

const SWATCHES = {
  ntas: '#CBD5E1',
  candidates: '#E8B33C',
  flood: '#0B4F8C',
  brownsvilleBoundary: '#4F46E5',
  parks: '#237A3B',
  colpAll: '#C45C26',
  colpFinal: '#7A1F1F',
  gi: '#3B82A6',
  hub: '#B58900',
  hubsGardens: '#2F6B3B',
  hubsOpenSpace: '#1D4E89',
  hubsVacant: '#A35C00',
  tracts: '#2c7fb8',
};

function layerCount(layer, data) {
  if (layer.id === 'hubsGardens') {
    return featuresOf(data?.hubs).filter((f) => f.properties?.space_type === 'community_garden').length;
  }
  if (layer.id === 'hubsOpenSpace') {
    return featuresOf(data?.hubs).filter((f) => f.properties?.space_type === 'open_space').length;
  }
  if (layer.id === 'hubsVacant') {
    return featuresOf(data?.hubs).filter((f) => f.properties?.space_type === 'vacant_lot').length;
  }
  return countFeatures(data?.[layer.source]);
}

export default function LayerControl({
  stage,
  visibility,
  onToggle,
  onSetAll,
  data,
  tractMode,
  onTractModeChange,
}) {
  const groups = LAYER_GROUPS.filter((group) => group.stage === stage);

  return (
    <section className="panel-section" aria-label="Layer controls">
      <div className="panel-heading">
        <h2>Layers</h2>
        {stage === 'pilot' ? (
          <div className="layer-bulk">
            <button type="button" onClick={() => onSetAll(true)}>
              Select all
            </button>
            <button type="button" onClick={() => onSetAll(false)}>
              Remove all
            </button>
          </div>
        ) : (
          <span>Screening view</span>
        )}
      </div>
      {groups.map((group) => (
        <div key={group.id} className="layer-group">
          <h3>{group.title}</h3>
          {group.layers.map((layer) => {
            const count = layerCount(layer, data);
            const checked = Boolean(visibility[layer.id]);
            return (
              <div key={layer.id}>
                <label className="layer-row">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onToggle(layer.id)}
                  />
                  <span className="swatch" style={{ background: SWATCHES[layer.id] }} />
                  <span className="layer-label">{layer.label}</span>
                  <span className="layer-count">{count ? formatNumber(count) : ''}</span>
                </label>
                {layer.id === 'tracts' && stage === 'pilot' ? (
                  <fieldset className="tract-mode-fieldset" disabled={!checked}>
                    <legend className="sr-only">Census tract display mode</legend>
                    {TRACT_MODE_OPTIONS.map((option) => (
                      <label className="tract-mode-row" key={option.id}>
                        <input
                          type="radio"
                          name="tract-mode"
                          value={option.id}
                          checked={tractMode === option.id}
                          onChange={() => onTractModeChange(option.id)}
                        />
                        <span>{option.label}</span>
                      </label>
                    ))}
                  </fieldset>
                ) : null}
              </div>
            );
          })}
        </div>
      ))}
      <p className="fine-print">
        Amber circles sit inside the Cloudburst Hub. Crimson circles sit outside it.
      </p>
    </section>
  );
}
