// DavidFood as an installable app: register the service worker and offer an "Install app" button when the browser allows it.
(function () {
  // Inside the DavidFood Android app: it is already installed, and WebView cannot print (the PDF button replaces it).
  var inApp = /DavidFoodAndroid\//.test(navigator.userAgent);
  if (inApp) {
    document.documentElement.classList.add('in-app');
    return;
  }
  if ('serviceWorker' in navigator && window.isSecureContext) {
    window.addEventListener('load', function () {
      navigator.serviceWorker.register('/sw.js', {scope: '/'}).catch(function () {});
    });
  }
  var deferred = null;
  var button = null;
  function standalone() {
    return window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone === true;
  }
  function dismissed() {
    try { return localStorage.getItem('df-install-dismissed') === '1'; } catch (e) { return false; }
  }
  function showButton() {
    if (button || standalone() || dismissed()) return;
    button = document.createElement('div');
    button.className = 'install-app';
    button.innerHTML = '<button type="button" class="install-app-main"><img src="' + (document.querySelector('link[rel="apple-touch-icon"]') || {}).href +
      '" alt="">Cài ứng dụng DavidFood</button><button type="button" class="install-app-close" aria-label="Ẩn gợi ý cài ứng dụng">×</button>';
    document.body.appendChild(button);
    button.querySelector('.install-app-main').addEventListener('click', function () {
      if (!deferred) return;
      deferred.prompt();
      deferred.userChoice.finally(function () { deferred = null; hide(); });
    });
    button.querySelector('.install-app-close').addEventListener('click', function () {
      try { localStorage.setItem('df-install-dismissed', '1'); } catch (e) {}
      hide();
    });
  }
  function hide() {
    if (button) { button.remove(); button = null; }
  }
  window.addEventListener('beforeinstallprompt', function (event) {
    event.preventDefault();
    deferred = event;
    showButton();
  });
  window.addEventListener('appinstalled', hide);
})();
