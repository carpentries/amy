document.addEventListener("DOMContentLoaded", () => {
  const awardedEl = document.getElementById("id_award-awarded");
  if (awardedEl) {
    new Datepicker(awardedEl, {
      buttonClass: "btn",
      format: "yyyy-mm-dd",
      todayHighlight: true,
    });
  }
  $("#tabs").stickyTabs();

  const field = (name) => document.getElementById(`id_communityrole-${name}`);

  let awardBadge; // hold badge filter for award selection
  let contentType;
  AMYSelect.setLookupParams(field("award"), () => ({
    badge: awardBadge,
    person: field("person").value,
  }));
  AMYSelect.setLookupParams(field("generic_relation_pk"), () => ({ content_type: contentType }));

  field("config")?.addEventListener("change", () => {
    // additional data is sent from the lookup view
    const data = AMYSelect.getData(field("config"));
    if (!data.id) return;

    awardBadge = data.award_badge_limit;
    contentType = data.generic_relation_content_type;

    field("award").required = data.link_to_award;
    field("membership").required = data.link_to_membership;
    field("url").disabled = !data.additional_url;
    field("url").required = data.additional_url;
    if (!data.additional_url) {
      field("url").value = "";
    }
    field("generic_relation_content_type").value = contentType ?? "";
    if (!contentType) {
      AMYSelect.clear(field("generic_relation_pk"));
    }
  });
});
