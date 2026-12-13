
document.addEventListener('DOMContentLoaded', () => {
    const tableBody = document.getElementById('animalsTableBody');
    const totalBadge = document.getElementById('totalBadge');
    const showingCount = document.getElementById('showingCount');

    const searchInput = document.getElementById('searchInput');
    const habitatFilter = document.getElementById('habitatFilter');

    const editForm = document.getElementById('editForm');
    const photoInput = document.getElementById('photoInput');

    let animals = [];
    let selectedAnimalId = null;

    // Load animals from Flask
    async function loadAnimals() {
        try {
            const response = await fetch('/api/animals');

            if (!response.ok) {
                throw new Error('Could not load animals.');
            }

            animals = await response.json();

            populateHabitatFilter();
            displayAnimals(animals);

        } catch (error) {
            console.error(error);
            tableBody.innerHTML =
                '<tr><td colspan="5">Unable to load animals.</td></tr>';
        }
    }

    // Load habitats from Flask
    async function loadHabitats() {
        try {
            const response = await fetch('/api/habitats');

            if (!response.ok) {
                throw new Error('Could not load habitats.');
            }

            const habitats = await response.json();
            const select = document.getElementById('animalHabitat');

            select.innerHTML =
                '<option value="">Select a habitat</option>';

            habitats.forEach(habitat => {
                const option = document.createElement('option');
                option.value = habitat.id;
                option.textContent = habitat.name;
                select.appendChild(option);
            });

        } catch (error) {
            console.error('Habitat loading error:', error);
        }
    }

    // Populate the directory filter
    function populateHabitatFilter() {
        const habitats = [
            ...new Set(animals.map(a => a.habitat).filter(Boolean))
        ];

        habitatFilter.innerHTML =
            '<option value="ALL">All habitats</option>';

        habitats.forEach(habitat => {
            const option = document.createElement('option');
            option.value = habitat;
            option.textContent = habitat;
            habitatFilter.appendChild(option);
        });
    }

    // Display animal records
    function displayAnimals(data) {
        tableBody.innerHTML = '';

        data.forEach(animal => {
            const row = document.createElement('tr');

            const photoCell = document.createElement('td');

            if (animal.image_filename) {
              const img = document.createElement('img');

              img.src = `/frontend/images/${encodeURIComponent(animal.image_filename)}`;
              img.alt = animal.name;
              img.className = 'animal-thumbnail';

              img.onerror = () => {
                  photoCell.textContent = 'Image unavailable';
              };

              photoCell.appendChild(img);
            } else {
              photoCell.textContent = 'No photo';
            }

            const nameCell = document.createElement('td');
            nameCell.textContent = animal.name || '';

            const speciesCell = document.createElement('td');
            speciesCell.textContent = animal.species || '';

            const habitatCell = document.createElement('td');
            habitatCell.textContent = animal.habitat || 'Unknown';

            const actionCell = document.createElement('td');
            actionCell.className = 'zd-text-right';

            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = 'Edit';
            button.className = 'zd-btn-secondary';

            button.addEventListener('click', () => {
                selectAnimal(animal);
            });

            actionCell.appendChild(button);

            row.append(
                photoCell,
                nameCell,
                speciesCell,
                habitatCell,
                actionCell
            );

            tableBody.appendChild(row);
        });

        totalBadge.textContent = `${animals.length} records`;

        showingCount.textContent =
            `Showing ${data.length} of ${animals.length} records`;
    }

    // Select animal for editing
    function selectAnimal(animal) {
        selectedAnimalId = animal.animal_id;

        document.getElementById('animalName').value =
            animal.name || '';

        document.getElementById('animalSpecies').value =
            animal.species || '';

        document.getElementById('animalHabitat').value =
            animal.habitat_id || '';

        document.getElementById('feedingSchedule').value =
            animal.feeding_schedule_id || '';

        document.getElementById('careNotes').value =
            animal.care_notes || '';

        document.getElementById('editSubtitle').textContent =
            `Editing ${animal.name}`;

        editForm.dataset.animalId = animal.animal_id;

        const preview =
            document.getElementById('formPhotoPreview');

        preview.innerHTML = '';

        if (animal.image_filename) {
          const img = document.createElement('img');

          img.src = `/frontend/images/${encodeURIComponent(animal.image_filename)}`;
          img.alt = animal.name;

          img.onerror = () => {
              preview.textContent = 'Image unavailable';
          };

          preview.appendChild(img);
        } else {
          preview.textContent = '🖼️';
        }
    }

    // Search and filter
    function filterAnimals() {
        const search = searchInput.value.toLowerCase();
        const habitat = habitatFilter.value;

        const filtered = animals.filter(animal => {
            const matchesSearch =
                (animal.name || '').toLowerCase().includes(search) ||
                (animal.species || '').toLowerCase().includes(search);

            const matchesHabitat =
                habitat === 'ALL' || animal.habitat === habitat;

            return matchesSearch && matchesHabitat;
        });

        displayAnimals(filtered);
    }

    searchInput.addEventListener('input', filterAnimals);
    habitatFilter.addEventListener('change', filterAnimals);

    // Save edited animal
    editForm.addEventListener('submit', async event => {
        event.preventDefault();

        if (!selectedAnimalId) {
            alert('Please select an animal first.');
            return;
        }

        const formData = new FormData();

        formData.append(
            'name',
            document.getElementById('animalName').value
        );

        formData.append(
            'species',
            document.getElementById('animalSpecies').value
        );

        formData.append(
            'habitat_id',
            document.getElementById('animalHabitat').value
        );

        formData.append(
            'feeding_schedule',
            document.getElementById('feedingSchedule').value
        );

        formData.append(
            'care_notes',
            document.getElementById('careNotes').value
        );

        if (photoInput.files[0]) {
            formData.append('photo', photoInput.files[0]);
        }

        try {
            const response = await fetch(
                `/api/animals/${selectedAnimalId}`,
                {
                    method: 'POST',
                    body: formData
                }
            );

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.error || 'Could not save changes.');
            }

            alert('Animal updated successfully!');

            await loadAnimals();

            const updatedAnimal = animals.find(
                a => a.animal_id === selectedAnimalId
            );

            if (updatedAnimal) {
                selectAnimal(updatedAnimal);
            }

        } catch (error) {
            alert(error.message);
        }
    });

    // Cancel editing
    document.getElementById('cancelBtn').addEventListener('click', () => {
        const animal = animals.find(
            a => a.animal_id === selectedAnimalId
        );

        if (animal) {
            selectAnimal(animal);
        }
    });

    // Photo preview
    photoInput.addEventListener('change', () => {
        const file = photoInput.files[0];

        if (!file) return;

        const preview =
            document.getElementById('formPhotoPreview');

        preview.innerHTML = '';

        const img = document.createElement('img');
        img.src = URL.createObjectURL(file);
        img.alt = 'New animal photo';

        preview.appendChild(img);

        document.getElementById('photoStatusText').textContent =
            file.name;
    });

    // Initialize page
    
    async function init() {
      await Promise.all([
        loadHabitats(),
        loadFeedingSchedules(),
        loadAnimals()
      ]);
    }

    init();
});


async function loadFeedingSchedules() {
    try {
        const response = await fetch('/api/feeding-schedules');

        if (!response.ok) {
            throw new Error('Could not load feeding schedules.');
        }

        const schedules = await response.json();

        const select = document.getElementById('feedingSchedule');

        select.innerHTML =
            '<option value="">Select a feeding schedule</option>';

        schedules.forEach(schedule => {
            const option = document.createElement('option');

            option.value = schedule.id;
            option.textContent = schedule.name;

            select.appendChild(option);
        });

    } catch (error) {
        console.error('Feeding schedule loading error:', error);
    }
}