/* Validation modal on the event details page.

   When the modal opens, the workshop metadata is fetched from the event website
   and validated client-side (see `workshop_metadata.js`). Results are rendered
   by Alpine in the modal body. */

document.addEventListener("alpine:init", () => {
  Alpine.data("eventValidation", (url) => ({
    url: url,
    loading: true,
    errors: [],
    warnings: [],

    async validate() {
      this.loading = true;
      this.errors = [];
      this.warnings = [];

      try {
        const raw = await fetchRawWorkshopMetadata(this.url);
        const result = validateWorkshopMetadata(raw);
        this.errors = result.errors;
        this.warnings = result.warnings;
      } catch (e) {
        this.errors = [e.message];
      } finally {
        this.loading = false;
      }
    },
  }));
});
