/* Checkbox saving functionality: saves checked checkboxes in sessionStorage
   (it's valid until user closes the tab) */

// encode Array with JSON to convert it to Storage object
function ArrayToStorage(data) {
  return JSON.stringify(data);
}

// decode Storage string result with JSON back into Array object
function StorageToArray(data) {
  return JSON.parse(data);
}

document.addEventListener("DOMContentLoaded", () => {
  const table = document.querySelector("#table-requests");
  if (!table || typeof(Storage) === "undefined") return;

  const storageName = "TrainingRequests";
  const load = () => StorageToArray(sessionStorage.getItem(storageName)) || [];
  const save = (ids) => sessionStorage.setItem(storageName, ArrayToStorage(ids));

  const checkboxes = Array.from(table.querySelectorAll("[respond-to-select-all-checkbox]"));
  const selectAll = table.querySelector("[select-all-checkbox]");

  // read checkboxes from storage and check them
  const saved = load();
  checkboxes.filter((checkbox) => saved.includes(checkbox.value)).forEach((checkbox) => {
    checkbox.checked = true;
  });
  // update "select all" checkbox and links for "*(Action)* selected"
  if (selectAll) updateSelectAllCheckbox(selectAll);
  document.querySelectorAll("a[amy-download-selected]").forEach(updateIdsInHref);

  // for each checkbox: save to / remove from storage upon a click
  checkboxes.forEach((checkbox) => {
    checkbox.addEventListener("change", () => {
      const ids = load().filter((id) => id !== checkbox.value);
      if (checkbox.checked) ids.push(checkbox.value);
      save(ids);
    });
  });

  // "select all" checkbox: update all checkboxes on this page, but keep the ones saved on other pages
  selectAll?.addEventListener("change", () => {
    const onThisPage = checkboxes.map((checkbox) => checkbox.value);
    const checked = checkboxes.filter((checkbox) => checkbox.checked).map((checkbox) => checkbox.value);
    save([...load().filter((id) => !onThisPage.includes(id)), ...checked]);
  });
});
