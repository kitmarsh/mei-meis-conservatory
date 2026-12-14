/**
 * @fileoverview Behaviour for the Our Animals page (animals.html).
 *
 * Loads animals and lookup lists from the JSON API, draws the table and the edit form,
 * and sends adds, edits, deletes and photo uploads back to the server. All text is
 * inserted with textContent, never innerHTML, so nothing from the database is parsed as HTML.
 */
'use strict';

// Seconds a status message stays visible, and seconds the "click again to delete" prompt stays armed.
const MESSAGE_SECONDS = 6;
const CONFIRM_SECONDS = 5;
// Value of the "+ Add a new ..." option in the diet and feeding schedule dropdowns.
const NEW_OPTION = 'new';

// Everything the page knows: data from the API, what the signed-in employee may do, and what they are doing.
const state = {
  animals: [],
  habitats: [],
  feedingSchedules: [],
  diets: [],
  // Permissions reported by the server for the signed-in employee.
  canEdit: false,
  canDelete: false,
  // UI state: adding a new animal, delete waiting for a second click, the selected row, and the filters.
  isNew: false,
  deleteArmed: false,
  selectedId: null,
  query: '',
  habitatFilter: 'ALL',
};

/** DOM references, filled in by init(). */
const el = {};
let messageTimer = null;
let confirmTimer = null;

/**
 * Builds an element; children are added as text so nothing is parsed as HTML.
 * @param {string} tag
 * @param {!Object} props
 * @param {...(Node|string)} children
 * @return {!HTMLElement}
 */
function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value !== null && value !== undefined && value !== false) {
      node.setAttribute(key, value === true ? '' : value);
    }
  }
  node.append(...children);
  return node;
}

/**
 * Shows a temporary status message above the animals list.
 * @param {string} text The message.
 * @param {boolean=} isError True to style it as an error.
 */
function showMessage(text, isError = false) {
  clearTimeout(messageTimer);
  el.message.textContent = text;
  el.message.className = isError ? 'admin-message error' : 'admin-message';
  el.message.hidden = false;
  messageTimer = setTimeout(() => {
    el.message.hidden = true;
  }, MESSAGE_SECONDS * 1000);
}

/**
 * Calls the JSON API with the CSRF token attached.
 * @param {string} path
 * @param {!Object=} options
 * @return {!Promise<*>}
 */
