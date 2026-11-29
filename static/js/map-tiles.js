// Base map tiles with automatic failover: if a provider's tiles fail to load (blocked network, outage), the next one is used.
// All are free for light, attributed use; attribution is required by their terms and shown in the map corner.
(() => {
  // (CARTO basemaps now require an API key and answer with a watermark image instead of an error, so they are not used.)
  const TILES = [
    {url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
     options: {maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}},
    {url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',
     options: {maxZoom: 19, attribution: 'Powered by <a href="https://www.esri.com/">Esri</a> &mdash; Sources: Esri, HERE, Garmin, &copy; OpenStreetMap contributors'}},
  ];
  const KEY = 'davidfood-tiles';
  const remembered = () => { try { return Number(sessionStorage.getItem(KEY)) || 0; } catch { return 0; } };
  const remember = index => { try { sessionStorage.setItem(KEY, String(index)); } catch { /* blocked storage */ } };

  window.addBaseTiles = function addBaseTiles(map, index = remembered()) {
    const provider = TILES[index] || TILES[0];
    // OSM's tile policy asks for a Referer; send only the origin, never the page path.
    const layer = L.tileLayer(provider.url, {...provider.options, referrerPolicy: 'strict-origin-when-cross-origin'}).addTo(map);
    let loaded = 0, failed = 0, switched = false;
    layer.on('tileload', () => { loaded += 1; if (loaded === 1) remember(index); });
    layer.on('tileerror', () => {
      failed += 1;
      // switch when most tiles fail, not only when every one does (a provider that throttles us still lets a few through).
      // (no layer.off(): Leaflet unbinds the layer's map events through its own 'remove' listener)
      if (!switched && failed >= 4 && failed > loaded * 3 && TILES[index + 1]) {
        switched = true;
        map.removeLayer(layer);
        remember(index + 1);
        addBaseTiles(map, index + 1);
      }
    });
    return layer;
  };
})();
