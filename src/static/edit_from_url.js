/**
 * Import / update event form fields from a workshop URL.
 * Fetches metadata directly from GitHub (browser-side) using fetchWorkshopMetadata()
 * defined in workshop_metadata.js.
 */

function _field(selector) {
    return document.querySelector(selector);
}

/** Set a value of a regular field; does nothing when the field isn't on the page. */
function _setValue(selector, value) {
    const field = _field(selector);
    if (field) field.value = value ?? "";
}

/** Set a value of a regular field only if the field is empty. */
function _setValueIfEmpty(selector, value) {
    if (_field(selector)?.value === "") _setValue(selector, value);
}

/**
 * Set a value on a `<select>` enhanced with Tom Select (see amy_select.js).
 *
 * Tom Select hides the original `<select>` and keeps its own state, so
 * the change must go through the widget. It emits the native "input" / "change"
 * events other code relies on (eg. Alpine's `x-model` on the country field).
 */
function _setSelectValue(selector, value) {
    _field(selector)?.tomselect?.setValue(value);
}

/** Replace contacts, which are free-form tags, with the given list. */
function _setContacts(contacts) {
    const select = _field("#id_contact")?.tomselect;
    if (!select) return;
    select.clear(true);
    select.clearOptions();
    contacts.forEach(contact => select.addOption({ value: contact, text: contact }));
    select.setValue(contacts);
}

function _fillEventForm(data) {
    _setValue("#id_slug", data.slug);
    _setValue("#id_start", data.start);
    _setValue("#id_end", data.end);
    _setValue("#id_reg_key", data.reg_key);
    _setValue("#id_url", data._sourceUrl);

    // languages are only available through the lookup view,
    // so we're not going to fill the language for now

    _setContacts(data.contact);

    _setValue("#id_venue", data.venue);
    _setValue("#id_address", data.address);
    _setSelectValue('#id_country', data.country);
    _setValue("#id_latitude", data.latitude);
    _setValue("#id_longitude", data.longitude);
}

function _peopleComment(data) {
    return "INSTRUCTORS: " + data.instructors.join(", ") + "\n\n" +
        "HELPERS: " + data.helpers.join(", ");
}

/** Mark the URL field as valid and close the modal. */
function _importSucceeded(urlSelector, modalSelector) {
    _field(urlSelector).classList.remove("is-invalid");
    _field("#url_help").classList.remove("invalid-feedback");
    _field("#error_message").classList.add("d-none");
    bootstrap.Modal.getOrCreateInstance(modalSelector).hide();
}

function _importFailed(urlSelector, error) {
    _field(urlSelector).classList.add("is-invalid");
    _field("#url_help").classList.add("invalid-feedback");
    _field("#error_message").textContent = error.message;
    _field("#error_message").classList.remove("d-none");
}

async function import_from_url(url) {
    const data = await fetchWorkshopMetadata(url);
    data._sourceUrl = url;

    _importSucceeded("#event_import_url", "#import_url_modal");

    _fillEventForm(data);
    _setValue("#id_comment", _peopleComment(data));
}

async function update_from_url(url, action) {
    const data = await fetchWorkshopMetadata(url);
    data._sourceUrl = url;

    _importSucceeded("#event_update_url", "#update_url_modal");

    switch (action) {
        case 'overwrite':
            _fillEventForm(data);
            _setValue("#id_comment", _peopleComment(data));
            break;

        case 'skip':
        default:
            _setValueIfEmpty("#id_slug", data.slug);
            _setValueIfEmpty("#id_start", data.start);
            _setValueIfEmpty("#id_end", data.end);
            _setValueIfEmpty("#id_reg_key", data.reg_key);
            _setValueIfEmpty("#id_url", data._sourceUrl);

            // languages are only available through the lookup view,
            // so we're not going to fill the language for now

            if (!_field("#id_contact")?.selectedOptions.length) { _setContacts(data.contact); }
            _setValueIfEmpty("#id_venue", data.venue);
            _setValueIfEmpty("#id_address", data.address);
            if (!_field("#id_country")?.value) { _setSelectValue("#id_country", data.country); }
            _setValueIfEmpty("#id_latitude", data.latitude);
            _setValueIfEmpty("#id_longitude", data.longitude);

            _setValue("#id_comment", (_field("#id_comment")?.value ?? "") + _peopleComment(data));
            break;
    }
}

/** Run `action` when the form is submitted; the submit button is disabled in the meantime. */
function _onImportSubmit(formSelector, urlSelector, action) {
    const form = _field(formSelector);
    form?.addEventListener("submit", async (e) => {
        e.preventDefault();

        const button = form.querySelector("button[type=submit]");
        button.disabled = true;
        try {
            await action(new FormData(form));
        } catch (error) {
            _importFailed(urlSelector, error);
        } finally {
            button.disabled = false;
        }
    });
}

document.addEventListener("DOMContentLoaded", () => {
    _onImportSubmit("#import_url_form", "#event_import_url", (data) => import_from_url(data.get("url")));
    _onImportSubmit("#update_url_form", "#event_update_url", (data) =>
        update_from_url(data.get("url"), data.get("event_update_action")));
});
