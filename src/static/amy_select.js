/**
 * Enhances every `<select class="tom-select">` with Tom Select.
 *
 * Widgets from `src/workshops/fields.py` describe their behaviour with data attributes:
 *   data-lookup-url          options are fetched from this lookup view
 *   data-dependent-fields    names of fields whose values narrow down the lookup
 *   data-tag-separators      users can add their own values, ended with any of these characters
 *   data-allow-clear         "false" hides the "clear" button
 *   data-placeholder         text displayed when nothing is selected
 *
 * Scripts of individual pages should use `AMYSelect` (at the bottom of this file).
 * User's changes are announced with native "change" events on the original `<select>`.
 */
const AMYSelect = (() => {
  // Functions returning additional lookup parameters, keyed by the <select>.
  const lookupParams = new WeakMap();

  const toElement = (target) => (typeof target === "string" ? document.querySelector(target) : target);

  /* Find a field by name; within formsets and prefixed forms names look like `prefix-name`. */
  function findRelatedField(element, name) {
    const scope = element.closest("[data-formset-form]") || element.form || document;
    return scope.querySelector(`[name="${name}"]`) || scope.querySelector(`[name$="-${name}"]`);
  }

  function dependentFieldNames(element) {
    return (element.dataset.dependentFields || "").split(/\s+/).filter(Boolean);
  }

  function lookupUrl(element, params, term, page) {
    const url = new URL(element.dataset.lookupUrl, window.location.href);
    const append = (name, value) => {
      if (Array.isArray(value)) {
        value.forEach((item) => url.searchParams.append(`${name}[]`, item));
      } else if (value !== undefined && value !== null) {
        url.searchParams.set(name, value);
      }
    };

    dependentFieldNames(element).forEach((name) => {
      const field = findRelatedField(element, name);
      if (!field) return;
      append(name, field.multiple ? Array.from(field.selectedOptions, (option) => option.value) : field.value);
    });
    Object.entries(params).forEach(([name, value]) => append(name, value));
    append("page", page);
    if (term) append("term", term);
    return url;
  }

  /* Settings for selects with options fetched from the lookup views. */
  function remoteSettings(element) {
    let results = new Set(); // IDs returned by the server for current search term
    let request = null; // AbortController of the request in progress
    let nextPage = null;
    let term = "";

    async function fetchPage(page) {
      const getParams = lookupParams.get(element);
      const params = getParams ? getParams() : {};
      if (params === null) {
        nextPage = null;
        return [];
      }

      const controller = new AbortController();
      request = controller;
      nextPage = null;

      let data = { results: [], more: false };
      try {
        const response = await fetch(lookupUrl(element, params, term, page), {
          credentials: "same-origin",
          signal: controller.signal,
        });
        if (!response.ok) throw new Error(`Lookup failed with status ${response.status}`);
        data = await response.json();
      } catch (error) {
        if (!controller.signal.aborted) console.error(error);
      }
      // A newer request took over, or the dropdown was closed.
      if (controller.signal.aborted) return null;

      request = null;
      nextPage = data.more ? page + 1 : null;
      return data.results;
    }

    function cancel(select) {
      if (!request) return;
      request.abort();
      request = null;
      select.loading = Math.max(select.loading - 1, 0);
      if (!select.loading) select.wrapper.classList.remove(select.settings.loadingClass);
    }

    async function loadMore(select) {
      if (request || nextPage === null) return;
      const options = await fetchPage(nextPage);
      if (options === null) return;

      const { scrollTop } = select.dropdown_content;
      const activeValue = select.activeOption?.dataset.value;
      options.forEach((option) => results.add(String(option.id)));
      select.loadCallback(options, []);
      // Dropdown was rendered anew, bring user back to where they were.
      if (activeValue !== undefined) select.setActiveOption(select.getOption(activeValue), false);
      select.dropdown_content.scrollTop = scrollTop;
    }

    return {
      valueField: "id",
      labelField: "text",
      searchField: ["text"],
      loadThrottle: 200,
      shouldLoad: () => true,
      // The server decides what matches: it may search in fields not present in the label.
      score: () => (option) => (results.has(String(option.id)) ? 1 : 0),
      async load(query, callback) {
        cancel(this);
        this.loadedSearches = {};
        term = query;

        const options = await fetchPage(1);
        if (options === null) return;

        results = new Set(options.map((option) => String(option.id)));
        this.clearOptions(); // keeps selected options
        callback(options);
      },
      onInitialize() {
        // Results may depend on other fields, so they're fetched every time dropdown opens.
        let opened = false;
        const open = () => {
          if (opened) return;
          opened = true;
          this.clearOptions();
          this.load("");
        };
        this.on("focus", open);
        this.on("dropdown_open", open);
        this.on("dropdown_close", () => {
          opened = false;
          nextPage = null;
          cancel(this);
          this.clearOptions();
        });

        const content = this.dropdown_content;
        content.addEventListener("scroll", () => {
          if (content.scrollHeight - content.scrollTop - content.clientHeight < 50) loadMore(this);
        });
      },
    };
  }

  /* Settings for selects which let users enter their own values. */
  function tagSettings(element) {
    const pattern = new RegExp(`[${element.dataset.tagSeparators}]`);

    return {
      create: true,
      persist: false,
      splitOn: pattern,
      onInitialize() {
        this.control_input.addEventListener("input", (event) => {
          if (event.inputType === "insertFromPaste") return; // handled by `splitOn`
          const parts = this.control_input.value.split(pattern);
          if (parts.length < 2) return;
          const rest = parts.pop();
          parts.map((part) => part.trim()).filter(Boolean).forEach((part) => this.createItem(part));
          this.setTextboxValue(rest.trimStart());
        });
      },
    };
  }

  /* Tom Select reads these attributes only once, but forms change them dynamically. */
  function syncAttributes(element, select) {
    const sync = () => {
      const readOnly = element.hasAttribute("readonly");
      if (element.disabled !== select.isDisabled) element.disabled ? select.disable() : select.enable();
      if (readOnly !== Boolean(select.isReadOnly)) select.setReadOnly(readOnly);
      if (element.required !== select.isRequired) {
        select.isRequired = element.required;
        select.refreshState();
      }
    };
    sync();
    new MutationObserver(sync).observe(element, { attributeFilter: ["disabled", "readonly", "required"] });
  }

  /* Tom Select takes the <label> over from the original <select>, which stays in the page:
     name both of them. */
  function labelControl(element, select) {
    const labelId = select.control_input.getAttribute("aria-labelledby");
    if (labelId) element.setAttribute("aria-labelledby", labelId);
  }

  function init(element) {
    if (element.tomselect) return element.tomselect;

    const plugins = [];
    if (element.multiple) plugins.push("remove_button");
    if (element.dataset.allowClear !== "false") plugins.push("clear_button");

    const settings = { maxOptions: null, plugins };
    if (element.dataset.placeholder) settings.placeholder = element.dataset.placeholder;
    if (element.dataset.lookupUrl) Object.assign(settings, remoteSettings(element));
    if (element.dataset.tagSeparators) Object.assign(settings, tagSettings(element));

    const select = new TomSelect(element, settings);
    labelControl(element, select);
    syncAttributes(element, select);
    return select;
  }

  /* Enhance all selects inside `root`, except for templates of formset forms. */
  function initAll(root = document) {
    root.querySelectorAll('select.tom-select:not([name*="__prefix__"])').forEach(init);
  }

  /* When a field changes, clear selection in fields which depend on it. */
  function clearDependentFields(event) {
    const { name } = event.target;
    if (!name) return;
    document.querySelectorAll("select[data-dependent-fields]").forEach((element) => {
      const dependsOnTarget = dependentFieldNames(element).some(
        (field) => findRelatedField(element, field) === event.target
      );
      if (dependsOnTarget) clear(element);
    });
  }

  /* Data of the selected option, including any extra values sent by the lookup view;
     an empty object if nothing is selected. */
  function getData(target) {
    const select = toElement(target)?.tomselect;
    return select?.options[select.items[0]] || {};
  }

  /* Remove selection. "change" event is only sent if something was selected. */
  function clear(target) {
    const select = toElement(target)?.tomselect;
    if (select?.items.length) select.clear();
  }

  /* Send additional parameters to the lookup view. `getParams` is called before each request;
     when it returns null, no request is made and there are no options to choose from. */
  function setLookupParams(target, getParams) {
    const element = toElement(target);
    if (element) lookupParams.set(element, getParams);
  }

  document.addEventListener("DOMContentLoaded", () => initAll());
  document.addEventListener("change", clearDependentFields);

  return { init, initAll, getData, clear, setLookupParams };
})();
