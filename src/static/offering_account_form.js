document.addEventListener("DOMContentLoaded", () => {
  const accountType = document.querySelector("#id_account_type");

  AMYSelect.setLookupParams("#id_generic_relation_pk", () => {
    const allowed = ["individual", "organisation", "consortium", "partnership"];
    return { content_type_name: allowed.includes(accountType?.value) ? accountType.value : null };
  });
});
