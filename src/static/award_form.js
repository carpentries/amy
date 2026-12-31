document.addEventListener("DOMContentLoaded", () => {
  const person = document.querySelector("#id_award-person")?.value;
  const badge = document.querySelector("#id_award-badge")?.value;
  AMYSelect.setLookupParams("#id_award-event", () => ({ person, badge }));
});
