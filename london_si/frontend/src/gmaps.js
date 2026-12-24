// Loads the Google Maps JavaScript API once, with the key served by /api/meta/
let pending;

export function loadMaps(key) {
  if (window.google?.maps?.OverlayView) return Promise.resolve(window.google.maps);
  if (!pending) {
    pending = new Promise((resolve, reject) => {
      window.__lslMaps = () => Promise.all([
        window.google.maps.importLibrary('maps'),
        window.google.maps.importLibrary('core'),
      ]).then(() => resolve(window.google.maps), reject);
      // Google calls this when the key is wrong, restricted or has no billing
      window.gm_authFailure = () => window.dispatchEvent(new Event('maps-auth-failure'));
      const script = document.createElement('script');
      script.src = 'https://maps.googleapis.com/maps/api/js?'
        + new URLSearchParams({ key, callback: '__lslMaps', loading: 'async', v: 'weekly' });
      script.async = true;
      script.onerror = () => {
        pending = null;
        script.remove();
        reject(new Error('Google Maps could not be downloaded. Check your connection.'));
      };
      document.head.appendChild(script);
    });
  }
  return pending;
}

// An HTML price button positioned on the map (needs no Google "map ID")
export function createPin(maps, position, onClick, onHover) {
  class Pin extends maps.OverlayView {
    constructor() {
      super();
      this.el = document.createElement('button');
      this.el.type = 'button';
      this.el.className = 'pin';
      this.el.addEventListener('click', onClick);
      this.el.addEventListener('mouseenter', onHover);
      maps.OverlayView.preventMapHitsAndGesturesFrom(this.el);
    }
    onAdd() { this.getPanes().overlayMouseTarget.appendChild(this.el); }
    draw() {
      const point = this.getProjection()?.fromLatLngToDivPixel(new maps.LatLng(position));
      if (point) { this.el.style.left = point.x + 'px'; this.el.style.top = point.y + 'px'; }
    }
    onRemove() { this.el.remove(); }
  }
  return new Pin();
}
