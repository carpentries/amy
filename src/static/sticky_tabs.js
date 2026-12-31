/* Remember the open tab in the URL.

   Add `data-sticky-tabs` attribute to the element containing Bootstrap tabs. The tab matching the hash
   in the URL is opened on page load and when user goes back / forward in the browser history. */

function stickyTabs(container) {
  const tabs = Array.from(container.querySelectorAll('a[data-bs-toggle="tab"]'));

  const showTabFromHash = () => {
    const tab = tabs.find((tab) => tab.getAttribute("href") === window.location.hash);
    if (tab) bootstrap.Tab.getOrCreateInstance(tab).show();
  };

  tabs.forEach((tab) => {
    // `pushState` changes the hash without scrolling the page
    tab.addEventListener("click", () => history.pushState(null, "", tab.getAttribute("href")));
  });
  window.addEventListener("hashchange", showTabFromHash);

  showTabFromHash();
}

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-sticky-tabs]").forEach(stickyTabs);
});
