// 1. Mock Data (Replace with backend GET response later)
let animals = [
  {
    id: 1,
    code: "ZD-001",
    name: "Po",
    species: "Red panda",
    habitat: "Temperate Territory",
    photoUrl: "",
    feedingSchedule: "Morning and afternoon. See the approved care plan for details.",
    careNotes: "Check the daily keeper log for enrichment and any updates to the care plan."
  },
  {
    id: 2,
    code: "ZD-002",
    name: "Mei Mei",
    species: "Snow leopard",
    habitat: "Temperate Territory",
    photoUrl: "",
    feedingSchedule: "Once daily in the late afternoon.",
    careNotes: "Monitor cold-weather enrichment platforms."
  },
  {
    id: 3,
    code: "ZD-003",
    name: "Momo",
    species: "Japanese macaque",
    habitat: "Temperate Territory",
    photoUrl: "",
    feedingSchedule: "Morning foraging mix and afternoon produce.",
    careNotes: "Observe troop social dynamics near hot spring pool."
  },
  {
    id: 4,
    code: "ZD-004",
    name: "Arlington",
    species: "Polar bear",
    habitat: "Polar Circle",
    photoUrl: "",
    feedingSchedule: "Morning fish scatter and afternoon enrichment feed.",
    careNotes: "Water chiller logs verified every 4 hours."
  },
  {
    id: 5,
    code: "ZD-005",
    name: "Private",
    species: "Gentoo penguin",
    habitat: "Penguins & Puffins",
    photoUrl: "",
    feedingSchedule: "Hand-fed herring twice daily.",
    careNotes: "Track nesting pebble behavior during spring."
  }
];

// 2. Application State
let selectedAnimalId = animals[0].id;
let searchQuery = "";
let selectedHabitat = "ALL";
let pendingPhotoUrl = "";

// 3. DOM Elements
const tableBody = document.getElementById("animalsTableBody");
const searchInput = document.getElementById("searchInput");
const habitatFilter = document.getElementById("habitatFilter");
const totalBadge = document.getElementById("totalBadge");
const showingCount = document.getElementById("showingCount");

const editForm = document.getElementById("editForm");
const editSubtitle = document.getElementById("editSubtitle");
const formPhotoPreview = document.getElementById("formPhotoPreview");
const photoStatusText = document.getElementById("photoStatusText");
const photoInput = document.getElementById("photoInput");

const nameInput = document.getElementById("animalName");
const speciesInput = document.getElementById("animalSpecies");
const habitatInput = document.getElementById("animalHabitat");
const feedingInput = document.getElementById("feedingSchedule");
const notesInput = document.getElementById("careNotes");
const cancelBtn = document.getElementById("cancelBtn");

// 4. Initialize Page
function init() {
  populateHabitatDropdown();
  renderTable();
  loadAnimalIntoForm(selectedAnimalId);
}

// Populate unique habitats into filter select
function populateHabitatDropdown() {
  const uniqueHabitats = [...new Set(animals.map((a) => a.habitat))];
  habitatFilter.innerHTML = `<option value="ALL">All habitats</option>`;
  uniqueHabitats.forEach((habitat) => {
    const option = document.createElement("option");
    option.value = habitat;
    option.textContent = habitat;
    habitatFilter.appendChild(option);
  });
}

// Filter & render table rows
function renderTable() {
  const filtered = animals.filter((animal) => {
    const matchesSearch =
      animal.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      animal.species.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesHabitat =
      selectedHabitat === "ALL" || animal.habitat === selectedHabitat;
    return matchesSearch && matchesHabitat;
  });

  tableBody.innerHTML = "";

  filtered.forEach((animal) => {
    const isSelected = animal.id === selectedAnimalId;
    const tr = document.createElement("tr");
    if (isSelected) tr.classList.add("selected");

    const photoHTML = animal.photoUrl
      ? `<img src="${animal.photoUrl}" alt="${animal.name}" />`
      : `<span>🖼️</span>`;

    tr.innerHTML = `
      <td><div class="photo-preview">${photoHTML}</div></td>
      <td class="animal-name">${animal.name}</td>
      <td>${animal.species}</td>
      <td>${animal.habitat}</td>
      <td class="text-right">
        <button type="button" class="action-btn">
          ${isSelected ? "Editing" : "Edit"}
        </button>
      </td>
    `;

    tr.addEventListener("click", () => {
      selectedAnimalId = animal.id;
      loadAnimalIntoForm(animal.id);
      renderTable();
    });

    tableBody.appendChild(tr);
  });

  totalBadge.textContent = `${animals.length} records`;
  showingCount.textContent = `Showing ${filtered.length} of ${animals.length} records`;
}

// Load selected record into right-hand form
function loadAnimalIntoForm(id) {
  const animal = animals.find((a) => a.id === id);
  if (!animal) return;

  editSubtitle.textContent = `${animal.name} · ${animal.code}`;
  nameInput.value = animal.name;
  speciesInput.value = animal.species;
  habitatInput.value = animal.habitat;
  feedingInput.value = animal.feedingSchedule;
  notesInput.value = animal.careNotes;

  pendingPhotoUrl = animal.photoUrl;
  updateFormPhotoPreview(animal.photoUrl);
}

function updateFormPhotoPreview(url) {
  if (url) {
    formPhotoPreview.innerHTML = `<img src="${url}" alt="Animal preview" />`;
    photoStatusText.textContent = "Photo attached";
  } else {
    formPhotoPreview.innerHTML = `<span>🖼️</span>`;
    photoStatusText.textContent = "No photo added";
  }
}

// 5. Event Listeners
searchInput.addEventListener("input", (e) => {
  searchQuery = e.target.value;
  renderTable();
});

habitatFilter.addEventListener("change", (e) => {
  selectedHabitat = e.target.value;
  renderTable();
});

photoInput.addEventListener("change", (e) => {
  const file = e.target.files[0];
  if (!file) return;
  pendingPhotoUrl = URL.createObjectURL(file);
  updateFormPhotoPreview(pendingPhotoUrl);
});

cancelBtn.addEventListener("click", () => {
  loadAnimalIntoForm(selectedAnimalId);
});

// Save changes (Ready for backend API integration)
editForm.addEventListener("submit", async (e) => {
  e.preventDefault();

  const updatedData = {
    name: nameInput.value.trim(),
    species: speciesInput.value.trim(),
    habitat: habitatInput.value.trim(),
    feedingSchedule: feedingInput.value.trim(),
    careNotes: notesInput.value.trim(),
    photoUrl: pendingPhotoUrl
  };

  /* 
  // --- BACKEND HANDOFF EXAMPLE ---
  // When your team's API is ready, uncomment this block:
  const response = await fetch(`/api/animals/${selectedAnimalId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(updatedData)
  });
  const savedRecord = await response.json();
  */

  // Update local state
  animals = animals.map((animal) =>
    animal.id === selectedAnimalId ? { ...animal, ...updatedData } : animal
  );

  populateHabitatDropdown();
  habitatFilter.value = selectedHabitat;
  loadAnimalIntoForm(selectedAnimalId);
  renderTable();
});

init();