const drawer = document.getElementById('detail-analysis');
function openTarget(hash) {
  if (!hash || hash === '#') return false;
  const target = document.getElementById(hash.slice(1));
  if (!target || (target!==drawer && !drawer.contains(target))) return false;
  drawer.open = true;
  return true;
}

if (openTarget(location.hash)) {
  requestAnimationFrame(() => document.getElementById(location.hash.slice(1))?.scrollIntoView());
}
window.addEventListener('hashchange', () => {
  if (openTarget(location.hash)) document.getElementById(location.hash.slice(1))?.scrollIntoView();
});
document.addEventListener('click', (event) => {
  const link = event.target.closest('a[href^="#"]');
  if (link) openTarget(link.hash);
});
