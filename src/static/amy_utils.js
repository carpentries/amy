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
  var emails, href, blank_email_selected;
  emails = $('input[type=checkbox][email]:checked')
    .map(function () { return $(this).attr("email"); });
  blank_email_selected = emails.is(function () { return this == ""; });
  if (blank_email_selected) {
    alert("We don't know email address of some of the selected persons. First, unselect them.");
  } else if (emails.length == 0) {
    alert("Select at least one person.");
  } else {
    href = "mailto:?bcc=" + emails.toArray().join(",");
    window.location.href = href;
  }
}

/* See http://learn.jquery.com/plugins/basic-plugin-creation/ */
$.fn.updateSelectAllCheckbox = function () {
  return this.each(function () {
    /* At this moment, `this` is "select all" checkbox. */

    var checkboxes = $(this).closest('form').find(':checkbox[respond-to-select-all-checkbox]');
    var checked = checkboxes.filter(':checked');
    if (checked.length == 0) { // all checkboxes are unchecked
      $(this).prop('checked', false);
      $(this).prop('indeterminate', false);
    } else if (checked.length == checkboxes.length) { // all checkboxes are checked
      $(this).prop('checked', true);
      $(this).prop('indeterminate', false);
    } else { // some checkboxes are checked and some are unchecked
      $(this).prop('checked', false);
      $(this).prop('indeterminate', true);
    }
    return this;
  });
};

/* See http://learn.jquery.com/plugins/basic-plugin-creation/ */
$.fn.updateIdsInHref = function () {
  // checked checkboxes
  var checked = $(this).closest('form').find(':checkbox[respond-to-select-all-checkbox]').filter(':checked');
  // current URL
  var href = $(this).attr('href');
  // make URI.js object out of the URL
  var uri = URI(href);

  // extend query params
  uri = uri.query(function (data) {
    var ids = [];
    checked.map(function () {
      ids.push($(this).val());
    });
    data.ids = ids.join(",");
  });

  // update URL with new query parameters
  $(this).attr('href', uri.toString());

  return this;
}


/* Select2 replaces <select> with its own elements, but doesn't link them with the field's <label>. */
function label_select2_container(container) {
  const select = container.previousElementSibling;
  if (!select || select.tagName != "SELECT") return; // e.g. an open dropdown

  const label = select.labels[0];
  if (label && !label.id) {
    label.id = `${select.id || select.name}-select2-label`;
  }
  const set_name = (element, ...extra_ids) => {
    if (label) {
      element.setAttribute("aria-labelledby", [label.id, ...extra_ids].join(" "));
    } else if (select.getAttribute("aria-label")) {
      element.setAttribute("aria-label", select.getAttribute("aria-label"));
    }
  };

  const selection = container.querySelector(".select2-selection");
  const value = container.querySelector(".select2-selection--single .select2-selection__rendered");
  const search = container.querySelector(".select2-search__field");
  if (value) {
    set_name(value);
    // announce both the label and the selected value
    if (selection) set_name(selection, value.id);
  } else if (selection) {
    set_name(selection);
  }
  if (search) set_name(search);
}

