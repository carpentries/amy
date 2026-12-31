// show 'id_instructor_availability' if preferred dates < 2mo away OR "other" specified
document.addEventListener("DOMContentLoaded", () => {
    const cutoffTime = 1000 * 60 * 60 * 24 * 30 * 2; // default cutoff time: 60 days
    const instructorAvail = document.getElementById("div_id_instructor_availability");
    const instructorAvailInput = document.getElementById("id_instructor_availability");
    const preferredDatesEl = document.getElementById("id_preferred_dates");
    const otherDatesInput = document.getElementById("id_other_preferred_dates");
    if (!instructorAvail || !instructorAvailInput) return;

    const toggle = (visible) => {
        instructorAvail.classList.toggle("d-none", !visible);
        instructorAvailInput.required = visible;
    };

    const logic = () => {
        if (preferredDatesEl?.value) {
            const selectedDate = preferredDatesEl.datepicker?.getDate();
            if (selectedDate) toggle(selectedDate.getTime() - Date.now() < cutoffTime);
        } else {
            toggle(!!otherDatesInput?.value);
        }
    };
    logic();

    preferredDatesEl?.addEventListener("changeDate", logic);
    preferredDatesEl?.addEventListener("input", logic);
    otherDatesInput?.addEventListener("change", logic);
});
