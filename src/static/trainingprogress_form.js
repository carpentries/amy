/*
TrainingProgress forms: show/hide training and url fields, depending on
selected TrainingProgress type.
*/
function updateTrainingProgressForm(typeField) {
    const type = typeField.selectedOptions[0]?.text;
    const form = typeField.closest("form");
    const toggle = (name, visible) => {
        const div = form.querySelector(`#div_id_${name}`);
        if (div) div.hidden = !visible;
    };
    const setValue = (name, value) => {
        const field = form.querySelector(`#id_${name}`);
        if (field) field.value = value;
    };

    const isTraining = type === "Training";
    toggle("event", isTraining);
    if (!isTraining) AMYSelect.clear(form.querySelector("#id_event"));

    const isGetInvolved = type === "Get Involved";
    ["url", "involvement_type", "date", "trainee_notes"].forEach((name) => toggle(name, isGetInvolved));
    if (!isGetInvolved) {
        setValue("url", "");
        setValue("date", "");
        form.querySelectorAll("input[name=involvement_type]").forEach((input) => {
            input.checked = false;
        });
    }
}

document.addEventListener("DOMContentLoaded", () => {
    const typeField = document.querySelector("form.training-progress #id_requirement");
    if (typeField) {
        typeField.addEventListener("change", () => updateTrainingProgressForm(typeField));
        updateTrainingProgressForm(typeField);
    }

    const trainee = document.querySelector("#id_trainee")?.value;
    AMYSelect.setLookupParams("#id_event", () => ({ trainee }));
});
