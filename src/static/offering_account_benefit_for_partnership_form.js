document.addEventListener("DOMContentLoaded", () => {
  function handleDateFields(record) {
    const startEl = document.getElementById("id_start_date");
    const endEl = document.getElementById("id_end_date");

    if (record.agreement_start && startEl) {
      const dp = startEl.datepicker;
      if (dp) dp.setDate(record.agreement_start);
      startEl.setAttribute("disabled", "disabled");
    } else if (startEl) {
      startEl.removeAttribute("disabled");
    }
    if (record.agreement_end && endEl) {
      const dp = endEl.datepicker;
      if (dp) dp.setDate(record.agreement_end);
      endEl.setAttribute("disabled", "disabled");
    } else if (endEl) {
      endEl.removeAttribute("disabled");
    }
  }
  function handleRegistrationCode(record) {
    const registrationCode = document.getElementById("id_registration_code");
    registrationCode.disabled = Boolean(record.id);
    registrationCode.required = !record.id;
  }
  function handleDiscount(record) {
    document.getElementById("id_discount").disabled = Boolean(record.id);
  }

  // Selected partnership is cleared automatically when the account changes, because the
  // widget is defined with `dependent_fields`.
  const partnership = document.getElementById("id_partnership");
  partnership.addEventListener("change", () => {
    const record = AMYSelect.getData(partnership);
    handleDateFields(record);
    handleRegistrationCode(record);
    handleDiscount(record);
  });
});
