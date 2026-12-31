document.addEventListener("DOMContentLoaded", () => {
  const credits = document.querySelector("#id_credits");
  const tier = document.querySelector("#id_tier");
  const organisation = document.querySelector("#id_partner_organisation");
  const consortium = document.querySelector("#id_partner_consortium");
  const name = document.querySelector("#id_name");

  function updateCreditsField(tierData) {
    credits.disabled = !tierData.is_custom;
    if (!tierData.is_custom) {
      credits.value = tierData.credits ?? "";
    }
  }

  // On page load, fetch the selected tier's data from the API to initialise the credits field.
  if (tier.value) {
    fetch(`/api/v2/partnershiptier/${tier.value}`, { credentials: "same-origin" })
      .then((res) => res.json())
      .then((tierData) => updateCreditsField(tierData));
  } else {
    credits.disabled = true;
  }

  // The lookup view returns is_custom and credits alongside id and text.
  tier.addEventListener("change", () => updateCreditsField(AMYSelect.getData(tier)));

  // Organisation and consortium are mutually exclusive.
  organisation.addEventListener("change", () => {
    const { text } = AMYSelect.getData(organisation);

    consortium.disabled = Boolean(text);
    if (text) {
      // remove domain, displayed as "Name <domain>"
      name.value = text.slice(0, text.lastIndexOf("<") - 1);
    }
  });
  consortium.addEventListener("change", () => {
    organisation.disabled = Boolean(consortium.value);
  });
});