async function api(path, options = {}) {
  // The CSRF token comes from the <meta> tag rendered by animals.html.
  const token = document.querySelector('meta[name="csrf-token"]').content;
  const headers = {'Accept': 'application/json', 'X-CSRFToken': token};
  // Skip the JSON header for file uploads so the browser sets the multipart type and boundary itself.
  if (options.body && !(options.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
  }
  const res = await fetch(
      path, {...options, headers, credentials: 'same-origin'});
  // A 401 means the session expired, so send the person back to the login page.
  if (res.status === 401) {
    window.location.href = el.main.dataset.loginUrl;
    throw new Error('Please log in again.');
  }
  // Not every response has a JSON body, so a parsing failure is tolerated.
  let payload = null;
  try {
    payload = await res.json();
  } catch (err) {
    payload = null;
  }
  if (!res.ok) {
    throw new Error(
        (payload && payload.error) || `Request failed (${res.status})`);
  }
  return payload;
}

/** @return {?Object} The selected animal. */
function selectedAnimal() {
  return state.animals.find((a) => a.id === state.selectedId) || null;
}

/** @return {!Array<!Object>} Animals that pass the search and habitat filter. */
function filteredAnimals() {
  const query = state.query.trim().toLowerCase();
  return state.animals.filter((animal) => {
    const matchesSearch = !query ||
        animal.name.toLowerCase().includes(query) ||
        animal.species.toLowerCase().includes(query);
    const matchesHabitat = state.habitatFilter === 'ALL' ||
        String(animal.habitat_id) === state.habitatFilter;
    return matchesSearch && matchesHabitat;
  });
}

/**
 * Small photo (or placeholder) for a table row or the form.
 * @param {?string} url
 * @param {string} alt
 * @return {!Node}
 */
function photoNode(url, alt) {
  if (!url) {
    return h('span', {}, '🖼️');
  }
  const img = h('img', {src: url, alt});
  img.addEventListener('error', () => img.replaceWith(h('span', {}, '🖼️')));
  return img;
}

/**
 * Fills the habitat filter and the habitat, feeding schedule and diet dropdowns from the state.
 */
function renderHabitatControls() {
  const filter = el.habitatFilter;
  filter.replaceChildren(
      h('option', {value: 'ALL'}, 'All habitats'),
      ...state.habitats.map(
          (hab) => h('option', {value: String(hab.id)}, hab.name)));
  filter.value = state.habitatFilter;

  el.habitat.replaceChildren(...state.habitats.map(
      (hab) => h('option', {value: String(hab.id)}, hab.name)));

  // Feeding schedule and diet each start with a "none" choice and end with an "add new" choice.
  el.feeding.replaceChildren(
      h('option', {value: ''}, 'No schedule'),
      ...state.feedingSchedules.map(
          (item) => h('option', {value: String(item.id)}, item.label)),
      h('option', {value: NEW_OPTION}, '+ Add a new schedule\u2026'));
  el.diet.replaceChildren(
      h('option', {value: ''}, 'No diet'),
      ...state.diets.map(
          (item) => h('option', {value: String(item.id)}, item.label)),
      h('option', {value: NEW_OPTION}, '+ Add a new diet\u2026'));
}

/** Shows the extra inputs when "+ Add a new ..." is chosen. */
function syncNewBoxes() {
  el.newDietBox.hidden = el.diet.value !== NEW_OPTION || el.diet.disabled;
  el.newFeedingBox.hidden =
      el.feeding.value !== NEW_OPTION || el.feeding.disabled;
}

/**
 * Redraws the animals table for the current search text and habitat filter.
 */
function renderTable() {
  const rows = filteredAnimals();
  el.tableBody.replaceChildren(...rows.map((animal) => {
    // The selected animal's row is highlighted, unless the form is in "add" mode.
    const selected = !state.isNew && animal.id === state.selectedId;
    const row = h(
        'tr', {class: selected ? 'zd-selected' : null},
        h('td', {}, h('div', {class: 'zd-photo-preview'},
                      photoNode(animal.photo_url, animal.name))),
        h('td', {class: 'zd-row-name'}, animal.name),
        h('td', {}, animal.species),
        h('td', {}, animal.habitat || '—'),
        h('td', {class: 'zd-text-right'},
          h('button', {type: 'button', class: 'zd-action-btn'},
            selected ? 'Viewing' : (state.canEdit ? 'Edit' : 'View'))));
    // Clicking anywhere on a row selects that animal.
    row.addEventListener('click', () => select(animal.id));
    return row;
  }));

  // Placeholder row when nothing matches or there are no animals yet.
  if (!rows.length) {
    el.tableBody.append(h(
        'tr', {}, h('td', {colspan: '5'},
                    state.animals.length ? 'No animals match your search.' :
                                           'No animals have been added yet.')));
  }
  el.totalBadge.textContent = `${state.animals.length} records`;
  el.showingCount.textContent =
      `Showing ${rows.length} of ${state.animals.length} records`;
}

/**
 * Cancels a pending delete: resets the button text and stops the confirmation timer.
 */
function disarmDelete() {
  clearTimeout(confirmTimer);
  state.deleteArmed = false;
  el.deleteBtn.textContent = 'Delete animal';
}

/**
 * Shows the photo button and the exact filename the photo must have.
 * @param {?Object} animal The saved animal being shown, or null.
 */
function renderPhotoControls(animal) {
  const canUpload = state.canEdit && Boolean(animal);
  el.photoBtn.hidden = !canUpload;
  el.photoBtn.textContent = animal && animal.photo_url ? 'Replace photo' : 'Add photo';
  if (!state.canEdit) {
    el.photoHelp.textContent = '';
  } else if (state.isNew) {
    el.photoHelp.textContent = 'Save the animal first, then add its photo.';
  } else if (animal && animal.photo_filename) {
    el.photoHelp.textContent =
        `Photo file must be named "${animal.photo_filename}" (JPEG, under 5 MB).`;
  } else if (animal) {
    el.photoHelp.textContent =
        'Use letters and numbers only in the name before adding a photo.';
  } else {
    el.photoHelp.textContent = '';
  }
  el.photoBtn.disabled = Boolean(animal) && !animal.photo_filename;
}

/**
 * Empties the optional fields.
 * @param {boolean=} onlyExtras Leave name, species, schedule and notes alone.
 */
function clearForm(onlyExtras = false) {
  if (!onlyExtras) {
    el.name.value = el.species.value = el.feeding.value = el.notes.value = '';
  }
  el.desc.value = el.dob.value = el.weight.value = el.diet.value = '';
  el.newDietGroup.value = el.newDietFoods.value = el.newFeedingTimes.value = '';
}

/**
 * Redraws the edit form and the photo controls for the current selection.
 * People who may not edit see the same fields, but read-only.
 */
function renderForm() {
  // "animal" is null when adding a new record or when nothing is selected.
  const animal = state.isNew ? null : selectedAnimal();
  const hasRecord = state.isNew || Boolean(animal);
  const editable = hasRecord && state.canEdit;

  // Only people allowed to edit can type in the fields.
  [el.name, el.species, el.habitat, el.feeding, el.notes, el.desc, el.dob,
   el.weight, el.diet, el.newDietGroup, el.newDietFoods, el.newFeedingTimes,
  ].forEach((field) => {
    field.disabled = !editable;
  });
  el.addBtn.hidden = !state.canEdit;
  el.saveBtn.hidden = !state.canEdit;
  el.cancelBtn.hidden = !state.canEdit;
  el.deleteBtn.hidden = !(state.canDelete && animal);
  renderPhotoControls(animal);
  el.saveBtn.textContent = state.isNew ? 'Add animal' : 'Save changes';
  el.formError.hidden = true;
  disarmDelete();

  // Add mode: show a blank form.
  if (state.isNew) {
    el.title.textContent = 'Add animal';
    el.subtitle.textContent = 'Fill in the details for the new animal';
    clearForm();
    if (state.habitats.length) {
      el.habitat.value = String(state.habitats[0].id);
    }
    el.photoPreview.replaceChildren(h('span', {}, '🖼️'));
    el.photoStatus.textContent = 'No photo added';
    syncNewBoxes();
    el.name.focus();
    return;
  }

  el.title.textContent = state.canEdit ? 'Edit animal' : 'Animal details';
  // Nothing selected yet: show an empty, disabled form.
  if (!animal) {
    el.subtitle.textContent = 'Select an animal to see its record';
    clearForm();
    syncNewBoxes();
    el.photoPreview.replaceChildren(h('span', {}, '🖼️'));
    el.photoStatus.textContent = 'No photo added';
    return;
  }

  // An existing animal: fill the form from the API record.
  el.subtitle.textContent = state.canEdit ?
      `Editing ${animal.name}` :
      `${animal.name} (view only)`;
  el.name.value = animal.name;
  el.species.value = animal.species;
  el.habitat.value = String(animal.habitat_id);
  el.feeding.value = animal.feeding_schedule_id === null ?
      '' :
      String(animal.feeding_schedule_id);
  el.notes.value = animal.care_notes;
  clearForm(true);
  el.desc.value = animal.animal_desc;
  el.dob.value = animal.date_of_birth_iso;
  el.weight.value = animal.weight === null ? '' : String(animal.weight);
  el.diet.value = animal.diet_id === null ? '' : String(animal.diet_id);
  syncNewBoxes();
  el.photoPreview.replaceChildren(photoNode(animal.photo_url, animal.name));
  el.photoStatus.textContent =
      animal.photo_url ? 'Photo attached' : 'No photo added';
}

/** @param {number} id */
function select(id) {
  state.isNew = false;
  state.selectedId = id;
  renderTable();
  renderForm();
}

/**
 * Fetches the animals and lookup lists from the API and draws the whole page.
 */
async function load() {
  try {
    const data = await api(el.main.dataset.apiUrl);
    state.animals = data.animals;
    state.habitats = data.habitats;
    state.feedingSchedules = data.feeding_schedules;
    state.diets = data.diets;
    state.canEdit = data.can_edit;
    state.canDelete = data.can_delete;
    // Keep the current selection if it still exists; otherwise select the first animal.
    if (!selectedAnimal()) {
      state.selectedId = state.animals.length ? state.animals[0].id : null;
    }
    renderHabitatControls();
    renderTable();
    renderForm();
  } catch (err) {
    el.showingCount.textContent = 'Could not load animals.';
    showMessage(err.message, true);
  }
}

/** @return {!Object} The form values as the API expects them. */
function formValues() {
  const values = {
    name: el.name.value,
    species: el.species.value,
    habitat_id: Number(el.habitat.value),
    care_notes: el.notes.value,
    animal_desc: el.desc.value,
    date_of_birth: el.dob.value,
    weight: el.weight.value,
    feeding_schedule_id: null,
    diet_id: null,
  };
  // Choosing "add new" sends the new details so the server creates the row; otherwise send the chosen id.
  if (el.feeding.value === NEW_OPTION) {
    values.new_feeding_schedule = {feeding_times: el.newFeedingTimes.value};
  } else if (el.feeding.value !== '') {
    values.feeding_schedule_id = Number(el.feeding.value);
  }
  if (el.diet.value === NEW_OPTION) {
    values.new_diet = {
      diet_group: el.newDietGroup.value,
      food_items: el.newDietFoods.value,
    };
  } else if (el.diet.value !== '') {
    values.diet_id = Number(el.diet.value);
  }
  return values;
}

/** Keeps the list sorted by name, like the server does. */
function sortAnimals() {
  state.animals.sort((a, b) => a.name.localeCompare(b.name));
}

/** Reloads the diet and schedule lists (a save may have added to them). */
async function refreshLists() {
  try {
    const data = await api(el.main.dataset.apiUrl);
    state.diets = data.diets;
    state.feedingSchedules = data.feeding_schedules;
    renderHabitatControls();
  } catch (err) {
    // The save itself worked; the lists refresh on the next page load.
  }
}

/** @param {!Event} event */
async function save(event) {
  event.preventDefault();
  const animal = selectedAnimal();
  if (!state.canEdit || (!state.isNew && !animal)) {
    return;
  }
  const creating = state.isNew;
  el.formError.hidden = true;
  el.saveBtn.disabled = true;
  try {
    const saved = await api(
        creating ? el.main.dataset.apiUrl :
                   `${el.main.dataset.apiUrl}/${animal.id}`,
        {
          method: creating ? 'POST' : 'PUT',
          body: JSON.stringify(formValues()),
        });
    if (creating) {
      state.animals.push(saved);
    } else {
      state.animals = state.animals.map((a) => (a.id === saved.id ? saved : a));
    }
    sortAnimals();
    state.isNew = false;
    state.selectedId = saved.id;
    // Reload the lists, because this save may have created a new diet or feeding schedule.
    await refreshLists();
    renderTable();
    renderForm();
    showMessage(creating ? `Added ${saved.name}.` : `Saved changes to ${saved.name}.`);
  } catch (err) {
    el.formError.textContent = err.message;
    el.formError.hidden = false;
  } finally {
    el.saveBtn.disabled = false;
  }
}

/** Checks the chosen file's name in the browser, then uploads it. */
async function uploadPhoto() {
  const animal = selectedAnimal();
  const file = el.photoInput.files[0];
  el.photoInput.value = '';  // allow choosing the same file again
  if (!animal || !file || !state.canEdit) {
    return;
  }
  el.formError.hidden = true;
  // Reject a wrongly named file here for a quick message. The server checks the name again.
  if (file.name !== animal.photo_filename) {
    el.formError.textContent =
        `The file must be named "${animal.photo_filename}" ` +
        `(the animal's name in lowercase with no spaces, then .jpg). ` +
        `You chose "${file.name}".`;
    el.formError.hidden = false;
    return;
  }

  // FormData is sent as multipart; api() leaves the Content-Type to the browser.
  const body = new FormData();
  body.append('photo', file, file.name);
  el.photoBtn.disabled = true;
  el.photoBtn.textContent = 'Uploading…';
  try {
    const saved = await api(
        `${el.main.dataset.apiUrl}/${animal.id}/photo`, {method: 'POST', body});
    state.animals = state.animals.map((a) => (a.id === saved.id ? saved : a));
    renderTable();
    renderForm();
    showMessage(`Saved the photo for ${saved.name}.`);
  } catch (err) {
    el.formError.textContent = err.message;
    el.formError.hidden = false;
    renderPhotoControls(animal);
  }
}

/**
 * Switches the form to "add animal" mode.
 */
function startNew() {
  state.isNew = true;
  renderTable();
  renderForm();
}

/** Cancel: leave "add" mode, or discard unsaved edits. */
function cancel() {
  if (state.isNew) {
    state.isNew = false;
    if (!selectedAnimal() && state.animals.length) {
      state.selectedId = state.animals[0].id;
    }
    renderTable();
  }
  renderForm();
}

/** Two-step delete: the first click asks to confirm, the second deletes. */
async function remove() {
  const animal = selectedAnimal();
  if (!animal || !state.canDelete) {
    return;
  }
  if (!state.deleteArmed) {
    state.deleteArmed = true;
    el.deleteBtn.textContent = `Click again to delete ${animal.name}`;
    confirmTimer = setTimeout(disarmDelete, CONFIRM_SECONDS * 1000);
    return;
  }
  disarmDelete();
  el.deleteBtn.disabled = true;
  try {
    await api(`${el.main.dataset.apiUrl}/${animal.id}`, {method: 'DELETE'});
    state.animals = state.animals.filter((a) => a.id !== animal.id);
    state.selectedId = state.animals.length ? state.animals[0].id : null;
    renderTable();
    renderForm();
    showMessage(`Deleted ${animal.name}.`);
  } catch (err) {
    el.formError.textContent = err.message;
    el.formError.hidden = false;
  } finally {
    el.deleteBtn.disabled = false;
  }
}

/**
 * Looks up the page elements, attaches the event listeners and starts loading data.
 * Does nothing on pages that do not contain #animals-main.
 */
function init() {
  el.main = document.getElementById('animals-main');
  if (!el.main) {
    return;
  }
  // References to the page elements used by the functions above.
  el.message = document.getElementById('page-message');
  el.tableBody = document.getElementById('animalsTableBody');
  el.search = document.getElementById('searchInput');
  el.habitatFilter = document.getElementById('habitatFilter');
  el.totalBadge = document.getElementById('totalBadge');
  el.showingCount = document.getElementById('showingCount');
  el.form = document.getElementById('editForm');
  el.title = document.getElementById('editTitle');
  el.subtitle = document.getElementById('editSubtitle');
  el.photoPreview = document.getElementById('formPhotoPreview');
  el.photoStatus = document.getElementById('photoStatusText');
  el.photoBtn = document.getElementById('photoBtn');
  el.photoInput = document.getElementById('photoInput');
  el.photoHelp = document.getElementById('photoHelp');
  el.name = document.getElementById('animalName');
  el.species = document.getElementById('animalSpecies');
  el.habitat = document.getElementById('animalHabitat');
  el.feeding = document.getElementById('feedingSchedule');
  el.diet = document.getElementById('animalDiet');
  el.desc = document.getElementById('animalDesc');
  el.dob = document.getElementById('animalDob');
  el.weight = document.getElementById('animalWeight');
  el.newDietBox = document.getElementById('newDietBox');
  el.newDietGroup = document.getElementById('newDietGroup');
  el.newDietFoods = document.getElementById('newDietFoods');
  el.newFeedingBox = document.getElementById('newFeedingBox');
  el.newFeedingTimes = document.getElementById('newFeedingTimes');
  el.notes = document.getElementById('careNotes');
  el.formError = document.getElementById('formError');
  el.saveBtn = document.getElementById('saveBtn');
  el.cancelBtn = document.getElementById('cancelBtn');
  el.deleteBtn = document.getElementById('deleteBtn');
  el.addBtn = document.getElementById('addAnimalBtn');

  // Event listeners.
  el.search.addEventListener('input', () => {
    state.query = el.search.value;
    renderTable();
  });
  el.habitatFilter.addEventListener('change', () => {
    state.habitatFilter = el.habitatFilter.value;
    renderTable();
  });
  el.diet.addEventListener('change', syncNewBoxes);
  el.feeding.addEventListener('change', syncNewBoxes);
  el.cancelBtn.addEventListener('click', cancel);
  el.deleteBtn.addEventListener('click', remove);
  el.addBtn.addEventListener('click', startNew);
  el.photoBtn.addEventListener('click', () => el.photoInput.click());
  el.photoInput.addEventListener('change', uploadPhoto);
  el.form.addEventListener('submit', save);

  // Fetch the data and draw the page.
  load();
}

// Wait for the DOM so init() can find its elements.
document.addEventListener('DOMContentLoaded', init);
