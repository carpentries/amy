document.addEventListener("DOMContentLoaded", () => {
  // only values changed by the user narrow down the memberships
  const params = {};
  ["person", "role", "event"].forEach((name) => {
    document.querySelector(`#id_task-${name}`)?.addEventListener("change", (e) => {
      params[name] = e.target.value;
    });
  });

  AMYSelect.setLookupParams("#id_task-seat_membership", () => params);
});
