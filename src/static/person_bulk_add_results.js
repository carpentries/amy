/* Review table on the person bulk-add confirmation page (used by CSV upload and Pretix import).

   `bulkAddResults` keeps track of which entries are selected for saving; the header checkbox
   selects/deselects all of them and shows an indeterminate state when only some are selected.

   `editableCell` lets the admin edit a cell's value after double-clicking it: Enter accepts the
   change, Escape reverts it. The form submits the input's value either way. */

document.addEventListener("alpine:init", () => {
  Alpine.data("bulkAddResults", () => ({
    // Row indices (as strings, same as the checkboxes' values) of the selected entries.
    selected: [],
    total: 0,

    init() {
      // Seed the selection from the checkboxes rendered by Django, before `x-model` takes over.
      const checkboxes = this.$root.querySelectorAll('input[name="selected"]');
      this.total = checkboxes.length;
      this.selected = Array.from(checkboxes)
        .filter((checkbox) => checkbox.checked)
        .map((checkbox) => checkbox.value);
    },

    get allSelected() {
      return this.total > 0 && this.selected.length === this.total;
    },

    get someSelected() {
      return this.selected.length > 0 && this.selected.length < this.total;
    },

    isSelected(index) {
      return this.selected.includes(String(index));
    },

    toggleAll(checked) {
      this.selected = checked
        ? Array.from(this.$root.querySelectorAll('input[name="selected"]'), (checkbox) => checkbox.value)
        : [];
    },
  }));

  Alpine.data("editableCell", (editable = true) => ({
    editable: editable,
    editing: false,
    changed: false,
    // Last accepted value, displayed when not editing.
    saved: "",

    init() {
      this.saved = this.$refs.input.value;
    },

    edit() {
      if (!this.editable) return;
      this.editing = true;
      this.$nextTick(() => this.$refs.input.focus());
    },

    accept() {
      this.saved = this.$refs.input.value;
      this.changed = true;
      this.editing = false;
    },

    revert() {
      this.$refs.input.value = this.saved;
      this.editing = false;
    },
  }));
});
