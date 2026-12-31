document.addEventListener("DOMContentLoaded", () => {
  const accountType = document.querySelector("#id_account_type");

  AMYSelect.setLookupParams("#id_generic_relation_pk", () => {
    const allowed = ["individual", "organisation", "consortium", "partnership"];
    return allowed.includes(accountType?.value) ? { content_type_name: accountType.value } : null;
  });
});
