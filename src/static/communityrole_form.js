document.addEventListener("DOMContentLoaded", () => {
  const field = (name) => document.getElementById(`id_communityrole-${name}`);

  let awardBadge; // hold badge filter for award selection
  AMYSelect.setLookupParams(field("award"), () => ({
    badge: awardBadge,
    person: field("person").value,
  }));
  AMYSelect.setLookupParams(field("generic_relation_pk"), () => {
    // not every role is linked to a generic object
    const contentType = field("generic_relation_content_type").value;
    return contentType ? { content_type: contentType } : null;
  });

  field("config")?.addEventListener("change", () => {
    // additional data is sent from the lookup view
    const data = AMYSelect.getData(field("config"));
    if (!data.id) return;

    awardBadge = data.award_badge_limit;

    field("award").required = data.link_to_award;
    field("membership").required = data.link_to_membership;
    field("partnerships").required = data.link_to_partnership;
    field("url").disabled = !data.additional_url;
    field("url").required = data.additional_url;
    if (!data.additional_url) {
      field("url").value = "";
    }
    field("generic_relation_content_type").value = data.generic_relation_content_type ?? "";
    if (!data.generic_relation_content_type) {
      AMYSelect.clear(field("generic_relation_pk"));
    }
  });
});
