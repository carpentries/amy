/* Add and discard forms in a Django formset.

   Used by `membership_formset.html` and `accountowner_formset.html`:
     #formset[data-formset-prefix]     contains the whole formset, including the management form
     [data-formset-body]               contains the forms
     [data-formset-form]               a single form
     template[data-formset-empty-form] HTML of a new form, with `__prefix__` in place of its index
     [data-formset-add]                button adding a new form
     [data-formset-delete-button]      button discarding a new form
     [data-form-editable-check]        checkbox allowing changes to a form saved earlier */

function setupFormset(formset) {
  const body = formset.querySelector("[data-formset-body]");
  const emptyForm = formset.querySelector("template[data-formset-empty-form]");
  const addButton = formset.querySelector("[data-formset-add]");

  const managementField = (name) => formset.querySelector(`[name="${formset.dataset.formsetPrefix}-${name}"]`);
  const totalForms = managementField("TOTAL_FORMS");
  const maxForms = parseInt(managementField("MAX_NUM_FORMS").value, 10);

  const forms = () => Array.from(body.querySelectorAll("[data-formset-form]"));
  const deleteCheckbox = (form) => form.querySelector('input[type="checkbox"][name$="-DELETE"]');

  // forms marked for deletion don't count towards the limit
  const updateAddButton = () => {
    addButton.disabled = forms().filter((form) => !deleteCheckbox(form)?.checked).length >= maxForms;
  };

  const discardForm = (form) => {
    const checkbox = deleteCheckbox(form);
    if (checkbox) {
      // The form has to be sent, because forms are numbered; server ignores new forms marked for deletion.
      checkbox.checked = true;
      form.classList.add("d-none");
    } else {
      // Forms can't be deleted only when there's a limit of one form, so there's nothing to renumber.
      form.remove();
      totalForms.value = forms().length;
    }
    updateAddButton();
  };

  const addForm = () => {
    const index = forms().length;
    const template = document.createElement("template");
    template.innerHTML = emptyForm.innerHTML.replaceAll("__prefix__", index);
    const form = template.content.querySelector("[data-formset-form]");

    body.append(form);
    totalForms.value = index + 1;
    AMYSelect.initAll(form);
    form.querySelector("[data-formset-delete-button]").addEventListener("click", () => discardForm(form));
    updateAddButton();
  };

  addButton.addEventListener("click", addForm);
  body.addEventListener("change", updateAddButton);
  updateAddButton();

  // selects in forms saved earlier are read-only until "Change" is checked
  forms().forEach((form) => {
    const editable = form.querySelector("[data-form-editable-check]");
    const updateSelects = () => {
      form.querySelectorAll("select").forEach((select) => select.toggleAttribute("readonly", !editable?.checked));
    };
    editable?.addEventListener("change", updateSelects);
    updateSelects();
  });
}

document.addEventListener("DOMContentLoaded", () => setupFormset(document.querySelector("#formset")));
