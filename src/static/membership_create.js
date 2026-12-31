document.addEventListener("DOMContentLoaded", () => {
  const organization = document.querySelector("#id_main_organization");
  const name = document.querySelector("#id_name");

  organization?.addEventListener("change", () => {
    // `fullname` is additional data sent from the lookup view
    const { fullname } = AMYSelect.getData(organization);

    // only write the new name if "name" field is empty
    if (fullname && name && !name.value) {
      name.value = fullname;
    }
  });
});