$(document).ready(function () {
  /* Label Select2 widgets, including ones that are initialised (again) later. */
  document.querySelectorAll(".select2-container").forEach(label_select2_container);
  new MutationObserver((mutations) => {
    mutations.forEach((mutation) => {
      mutation.addedNodes.forEach((node) => {
        if (node.nodeType != Node.ELEMENT_NODE) return;
        if (node.matches(".select2-container")) label_select2_container(node);
        node.querySelectorAll(".select2-container").forEach(label_select2_container);
      });
    });
  }).observe(document.body, { childList: true, subtree: true });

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
  $('a[amy-download-selected]').each(function (i, obj) {
    $(this).updateIdsInHref();
  });

  /*
  Add <input type="checkbox" select-all-checkbox> to your form to let user
  select/unselect all checkboxes with respond-to-select-all-checkbox attribute
  in the form with single click.

  Based on http://stackoverflow.com/a/2228401.
  */
  /* Select/unselect all checkboxes when users clicks on "select all" checkbox. */
  $('[select-all-checkbox]').change(function () {
    var checkboxes = $(this).closest('form').find(':checkbox[respond-to-select-all-checkbox]');
    if ($(this).is(':checked')) {
      checkboxes.prop('checked', true);
    } else {
      checkboxes.prop('checked', false);
    }
    // below runs `updateIdsInHref` for all matching <a> (`.each` is required)
    $(this).closest('form').find('a[amy-download-selected]').each(function (i, obj) {
      $(this).updateIdsInHref();
    });
  });

  /* When a checkbox is clicked, update "select all" checkbox state to checked,
  unchecked or indeterminate (neither checked nor unchecked) depending
  on the state of all checkboxes. */
  $('[respond-to-select-all-checkbox]').change(function () {
    $(this).closest('form').find(':checkbox[select-all-checkbox]').updateSelectAllCheckbox();
    // below runs `updateIdsInHref` for all matching <a> (`.each` is required)
    $(this).closest('form').find('a[amy-download-selected]').each(function (i, obj) {
      $(this).updateIdsInHref();
    });
  });

  /* Set "select all" checkboxes to proper initial state. */
  $(':checkbox[select-all-checkbox]').updateSelectAllCheckbox();

  /*
  Add <a bulk-email-on-click class="btn btn-primary">Mail selected people</a>
  to your form to let the user write email to a group of selected people. You
  need to set up emails addresses on checkboxes:

      <input type="checkbox" email="example@example.org">

  Blank emails and checkboxes without email attribute will be ignored.
  */
  $('[bulk-email-on-click]').click(function () {
    bulk_email();
  });


  /*
  When there is any autocomplete field with invalid value, prevent form
  submission. Focus on the invalid field when user tries to submit the form.
  */

  $('form').submit(function (event) {
    var invalidAutocompleteFields = $('.ui-autocomplete-input.ui-state-error');
    if (invalidAutocompleteFields.length > 0) {
      var firstInvalidField = invalidAutocompleteFields.first();
      firstInvalidField.focus();
      event.preventDefault();  // prevent submission
    }
  });

  /* Fix select2 widgets losing their focus. */
  $('select').on("select2:close", function () { $(this).focus(); });

  /* react on comment tab change: resize preview div */
  $('.comment-form a[data-bs-toggle="tab"]').on('shown.bs.tab', function (e) {
    var target_pane = $(e.target).attr("href");
    var prev_target_pane = $(e.relatedTarget).attr("href");

    if (target_pane == "#preview") {
      if ($(target_pane).height() < $(prev_target_pane).height()) {
        $(target_pane).height($(prev_target_pane).height());
      }
    }
  })

  /* Additional messages for forms: they show up when a specific value is
     entered into the field */

  // check initial value for this proficient computing level
  if ($("#id_computing_levels_3").is(":checked")) {
    $("#computing_levels_warning").removeClass("d-none");
  } else {
    $("#computing_levels_warning").addClass("d-none");
  }

  $("#id_computing_levels_3").change(function () {
    // show warning if someone selects "Proficient"
    if ($(this).is(':checked')) {
      $("#computing_levels_warning").removeClass("d-none");
    } else {
      $("#computing_levels_warning").addClass("d-none");
    }
  })

  // default cutoff time: 60 days
  var DEFAULT_WARNING_TIME = 1000 * 60 * 60 * 24 * 30 * 2;

  // check initial value for the preferred dates
  var preferredDatesEl = document.getElementById("id_preferred_dates");
  if (preferredDatesEl && preferredDatesEl.value) {
    var dp = Datepicker.getInstance(preferredDatesEl);
    if (dp) {
      // read current input value and today's date
      var value = dp.getDate();
      if (value) {
        var today = new Date();
        var time_diff = value.getTime() - today.getTime();

        // 2 months
        if (time_diff < DEFAULT_WARNING_TIME) {
          $("#preferred_dates_warning").removeClass("d-none");
        } else {
          $("#preferred_dates_warning").addClass("d-none");
        }
      }
    }
  }

  if (preferredDatesEl) {
    $(preferredDatesEl).on("changeDate input", function (e) {
      var dp = Datepicker.getInstance(preferredDatesEl);
      if (!dp) return;

      // read current input value and today's date
      var value = dp.getDate();
      if (!value) return;
      var today = new Date();
      var time_diff = value.getTime() - today.getTime();

      // 2 months
      if (time_diff < DEFAULT_WARNING_TIME) {
        $("#preferred_dates_warning").removeClass("d-none");
      } else {
        $("#preferred_dates_warning").addClass("d-none");
      }
    });
  }

  // when "TTT" tag is selected on new event form, automatically select
  // "TTT Open applications" checkbox
  $("#id_tags").on("change", function (event) {
    const checkbox = $("#id_open_TTT_applications");
    $.each(event.target.selectedOptions, function (idx, val) {
      if (val.text == "TTT") {
        checkbox.prop("checked", true);
      }
    })
  })
  // on page load, select the checkbox if "TTT" option was preselected
  $("#id_tags").find(":selected").each(function (idx, val) {
    const checkbox = $("#id_open_TTT_applications");
    if (val.text == "TTT") {
      checkbox.prop("checked", true);
    }
  })

  // warning for membership agreement duration != 1 year
  const agreement_duration_warning = $("#agreement_duration_warning");
  const agreement_start_el = document.getElementById("id_agreement_start");
  const agreement_end_el = document.getElementById("id_agreement_end");
  const duration_warning = function (start_el, end_el, warning_element) {
    const start_dp = Datepicker.getInstance(start_el);
    const end_dp = Datepicker.getInstance(end_el);
    if (!start_dp || !end_dp) return;
    const next_year = start_dp.getDate();
    const end_date = end_dp.getDate();

    if (next_year && end_date) {
      next_year.setFullYear(next_year.getFullYear() + 1);
      next_year.setDate(next_year.getDate() - 1);

      if (next_year.getTime() != end_date.getTime()) {
        warning_element.removeClass("d-none");
      } else {
        warning_element.addClass("d-none");
      }
    } else {
      warning_element.addClass("d-none");
    }
  }
  if (agreement_start_el && agreement_end_el && agreement_start_el.value && agreement_end_el.value) {
    duration_warning(agreement_start_el, agreement_end_el, agreement_duration_warning);
  }
  if (agreement_start_el) {
    $(agreement_start_el).on("changeDate input", function (e) {
      duration_warning(agreement_start_el, agreement_end_el, agreement_duration_warning);
    });
  }
  if (agreement_end_el) {
    $(agreement_end_el).on("changeDate input", function (e) {
      duration_warning(agreement_start_el, agreement_end_el, agreement_duration_warning);
    });
  }

  // assignment form autosubmit
  $("#id_assigned_to").on("change", function (e) {
    e.preventDefault();
    $("#assignment-form").trigger("submit");
  })

  // formset
  let formsetBody = document.querySelector('#formset [data-formset-body]');
  if (formsetBody) {
    $("#formset").formset();

    const attrName = "data-formset-form-deleted";
    const formDeletedObserverConfig = {
      attributes: true,
      attributeFilter: [attrName]
    };
    const formDeletedHandler = (mutations) => {
      mutations.forEach(mutation => {
        if (mutation.type == "attributes" && mutation.attributeName == attrName) {
          const fieldset = mutation.target;
          // indicate fieldset is discarded, but don't disable it
          // (disabled fields aren't sent by the browsers)
          fieldset.classList.add("d-none");
        }
      })
    };

    // handle new fieldsets
    new MutationObserver((mutations) => {
      mutations.forEach(mutation => {
        mutation.addedNodes.forEach(element => {
          if (element.tagName == "FIELDSET") {
            // mutation observer to watch for data attributes
            // added for each new fieldset
            new MutationObserver(formDeletedHandler).observe(element, formDeletedObserverConfig);
          }
        })
      })
    }).observe(formsetBody, {
      childList: true,
    });

    // set readonly on every select inside parent
    const readonly_selects = (parent, read_only) => {
      parent.querySelectorAll("select").forEach(select => {
        if (read_only) {
          select.setAttribute("readonly", "");
        } else {
          select.removeAttribute("readonly");
        }
      })
    }

    // set selects read-only when they don't have "Change" selected
    const fieldsets = document.querySelectorAll('#formset [data-formset-body] fieldset');
    fieldsets.forEach(fieldset => {
      const change_allowed = fieldset.querySelector('input[type=checkbox][data-form-editable-check]:checked');
      // set readonly on every select inside fieldset
      readonly_selects(fieldset, change_allowed === null);
    });

    // react on "change" button
    const editable_checkboxes = document.querySelectorAll('#formset [data-formset-body] fieldset input[type=checkbox][data-form-editable-check]');
    editable_checkboxes.forEach(checkbox => {
      checkbox.addEventListener('change', e => {
        readonly_selects(e.target.closest("fieldset"), !e.target.checked);
      });
    });
  }
});

// move focus to "search" field within select2 dropdown once it opens
$(document).on('select2:open', () => {
  document.querySelector('.select2-container--open .select2-search__field').focus();
});

window.addEventListener("load", () => {
  // Add tom-select to .tom-select widgets
  document.querySelectorAll('select.tom-select').forEach(
    el => {
      const tom_select = new TomSelect(el, {
        maxOptions: null,
        plugins: ['clear_button'],
      });
      // TomSelect takes the <label> over from the original <select>, which stays in the page
      const label_id = tom_select.control_input.getAttribute("aria-labelledby");
      if (label_id) el.setAttribute("aria-labelledby", label_id);
    }
  );
});
