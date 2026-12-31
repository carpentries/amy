/* A file with functionality that is enabled on each page. */

function bulk_email() {
  /*
  Look at all selected <input type="checkbox" email="example@example.org">
  tags on the webpage and join email addresses using comma as a separator
  (i.e. "first@example.org,second@example.org").

  If there is no selected checkbox with email address, display alert. If
  any of the selected email addresses is blank, display alert. Otherwise,
  open email client and pass those addresses.
  */
  const emails = Array.from(
    document.querySelectorAll('input[type="checkbox"][email]:checked'),
    (checkbox) => checkbox.getAttribute("email"),
  );
  if (emails.includes("")) {
    alert("We don't know email address of some of the selected persons. First, unselect them.");
  } else if (emails.length == 0) {
    alert("Select at least one person.");
  } else {
    window.location.href = "mailto:?bcc=" + emails.join(",");
  }
}

/* Checkboxes controlled by the "select all" checkbox from the same form as `element`. */
function respondingCheckboxes(element) {
  const form = element.closest("form");
  return form ? Array.from(form.querySelectorAll('input[type="checkbox"][respond-to-select-all-checkbox]')) : [];
}

/* Set "select all" checkbox to checked, unchecked or indeterminate (neither checked nor unchecked)
   depending on the state of all checkboxes it controls. */
function updateSelectAllCheckbox(selectAll) {
  const checkboxes = respondingCheckboxes(selectAll);
  const checkedCount = checkboxes.filter((checkbox) => checkbox.checked).length;
  selectAll.checked = checkedCount > 0 && checkedCount === checkboxes.length;
  selectAll.indeterminate = checkedCount > 0 && checkedCount < checkboxes.length;
}

/* Put IDs of the checked checkboxes in the link's `ids` query parameter. */
function updateIdsInHref(link) {
  const ids = respondingCheckboxes(link)
    .filter((checkbox) => checkbox.checked)
    .map((checkbox) => checkbox.value);
  const uri = URI(link.getAttribute("href")).query((data) => {
    data.ids = ids.join(",");
  });
  link.setAttribute("href", uri.toString());
}


document.addEventListener("DOMContentLoaded", function () {
  /* Enable Bootstrap Tooltips by default. */
  document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach(function (el) {
    new bootstrap.Tooltip(el);
  });

  /*
  Enable Bootstrap Popovers by default.

  Example usage:

  <span class="btn btn-primary"
        data-bs-toggle="popover"
        data-bs-content="Content of a popup">Hover, focus or click me!</span>
  */
  document.querySelectorAll('[data-bs-toggle="popover"]').forEach(function (el) {
    new bootstrap.Popover(el, { placement: "auto" });
  });

  /* Some pages may have checkboxes in tables selected by default; in those
  cases, we should update URL in a[amy-download-selected] when the page
  loads. */
  document.querySelectorAll("a[amy-download-selected]").forEach(updateIdsInHref);

  /*
  Add <input type="checkbox" select-all-checkbox> to your form to let user
  select/unselect all checkboxes with respond-to-select-all-checkbox attribute
  in the form with single click.

  Based on http://stackoverflow.com/a/2228401.
  */
  /* Select/unselect all checkboxes when users clicks on "select all" checkbox. */
  document.querySelectorAll("[select-all-checkbox]").forEach((selectAll) => {
    selectAll.addEventListener("change", () => {
      respondingCheckboxes(selectAll).forEach((checkbox) => {
        checkbox.checked = selectAll.checked;
      });
      selectAll.closest("form")?.querySelectorAll("a[amy-download-selected]").forEach(updateIdsInHref);
    });
  });

  /* When a checkbox is clicked, update "select all" checkbox state to checked,
  unchecked or indeterminate (neither checked nor unchecked) depending
  on the state of all checkboxes. */
  document.querySelectorAll("[respond-to-select-all-checkbox]").forEach((checkbox) => {
    checkbox.addEventListener("change", () => {
      const form = checkbox.closest("form");
      form?.querySelectorAll("[select-all-checkbox]").forEach(updateSelectAllCheckbox);
      form?.querySelectorAll("a[amy-download-selected]").forEach(updateIdsInHref);
    });
  });

  /* Set "select all" checkboxes to proper initial state. */
  document.querySelectorAll("[select-all-checkbox]").forEach(updateSelectAllCheckbox);

  /*
  Add <a bulk-email-on-click class="btn btn-primary">Mail selected people</a>
  to your form to let the user write email to a group of selected people. You
  need to set up emails addresses on checkboxes:

      <input type="checkbox" email="example@example.org">

  Blank emails and checkboxes without email attribute will be ignored.
  */
  document.querySelectorAll("[bulk-email-on-click]").forEach((button) => {
    button.addEventListener("click", bulk_email);
  });

  /* Additional messages for forms: they show up when a specific value is
     entered into the field */

  const toggleWarning = (selector, visible) => {
    document.querySelector(selector)?.classList.toggle("d-none", !visible);
  };

  // show warning if someone selects "Proficient" computing level
  const proficientLevel = document.querySelector("#id_computing_levels_3");
  const updateComputingLevelsWarning = () => {
    toggleWarning("#computing_levels_warning", !!proficientLevel?.checked);
  };
  updateComputingLevelsWarning();
  proficientLevel?.addEventListener("change", updateComputingLevelsWarning);

  // show warning if the preferred dates are sooner than 60 days from now
  const DEFAULT_WARNING_TIME = 1000 * 60 * 60 * 24 * 30 * 2;
  const preferredDatesEl = document.getElementById("id_preferred_dates");
  const updatePreferredDatesWarning = () => {
    const date = preferredDatesEl?.datepicker?.getDate();
    if (!date) return;
    toggleWarning("#preferred_dates_warning", date.getTime() - Date.now() < DEFAULT_WARNING_TIME);
  };
  updatePreferredDatesWarning();
  ["changeDate", "input"].forEach((name) => {
    preferredDatesEl?.addEventListener(name, updatePreferredDatesWarning);
  });

  // when "TTT" tag is selected on new event form (also on page load), automatically select
  // "TTT Open applications" checkbox
  const tags = document.querySelector("#id_tags");
  const openApplications = document.querySelector("#id_open_TTT_applications");
  const selectOpenApplications = () => {
    if (openApplications && Array.from(tags?.selectedOptions || []).some((option) => option.text == "TTT")) {
      openApplications.checked = true;
    }
  };
  selectOpenApplications();
  tags?.addEventListener("change", selectOpenApplications);

  // warning for membership agreement duration != 1 year
  const agreementStartEl = document.getElementById("id_agreement_start");
  const agreementEndEl = document.getElementById("id_agreement_end");
  const updateDurationWarning = () => {
    const nextYear = agreementStartEl?.datepicker?.getDate();
    const endDate = agreementEndEl?.datepicker?.getDate();
    if (nextYear && endDate) {
      nextYear.setFullYear(nextYear.getFullYear() + 1);
      nextYear.setDate(nextYear.getDate() - 1);
    }
    toggleWarning("#agreement_duration_warning", nextYear && endDate && nextYear.getTime() != endDate.getTime());
  };
  updateDurationWarning();
  [agreementStartEl, agreementEndEl].forEach((element) => {
    ["changeDate", "input"].forEach((name) => element?.addEventListener(name, updateDurationWarning));
  });
});
